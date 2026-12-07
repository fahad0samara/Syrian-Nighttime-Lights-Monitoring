from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import math
from pathlib import Path

import geopandas as gpd
import h5py
import numpy as np
import requests
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parents[1]
BOUNDARY = ROOT / "data/processed/boundaries/syria_adm.gpkg"
OUT = (
    ROOT / "data/readiness/project_closure_2026_11/"
    "merra2_20250407_syria_dust_event_subset_20261207"
)
COLLECTION_ID = "C1276812830-GES_DISC"
COLLECTION = "M2T1NXAER.5.12.4"
DATE = dt.date(2025, 4, 7)
VARIABLES = ("DUEXTTAU", "DUCMASS", "DUSMASS")
VARIABLE_INFO = {
    "DUEXTTAU": {"long_name": "Dust Extinction AOT [550 nm]", "units": "1"},
    "DUCMASS": {"long_name": "Dust Column Mass Density", "units": "kg m-2"},
    "DUSMASS": {"long_name": "Dust Surface Mass Concentration", "units": "kg m-3"},
}
INDEX = {"time": "0:1:23", "latitude": "244:1:256", "longitude": "344:1:356"}


def load_token() -> str:
    env_path = ROOT / ".env"
    if not env_path.is_file():
        raise FileNotFoundError(
            "Project .env file is required for Earthdata authentication."
        )
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key, value = stripped.split("=", 1)
            if key.strip() == "EARTHDATA_TOKEN":
                token = value.strip().strip('"').strip("'")
                if token:
                    return token
    raise RuntimeError("EARTHDATA_TOKEN is absent from the project .env file.")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_granule(session: requests.Session) -> tuple[str, str]:
    response = session.get(
        "https://cmr.earthdata.nasa.gov/search/granules.umm_json",
        params={
            "collection_concept_id": COLLECTION_ID,
            "temporal": "2025-04-07T00:00:00Z,2025-04-08T00:00:00Z",
            "page_size": 100,
        },
        timeout=60,
    )
    response.raise_for_status()
    matches = [
        item
        for item in response.json().get("items", [])
        if item.get("umm", {})
        .get("GranuleUR", "")
        .endswith("MERRA2_400.tavg1_2d_aer_Nx.20250407.nc4")
    ]
    if len(matches) != 1:
        raise ValueError(
            f"Expected one 7 April 2025 MERRA-2 granule, found {len(matches)}"
        )
    umm = matches[0]["umm"]
    links = umm.get("RelatedUrls", [])
    opendap = [
        item["URL"]
        for item in links
        if "OPENDAP"
        in (
            item.get("Type", "")
            + " "
            + item.get("Subtype", "")
            + " "
            + item.get("Description", "")
        ).upper()
    ]
    if len(opendap) != 1:
        raise ValueError(f"Expected one CMR OPeNDAP link, found {len(opendap)}")
    return umm["GranuleUR"], opendap[0] + ".dap.nc4"


def fetch_variable(
    session: requests.Session, dap4_url: str, variable: str
) -> tuple[np.ndarray, dict, int, dict]:
    expression = f"/{variable}[0:1:23][244:1:256][344:1:356]"
    response = session.get(
        dap4_url,
        params={"dap4.ce": expression},
        timeout=120,
    )
    response.raise_for_status()
    with h5py.File(io.BytesIO(response.content), "r") as dataset:
        if variable not in dataset:
            raise KeyError(f"{variable} missing from DAP4 response")
        values = np.asarray(dataset[variable], dtype=np.float64)
        if values.shape != (24, 13, 13):
            raise ValueError(f"Unexpected {variable} shape: {values.shape}")
        if not all(name in dataset for name in ("time", "lat", "lon")):
            raise KeyError("DAP4 response is missing time/lat/lon dimension scales")
        coordinates = {
            "time": np.asarray(dataset["time"], dtype=np.float64),
            "lat": np.asarray(dataset["lat"], dtype=np.float64),
            "lon": np.asarray(dataset["lon"], dtype=np.float64),
        }
        attrs = {
            key: (
                value.decode("utf-8", errors="replace")
                if isinstance(value, bytes)
                else (
                    np.asarray(value).tolist()
                    if isinstance(value, (np.ndarray, np.generic))
                    else value
                )
            )
            for key, value in dataset[variable].attrs.items()
            if key in {"long_name", "units", "scale_factor", "add_offset", "_FillValue"}
        }
    return values, coordinates, len(response.content), attrs


