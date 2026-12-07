"""Time-matched, regional AERONET-vs-MAIAC AOD validation audit.

This is an offline audit: it reads retained AERONET source responses, existing
MCD19A2 HDF4 granules, and the project's Syria ADM0 boundary. It never downloads
data and never writes production indicators.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import os
import re
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
from pyhdf.SD import SD, SDC
from pyproj import CRS, Geod, Transformer
from scipy.stats import pearsonr, spearmanr

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data/raw/aerosol/aeronet_migal_sda_level2_daily_2023_2025"
DAILY_FILE = RAW_DIR / "aeronet_migal_sda_level2_daily_2023_01_01_to_2025_05_31.txt"
POINTS_FILE = (
    RAW_DIR / "aeronet_migal_sda_level2_all_points_2023_01_01_to_2025_05_31.txt"
)
SOURCE_MANIFEST = RAW_DIR / "source_manifest.json"
MAIAC_DIR = ROOT / "data/raw/aerosol/mcd19a2_8day_sample_2023_2025"
BOUNDARY_FILE = ROOT / "data/raw/boundaries/unzipped/syr_admin0.shp"
SITE = "Migal"
SITE_LON = 35.578278
SITE_LAT = 33.236394
ROW = 811
COL = 1170
PIXEL_SIZE_M = 926.625433055556
ULX_M = 2223901.039333
ULY_M = 4447802.078667
SINUSOIDAL_RADIUS_M = 6371007.181
MAX_MATCH_MINUTES = 30.0


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode_mcd19a2_qa(value: int) -> dict[str, int | bool]:
    """Decode the documented MCD19A2 AOD_QA bit fields."""
    value = int(value)
    cloud = value & 0b111
    land_water_snow = (value >> 3) & 0b11
    adjacency = (value >> 5) & 0b111
    aod_quality = (value >> 8) & 0b1111
    glint = (value >> 12) & 1
    aerosol_model = (value >> 13) & 0b11
    return {
        "cloud_mask": cloud,
        "land_water_snow_mask": land_water_snow,
        "adjacency_mask": adjacency,
        "aod_quality": aod_quality,
        "glint_mask": glint,
        "aerosol_model": aerosol_model,
        "best_clear_land": cloud == 1 and land_water_snow == 0 and aod_quality == 0,
    }


def angstrom_adjust_aod(
    aod_500: float, alpha: float, target_nm: float = 550.0
) -> float:
    """Power-law wavelength adjustment from 500 nm to target wavelength."""
    if not math.isfinite(aod_500) or not math.isfinite(alpha) or aod_500 < 0:
        raise ValueError(
            "AOD and Angstrom exponent must be finite; AOD must be non-negative"
        )
    return float(aod_500 * (target_nm / 500.0) ** (-alpha))


def parse_aeronet_file(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    header_index = next(
        (i for i, line in enumerate(lines) if line.startswith("AERONET_Site,Date_")),
        None,
    )
    if header_index is None:
        raise ValueError(f"AERONET CSV header not found: {path}")
    reader = csv.DictReader(lines[header_index:], skipinitialspace=True)
    return list(reader), list(reader.fieldnames or [])


def parse_aeronet_observations(
    path: Path,
) -> tuple[dict[dt.date, list[dict[str, Any]]], dict[str, Any]]:
    rows, fields = parse_aeronet_file(path)
    required = {
        "AERONET_Site",
        "Date_(dd:mm:yyyy)",
        "Time_(hh:mm:ss)",
        "Total_AOD_500nm[tau_a]",
        "Coarse_Mode_AOD_500nm[tau_c]",
        "Angstrom_Exponent(AE)-Total_500nm[alpha]",
        "Data_Quality_Level",
        "Measurement_Type(solar or lunar)",
    }
    missing = sorted(required - set(fields))
    if missing:
        raise ValueError(f"AERONET required fields missing: {missing}")

    grouped: dict[dt.date, list[dict[str, Any]]] = defaultdict(list)
    quality = Counter()
    measurement_types = Counter()
    for row in rows:
        if row.get("AERONET_Site", "").strip() != SITE:
            raise ValueError("AERONET response contains an unexpected site")
        if row.get("Data_Quality_Level", "").strip() != "lev20":
            raise ValueError("AERONET response contains a non-Level-2.0 record")
        if row.get("Measurement_Type(solar or lunar)", "").strip().lower() != "solar":
            continue
        date = dt.datetime.strptime(row["Date_(dd:mm:yyyy)"].strip(), "%d:%m:%Y").date()
        time = dt.datetime.strptime(row["Time_(hh:mm:ss)"].strip(), "%H:%M:%S").time()
        try:
            aod500 = float(row["Total_AOD_500nm[tau_a]"])
            coarse500 = float(row["Coarse_Mode_AOD_500nm[tau_c]"])
            alpha = float(row["Angstrom_Exponent(AE)-Total_500nm[alpha]"])
        except (TypeError, ValueError):
            continue
        if not all(math.isfinite(x) for x in (aod500, coarse500, alpha)):
            continue
        if aod500 < 0 or coarse500 < 0 or alpha < -100:
            continue
        observation_time = dt.datetime.combine(
            date, time
        )  # AERONET instrument times are UT.
        grouped[date].append(
            {
                "datetime_utc": observation_time,
                "aod500": aod500,
                "aod550": angstrom_adjust_aod(aod500, alpha),
                "coarse_aod500": coarse500,
                "angstrom_exponent": alpha,
            }
        )
        quality[row["Data_Quality_Level"].strip()] += 1
        measurement_types[row["Measurement_Type(solar or lunar)"].strip()] += 1

    return grouped, {
        "raw_rows": len(rows),
        "usable_solar_level2_observations": sum(len(x) for x in grouped.values()),
        "unique_observation_dates": len(grouped),
        "first_date": min(grouped).isoformat() if grouped else None,
        "last_date": max(grouped).isoformat() if grouped else None,
        "quality_levels": dict(quality),
        "measurement_types": dict(measurement_types),
    }


def extract_metadata_times(metadata: str, key: str) -> list[dt.datetime]:
    try:
        section = metadata.split(key, 1)[1].split("END_OBJECT", 1)[0]
    except IndexError as exc:
        raise ValueError(f"Missing HDF metadata field {key}") from exc
    values = re.findall(r'"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?)Z"', section)
    return [dt.datetime.fromisoformat(value) for value in values]


def _metrics(pairs: list[dict[str, Any]]) -> dict[str, float | int | None]:
    if not pairs:
        return {
            "n": 0,
            "spearman_rho": None,
            "pearson_r": None,
            "bias_maiac_minus_aeronet": None,
            "mae": None,
            "rmse": None,
        }
    x = np.asarray([p["maiac_aod550"] for p in pairs], dtype=float)
    y = np.asarray([p["aeronet_aod550"] for p in pairs], dtype=float)
    return {
        "n": int(len(pairs)),
        "spearman_rho": float(spearmanr(x, y).statistic) if len(pairs) > 2 else None,
        "pearson_r": float(pearsonr(x, y).statistic) if len(pairs) > 2 else None,
        "bias_maiac_minus_aeronet": float(np.mean(x - y)),
        "mae": float(np.mean(np.abs(x - y))),
        "rmse": float(np.sqrt(np.mean((x - y) ** 2))),
    }


def _correlation_only(
    x_values: list[float], y_values: list[float]
) -> dict[str, float | int | None]:
    if len(x_values) != len(y_values):
        raise ValueError("Correlation vectors must have equal lengths")
    if len(x_values) < 3:
        return {"n": len(x_values), "spearman_rho": None, "pearson_r": None}
    x = np.asarray(x_values, dtype=float)
    y = np.asarray(y_values, dtype=float)
    return {
        "n": int(len(x)),
        "spearman_rho": float(spearmanr(x, y).statistic),
        "pearson_r": float(pearsonr(x, y).statistic),
    }


def run_audit(
    daily_file: Path = DAILY_FILE,
    points_file: Path = POINTS_FILE,
    source_manifest: Path = SOURCE_MANIFEST,
    maiac_dir: Path = MAIAC_DIR,
    boundary_file: Path = BOUNDARY_FILE,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    manifest = json.loads(source_manifest.read_text(encoding="utf-8"))
    if sha256_file(daily_file) != manifest["raw_file_sha256"]:
        raise ValueError("AERONET daily source SHA-256 mismatch")
    if sha256_file(points_file) != manifest["all_points_file_sha256"]:
        raise ValueError("AERONET all-points source SHA-256 mismatch")

    observations, observation_summary = parse_aeronet_observations(points_file)

    daily_rows, _ = parse_aeronet_file(daily_file)
    daily_dates = [
        dt.datetime.strptime(r["Date_(dd:mm:yyyy)"].strip(), "%d:%m:%Y").date()
        for r in daily_rows
        if r.get("AERONET_Site", "").strip() == SITE
    ]

    boundary = gpd.read_file(boundary_file)
    if boundary.crs is None:
        raise ValueError("Syria ADM0 boundary CRS is missing")
    boundary_utm = boundary.to_crs("EPSG:32636").geometry.union_all()
    station_utm = (
        gpd.GeoSeries([gpd.points_from_xy([SITE_LON], [SITE_LAT])[0]], crs="EPSG:4326")
        .to_crs("EPSG:32636")
        .iloc[0]
    )
    station_inside_syria = bool(
        boundary.to_crs("EPSG:4326")
        .geometry.union_all()
        .covers(gpd.points_from_xy([SITE_LON], [SITE_LAT])[0])
    )
    station_boundary_distance_km = float(station_utm.distance(boundary_utm) / 1000.0)

    sinusoidal = CRS.from_proj4(
        f"+proj=sinu +R={SINUSOIDAL_RADIUS_M} +nadgrids=@null +wktext +units=m +no_defs"
    )
    to_sinu = Transformer.from_crs("EPSG:4326", sinusoidal, always_xy=True)
    from_sinu = Transformer.from_crs(sinusoidal, "EPSG:4326", always_xy=True)
    site_x, site_y = to_sinu.transform(SITE_LON, SITE_LAT)
    pixel_col_float = (site_x - ULX_M) / PIXEL_SIZE_M
    pixel_row_float = (ULY_M - site_y) / PIXEL_SIZE_M
    pixel_col = int(math.floor(pixel_col_float))
    pixel_row = int(math.floor(pixel_row_float))
    pixel_center_x = ULX_M + (pixel_col + 0.5) * PIXEL_SIZE_M
    pixel_center_y = ULY_M - (pixel_row + 0.5) * PIXEL_SIZE_M
    pixel_center_lon, pixel_center_lat = from_sinu.transform(
        pixel_center_x, pixel_center_y
    )
    _, _, pixel_center_distance_m = Geod(ellps="WGS84").inv(
        SITE_LON, SITE_LAT, pixel_center_lon, pixel_center_lat
    )

    granules = sorted(maiac_dir.glob("MCD19A2.*.h20v05.*.hdf"))
    if len(granules) != 116:
        raise ValueError(f"Expected 116 h20v05 sample granules, found {len(granules)}")

    valid_pixel_orbits: list[dict[str, Any]] = []
    orbit_dimensions = Counter()
    orbits_without_time_metadata = 0
    for granule in granules:
        match = re.search(r"\.A(\d{7})\.", granule.name)
        if not match:
            raise ValueError(f"Could not parse MCD19A2 date from {granule.name}")
        doy = match.group(1)
        granule_date = dt.date(int(doy[:4]), 1, 1) + dt.timedelta(days=int(doy[4:]) - 1)
        hdf = SD(str(granule), SDC.READ)
        aod_sds = hdf.select("Optical_Depth_055")
        qa_sds = hdf.select("AOD_QA")
        n_orbits = int(aod_sds.info()[2][0])
        orbit_dimensions[n_orbits] += 1
        metadata = hdf.attributes().get("ArchiveMetadata.0", "")
        starts = extract_metadata_times(metadata, "GRANULEBEGINNINGDATETIME")
        ends = extract_metadata_times(metadata, "GRANULEENDINGDATETIME")
        timed_orbits = min(n_orbits, len(starts), len(ends))
        orbits_without_time_metadata += n_orbits - timed_orbits

        for orbit in range(timed_orbits):
            raw_aod = int(
                aod_sds.get(start=(orbit, pixel_row, pixel_col), count=(1, 1, 1))[
                    0, 0, 0
                ]
            )
            qa_value = int(
                qa_sds.get(start=(orbit, pixel_row, pixel_col), count=(1, 1, 1))[
                    0, 0, 0
                ]
            )
            qa = decode_mcd19a2_qa(qa_value)
            if raw_aod == -28672 or not qa["best_clear_land"]:
                continue
            if raw_aod < -100 or raw_aod > 6000:
                continue
            midpoint = starts[orbit] + (ends[orbit] - starts[orbit]) / 2
            valid_pixel_orbits.append(
                {
                    "date": granule_date,
                    "granule": granule.name,
                    "orbit": orbit,
                    "overpass_start_utc": starts[orbit],
                    "overpass_end_utc": ends[orbit],
                    "overpass_midpoint_utc": midpoint,
                    "maiac_aod550": raw_aod * 0.001,
                    "qa_value": qa_value,
                    "aerosol_model": int(qa["aerosol_model"]),
                }
            )

    matched_orbits: list[dict[str, Any]] = []
    unmatched_valid_orbits = 0
    for pixel_obs in valid_pixel_orbits:
        day_observations = observations.get(pixel_obs["date"], [])
        candidates = []
        midpoint = pixel_obs["overpass_midpoint_utc"]
        for observation in day_observations:
            delta_minutes = (
                abs((observation["datetime_utc"] - midpoint).total_seconds()) / 60.0
            )
            if delta_minutes <= MAX_MATCH_MINUTES:
                candidates.append((delta_minutes, observation))
        if not candidates:
            unmatched_valid_orbits += 1
            continue
        delta_minutes, nearest = min(candidates, key=lambda x: x[0])
        matched_orbits.append(
            {
                **pixel_obs,
                "aeronet_datetime_utc": nearest["datetime_utc"],
                "time_delta_minutes": float(delta_minutes),
                "aeronet_aod500": nearest["aod500"],
                "aeronet_aod550": nearest["aod550"],
                "aeronet_coarse_aod500": nearest["coarse_aod500"],
                "aeronet_angstrom_exponent": nearest["angstrom_exponent"],
            }
        )

    best_by_date: dict[dt.date, dict[str, Any]] = {}
    for pair in matched_orbits:
        day = pair["date"]
        if (
            day not in best_by_date
            or pair["time_delta_minutes"] < best_by_date[day]["time_delta_minutes"]
        ):
            best_by_date[day] = pair
    pairs = sorted(best_by_date.values(), key=lambda p: p["date"])

    metrics = _metrics(pairs)
    coarse_metrics = _correlation_only(
        [p["maiac_aod550"] for p in pairs],
        [p["aeronet_coarse_aod500"] for p in pairs],
    )
    per_year = {}
    for year in sorted({p["date"].year for p in pairs}):
        per_year[str(year)] = _metrics([p for p in pairs if p["date"].year == year])

    audit = {
        "audit_date": "2026-12-05",
        "status": "EXPLORATORY_REGIONAL_GROUND_REFERENCE_NOT_NATIONAL_VALIDATION",
        "purpose": "Time-matched ground AOD cross-check for the MCD19A2 h20v05 sample at the nearest active AERONET site to Syria.",
        "sources": {
            "aeronet_web_service": "https://aeronet.gsfc.nasa.gov/cgi-bin/print_web_data_v3",
            "aeronet_active_site_list": "https://aeronet.gsfc.nasa.gov/aeronet_locations_v3921.txt",
            "aeronet_sda_level2_help": "https://aeronet.gsfc.nasa.gov/print_web_data_help_v3.html",
            "mcd19a2_doi": "https://doi.org/10.5067/MODIS/MCD19A2.006",
        },
        "source_integrity": {
            "daily_sha256": manifest["raw_file_sha256"],
            "all_points_sha256": manifest["all_points_file_sha256"],
            "daily_file_bytes": daily_file.stat().st_size,
            "all_points_file_bytes": points_file.stat().st_size,
        },
        "aeronet": {
            "site": SITE,
            "latitude": SITE_LAT,
            "longitude": SITE_LON,
            "elevation_m": 200.0,
            "inside_syria": station_inside_syria,
            "distance_to_syria_adm0_boundary_km": station_boundary_distance_km,
            "distance_to_sampled_maiac_pixel_center_m": float(pixel_center_distance_m),
            "daily_average_records_returned": len(daily_rows),
            "daily_first_returned_date": min(daily_dates).isoformat(),
            "daily_last_returned_date": max(daily_dates).isoformat(),
            "requested_end_date": "2025-05-31",
            "all_points": observation_summary,
            "data_quality_level": "Level 2.0 only",
            "measurement_type": "solar",
            "aod_wavelength": "500 nm",
            "aod550_adjustment": "AOD550 = AOD500 * (550/500)^(-AngstromExponent_total)",
            "times_interpreted_as_utc": True,
        },
        "maiac": {
            "product": "MCD19A2 Collection 6.1",
            "tile": "h20v05",
            "granules": len(granules),
            "pixel_row": pixel_row,
            "pixel_col": pixel_col,
            "pixel_center_longitude": float(pixel_center_lon),
            "pixel_center_latitude": float(pixel_center_lat),
            "pixel_resolution_m": PIXEL_SIZE_M,
            "orbit_dimension_counts": dict(orbit_dimensions),
            "orbits_without_time_metadata_skipped": orbits_without_time_metadata,
            "best_clear_land_orbit_pixel_observations": len(valid_pixel_orbits),
            "best_clear_land_dates": len({x["date"] for x in valid_pixel_orbits}),
            "dust_model_best_quality_observations": sum(
                x["aerosol_model"] == 2 for x in valid_pixel_orbits
            ),
            "model_counts": dict(
                Counter(str(x["aerosol_model"]) for x in valid_pixel_orbits)
            ),
        },
        "collocation": {
            "maximum_time_difference_minutes": MAX_MATCH_MINUTES,
            "orbit_level_matches": len(matched_orbits),
            "unique_date_pairs": len(pairs),
            "unmatched_valid_orbit_observations": unmatched_valid_orbits,
            "median_absolute_time_difference_minutes": (
                float(np.median([p["time_delta_minutes"] for p in pairs]))
                if pairs
                else None
            ),
            "maximum_absolute_time_difference_minutes": (
                float(max(p["time_delta_minutes"] for p in pairs)) if pairs else None
            ),
            "maiac_vs_aeronet_total_aod550": metrics,
            "maiac_vs_aeronet_coarse_aod500_secondary": coarse_metrics,
            "metrics_by_year": per_year,
        },
        "limitations": [
            "Migal is outside Syria; the station is approximately 4.25 km from the Syria ADM0 boundary and is a near-border regional reference, not an in-country station.",
            "Only one nearby pixel and one station are assessed; this cannot validate all Syrian governorates or national radiance.",
            "AERONET SDA coarse-mode AOD is a size-mode aerosol indicator, not a chemically specific dust measurement.",
            f"All {len(valid_pixel_orbits)} retained best-clear-land MAIAC pixel-orbit observations use the background aerosol model; none use the MAIAC dust model at this pixel.",
            "AERONET solar AOD and MAIAC daytime AOD validate aerosol retrieval consistency; this is not a direct test of residual aerosol effects in nighttime VIIRS radiance.",
            "The returned AERONET record ends on 2025-04-03 despite a request through 2025-05-31; missing later observations are not zero AOD.",
            f"The sample contains {len(pairs)} unique matched dates, including {sum(p['date'].year == 2025 for p in pairs)} in 2025; results are exploratory and sensitive to station and temporal coverage.",
        ],
        "disposition": "Retain as independent near-border ground-AOD consistency evidence. Do not close the independent dust-residual gate, infer dust causality, or apply any VIIRS production correction.",
        "production_outputs_modified": False,
        "raw_viirs_data_modified": False,
        "license_or_terms_accepted": False,
        "account_created": False,
    }
    return audit, pairs


def write_outputs(
    audit: dict[str, Any], pairs: list[dict[str, Any]], output_dir: Path
) -> None:
    output_dir = output_dir.resolve()
    if output_dir.exists():
        raise FileExistsError(f"Refusing existing output directory: {output_dir}")
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(
        tempfile.mkdtemp(prefix=output_dir.name + ".", dir=output_dir.parent)
    )
    try:
        summary_path = staging / "aeronet_migal_maiac_collocation_audit.json"
        pairs_path = staging / "aeronet_migal_maiac_collocation_pairs.csv"
        with summary_path.open("x", encoding="utf-8", newline="") as stream:
            json.dump(audit, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        fields = [
            "date",
            "granule",
            "orbit",
            "overpass_start_utc",
            "overpass_end_utc",
            "overpass_midpoint_utc",
            "aeronet_datetime_utc",
            "time_delta_minutes",
            "maiac_aod550",
            "aeronet_aod500",
            "aeronet_aod550",
            "aeronet_coarse_aod500",
            "aeronet_angstrom_exponent",
            "qa_value",
            "aerosol_model",
        ]
        with pairs_path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for pair in pairs:
                writer.writerow(
                    {
                        key: value.isoformat()
                        if isinstance(value, (dt.date, dt.datetime))
                        else value
                        for key, value in pair.items()
                        if key in fields
                    }
                )
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(staging, output_dir)
    except Exception:
        if staging.exists():
            import shutil

            shutil.rmtree(staging)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="New, nonexistent directory for the audit JSON and matched-pair CSV.",
    )
    args = parser.parse_args()
    audit, pairs = run_audit()
    write_outputs(audit, pairs, args.output_dir)
    print(
        json.dumps(
            {
                "status": audit["status"],
                "unique_date_pairs": audit["collocation"]["unique_date_pairs"],
                "spearman_rho": audit["collocation"]["maiac_vs_aeronet_total_aod550"][
                    "spearman_rho"
                ],
                "rmse": audit["collocation"]["maiac_vs_aeronet_total_aod550"]["rmse"],
                "output_dir": str(args.output_dir.resolve()),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