def main() -> None:
    if OUT.exists():
        raise FileExistsError(
            f"Refusing existing MERRA-2 event evidence directory: {OUT}"
        )
    token = load_token()
    session = requests.Session()
    session.headers.update({"Authorization": f"Bearer {token}"})
    granule, dap4_url = find_granule(session)

    arrays = {}
    coordinates = None
    response_bytes = {}
    variable_attributes = {}
    for variable in VARIABLES:
        values, coords, size, attrs = fetch_variable(session, dap4_url, variable)
        variable_attributes[variable] = attrs
        if coordinates is None:
            coordinates = coords
        else:
            for name in ("time", "lat", "lon"):
                if not np.array_equal(coordinates[name], coords[name]):
                    raise ValueError(f"{variable} coordinate mismatch for {name}")
        arrays[variable] = values
        response_bytes[variable] = size

    if coordinates is None:
        raise RuntimeError("No coordinates returned")
    raw_time_dimension_values = coordinates["time"]
    if raw_time_dimension_values.shape != (24,):
        raise ValueError("Unexpected MERRA-2 time dimension length")
    # The per-file DAP4 time dimension scale is constant zero; MERRA-2 hourly
    # means are labelled at the centre of each hour, 00:30 through 23:30 UTC.
    time_minutes = np.arange(0, 1440, 60, dtype=float)
    raw_lat_dimension_values = coordinates["lat"]
    raw_lon_dimension_values = coordinates["lon"]
    if raw_lat_dimension_values.shape != (13,) or raw_lon_dimension_values.shape != (
        13,
    ):
        raise ValueError("Unexpected MERRA-2 latitude/longitude dimension lengths")
    # DAP4 returns zero-valued HDF5 dimension scales here, not coordinate variables.
    # Reconstruct the global MERRA-2 regular grid from its documented index spacing.
    latitudes = -90.0 + np.arange(244, 257, dtype=float) * 0.5
    longitudes = -180.0 + np.arange(344, 357, dtype=float) * 0.625
    if not np.allclose(latitudes, np.arange(32.0, 38.01, 0.5)):
        raise ValueError(f"Unexpected latitude subset: {latitudes.tolist()}")
    if not np.allclose(longitudes, np.arange(35.0, 42.501, 0.625)):
        raise ValueError(f"Unexpected longitude subset: {longitudes.tolist()}")

    boundary = gpd.read_file(BOUNDARY, layer="adm0_national")
    if boundary.crs is None or boundary.crs.to_epsg() != 4326:
        boundary = boundary.to_crs("EPSG:4326")
    syria_geometry = boundary.geometry.union_all()
    inside = np.array(
        [
            [syria_geometry.covers(Point(float(lon), float(lat))) for lon in longitudes]
            for lat in latitudes
        ],
        dtype=bool,
    )
    if int(inside.sum()) < 10:
        raise ValueError(
            f"Too few MERRA-2 grid-cell centres inside Syria: {int(inside.sum())}"
        )
    weights = np.cos(np.deg2rad(latitudes))[:, None] * np.ones((1, len(longitudes)))
    spatial_weights = weights[inside]
    timestamps = [
        dt.datetime.combine(DATE, dt.time(0, 30), tzinfo=dt.timezone.utc)
        + dt.timedelta(minutes=float(offset))
        for offset in time_minutes
    ]

    hourly_rows = []
    for index, timestamp in enumerate(timestamps):
        row = {
            "time_index": index,
            "time_offset_minutes": int(time_minutes[index]),
            "time_utc": timestamp.isoformat().replace("+00:00", "Z"),
            "syria_cell_centres": int(inside.sum()),
        }
        for variable in VARIABLES:
            values = arrays[variable][index][inside]
            valid = np.isfinite(values) & (np.abs(values) < 1e14)
            selected = values[valid]
            selected_weights = spatial_weights[valid]
            if not len(selected):
                raise ValueError(f"No valid Syrian cells for {variable} at {timestamp}")
            row[f"{variable}_area_weighted_mean"] = float(
                np.average(selected, weights=selected_weights)
            )
            row[f"{variable}_median"] = float(np.median(selected))
            row[f"{variable}_p95"] = float(np.percentile(selected, 95))
            row[f"{variable}_max"] = float(np.max(selected))
            row[f"{variable}_valid_cells"] = int(len(selected))
        hourly_rows.append(row)

    csv_rows = []
    daily_stats = {}
    for variable in VARIABLES:
        values = arrays[variable]
        valid = np.isfinite(values) & (np.abs(values) < 1e14)
        selected = values[valid]
        daily_stats[variable] = {
            **VARIABLE_INFO[variable],
            "attributes": variable_attributes[variable],
            "finite_bbox_values": int(valid.sum()),
            "finite_syria_cell_hour_values": int(
                (valid & np.broadcast_to(inside, valid.shape)).sum()
            ),
            "bbox_min": float(np.min(selected)),
            "bbox_max": float(np.max(selected)),
            "bbox_mean": float(np.mean(selected)),
            "syria_area_weighted_daily_mean": float(
                np.mean([row[f"{variable}_area_weighted_mean"] for row in hourly_rows])
            ),
            "syria_daily_max_hourly_mean": float(
                max(row[f"{variable}_area_weighted_mean"] for row in hourly_rows)
            ),
        }
        for time_index, timestamp in enumerate(timestamps):
            for lat_index, latitude in enumerate(latitudes):
                for lon_index, longitude in enumerate(longitudes):
                    value = float(values[time_index, lat_index, lon_index])
                    csv_rows.append(
                        {
                            "latitude": float(latitude),
                            "longitude": float(longitude),
                            "inside_syria_adm0": bool(inside[lat_index, lon_index]),
                            "variable": variable,
                            "value": value
                            if math.isfinite(value) and abs(value) < 1e14
                            else "",
                            "time_offset_minutes": int(time_minutes[time_index]),
                            "time_utc": timestamp.isoformat().replace("+00:00", "Z"),
                            "time_index": time_index,
                        }
                    )

    nearest_index = min(
        range(len(timestamps)),
        key=lambda index: abs(
            (
                timestamps[index]
                - dt.datetime(2025, 4, 7, 6, 45, tzinfo=dt.timezone.utc)
            ).total_seconds()
        ),
    )
    nearest = hourly_rows[nearest_index]
    OUT.mkdir(parents=False, exist_ok=False)
    subset_path = OUT / "merra2_20250407_syria_bbox_hourly_3vars.csv"
    hourly_path = OUT / "merra2_20250407_syria_hourly_area_weighted_dust.csv"
    with subset_path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(csv_rows[0]))
        writer.writeheader()
        writer.writerows(csv_rows)
    with hourly_path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(hourly_rows[0]))
        writer.writeheader()
        writer.writerows(hourly_rows)

    summary = {
        "status": "PASS_AUTHENTICATED_DAP4_SUBSET; MODEL_REANALYSIS_NOT_GROUND_TRUTH",
        "date_utc": DATE.isoformat(),
        "collection": COLLECTION,
        "collection_concept_id": COLLECTION_ID,
        "granule": granule,
        "access_method": "Earthdata bearer token -> Earthdata Cloud OPeNDAP DAP4 constraint-expression subset",
        "dap4_http_status_by_variable": {key: 200 for key in VARIABLES},
        "dap4_response_bytes_by_variable": response_bytes,
        "subset_indices": INDEX,
        "bbox_grid": {
            "latitude_count": int(len(latitudes)),
            "longitude_count": int(len(longitudes)),
            "cells_per_variable": int(len(latitudes) * len(longitudes)),
            "syria_cell_centres": int(inside.sum()),
            "latitude_range": [float(latitudes.min()), float(latitudes.max())],
            "longitude_range": [float(longitudes.min()), float(longitudes.max())],
            "syria_mask": "Cell-centre inclusion against data/processed/boundaries/syria_adm.gpkg layer adm0_national, EPSG:4326",
        },
        "time_axis": {
            "hourly_samples": int(len(timestamps)),
            "raw_dap4_time_dimension_values": raw_time_dimension_values.tolist(),
            "raw_dap4_lat_dimension_scale_values": raw_lat_dimension_values.tolist(),
            "raw_dap4_lon_dimension_scale_values": raw_lon_dimension_values.tolist(),
            "time_labels_derived_from_collection_hourly_mean_convention": True,
            "spatial_coordinates_derived_from_global_grid_indices": True,
            "timestamp_convention": "MERRA-2 hourly means centered on the hour, beginning 00:30 UTC",
            "first_timestamp_utc": timestamps[0].isoformat().replace("+00:00", "Z"),
            "last_timestamp_utc": timestamps[-1].isoformat().replace("+00:00", "Z"),
            "nearest_0645_utc_sample": nearest["time_utc"],
            "nearest_0645_absolute_offset_minutes": abs(
                (
                    timestamps[nearest_index]
                    - dt.datetime(2025, 4, 7, 6, 45, tzinfo=dt.timezone.utc)
                ).total_seconds()
            )
            / 60,
        },
        "variables": daily_stats,
        "nearest_0645_utc_syria_stats": nearest,
        "interpretation": (
            "MERRA-2 provides an independent model-reanalysis estimate of dust aerosol fields "
            "for the same day and near the 06:45 UTC MAIAC/AERONET event window. It is not a "
            "direct observation or independent ground truth. The Syria statistics use only "
            "0.5-degree by 0.625-degree grid-cell centres inside the ADM0 polygon, with "
            "cos(latitude) area weights. This coarse grid cannot resolve sub-grid dust plumes."
        ),
        "full_granule_downloaded": False,
        "raw_project_data_modified": False,
        "production_outputs_modified": False,
        "correction_applied": False,
    }
    summary_path = OUT / "merra2_20250407_syria_dust_event_subset_summary.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    readme = [
        "# MERRA-2 7 April 2025 Syria dust-event subset",
        "",
        "- Source: NASA GES DISC M2T1NXAER.5.12.4, accessed through Earthdata Cloud OPeNDAP DAP4",
        f"- Granule: {granule}",
        f"- Hourly samples: {len(timestamps)} (00:30-23:30 UTC)",
        f"- Bounding grid: 13 x 13; Syria ADM0 cell centres: {int(inside.sum())}",
        "- Variables: DUEXTTAU, DUCMASS, DUSMASS",
        f"- Closest hourly mean to the 06:45 UTC MAIAC orbit: {nearest['time_utc']} (15-minute offset)",
        "",
        "MERRA-2 is a model reanalysis, not direct observation or independent ground truth. The grid is coarse and the subset is not a pixel-level VIIRS match. It is contextual evidence only; no causal dust attribution or correction is made.",
        "",
        "Only server-side OPeNDAP subsets were transferred. No full granule was downloaded, no raw project input or production output was modified, and the Earthdata token was not logged or persisted in this evidence directory.",
        "",
    ]
    readme_path = OUT / "README.md"
    readme_path.write_text("\n".join(readme), encoding="utf-8")
    outputs = {}
    for path in (subset_path, hourly_path, summary_path, readme_path):
        outputs[path.name] = {"size_bytes": path.stat().st_size, "sha256": sha256(path)}
    manifest_path = OUT / "artifact_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {"files": outputs, "file_count": len(outputs)}, ensure_ascii=False, indent=2
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "status": summary["status"],
                "granule": granule,
                "syria_cell_centres": int(inside.sum()),
                "nearest_0645": nearest["time_utc"],
                "nearest_0645_offset_minutes": summary["time_axis"][
                    "nearest_0645_absolute_offset_minutes"
                ],
                "nearest_0645_syria_stats": {
                    key: nearest[key]
                    for key in nearest
                    if key.endswith("_area_weighted_mean")
                },
                "daily_syria_stats": {
                    key: {
                        "daily_mean": value["syria_area_weighted_daily_mean"],
                        "max_hourly_mean": value["syria_daily_max_hourly_mean"],
                    }
                    for key, value in daily_stats.items()
                },
                "output_directory": str(OUT.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
