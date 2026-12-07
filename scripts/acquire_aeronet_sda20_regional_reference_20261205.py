"""Acquire AERONET Version 3 SDA Level 2.0 regional coarse-mode AOD data.

This is a regional comparator only. It does not create in-country Syrian
validation evidence and must not be used as a dust-specific ground-truth label.
"""
from __future__ import annotations

import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import geopandas as gpd
import pandas as pd
import requests
from pyproj import CRS, Transformer
from shapely.geometry import Point

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution from scripts directory
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
API_URL = "https://aeronet.gsfc.nasa.gov/cgi-bin/print_web_data_v3"
REQUEST_PARAMS = {
    "year": 2023,
    "month": 1,
    "day": 1,
    "year2": 2025,
    "month2": 5,
    "day2": 31,
    "lat1": 29.0,
    "lon1": 25.0,
    "lat2": 40.0,
    "lon2": 43.0,
    "SDA20": 1,
    "AVG": 20,
    "if_no_html": 1,
}
DEFAULT_OUTPUT = ROOT / "data/raw/aeronet_sda20_eastern_med_2023_2025"
DEFAULT_BOUNDARY = ROOT / "data/processed/boundaries/syria_adm.gpkg"
TRANSACTION = "aeronet_sda20_regional"
OUTPUT_NAMES = [
    "aeronet_sda20_daily_all_sites_2023_2025.txt",
    "aeronet_sda20_daily_regional_2023_2025.csv",
    "aeronet_sda20_site_inventory_2023_2025.csv",
    "aeronet_sda20_regional_summary_2023_2025.json",
    "source_manifest.json",
]
DATE_COLUMN = "Date_(dd:mm:yyyy)"


def _find_column(columns: list[str], token: str) -> str:
    exact = [c for c in columns if c.strip().lower() == token.lower()]
    if len(exact) == 1:
        return exact[0]
    prefix = [c for c in columns if c.strip().lower().startswith(token.lower())]
    if len(prefix) == 1:
        return prefix[0]
    matches = [c for c in columns if token.lower() in c.lower()]
    preferred = [
        c for c in matches
        if not c.strip().startswith("N[")
        and not any(term in c.upper() for term in ("RMSE", "ERROR", "REGRESSION", "2ND_ORDER"))
    ]
    if len(preferred) != 1:
        raise ValueError(f"Expected one AERONET column containing {token!r}; found {matches}")
    return preferred[0]



def parse_aeronet_sda20_text(text: str) -> tuple[pd.DataFrame, dict[str, str]]:
    lines = text.splitlines()
    header_index = next(
        (i for i, line in enumerate(lines) if line.startswith("AERONET_Site,")),
        None,
    )
    if header_index is None:
        raise ValueError("AERONET CSV header not found")
    header_lines = lines[:header_index]
    if not any("SDA Version 4.1" in line for line in header_lines):
        raise ValueError("Expected AERONET SDA Version 4.1 response")
    if not any("SDA Retrieval Level 2.0" in line for line in header_lines):
        raise ValueError("Expected AERONET SDA Level 2.0 response")

    frame = pd.read_csv(io.StringIO(text), skiprows=header_index, dtype=str)
    frame.columns = [str(c).strip() for c in frame.columns]
    frame = frame.loc[:, ~frame.columns.str.match(r"^Unnamed")]
    required_tokens = [
        "AERONET_Site",
        DATE_COLUMN,
        "Data_Quality_Level",
        "Site_Latitude",
        "Site_Longitude",
        "Coarse_Mode_AOD_500nm",
        "Fine_Mode_AOD_500nm",
        "Total_AOD_500nm",
    ]
    resolved = {token: _find_column(list(frame.columns), token) for token in required_tokens}

    frame["date"] = pd.to_datetime(
        frame[resolved[DATE_COLUMN]], format="%d:%m:%Y", errors="coerce"
    )
    frame = frame.loc[
        frame["date"].between(pd.Timestamp("2023-01-01"), pd.Timestamp("2025-05-31"))
    ].copy()
    frame["data_quality_level"] = frame[resolved["Data_Quality_Level"]].astype(str).str.strip()
    frame = frame.loc[frame["data_quality_level"].str.lower().eq("lev20")].copy()
    if frame.empty:
        raise ValueError("No Level 2.0 SDA observations in the requested period")

    out = pd.DataFrame(
        {
            "site_name": frame[resolved["AERONET_Site"]].astype(str).str.strip(),
            "date": frame["date"].dt.strftime("%Y-%m-%d"),
            "time_local": frame[_find_column(list(frame.columns), "Time_(hh:mm:ss)")].astype(str).str.strip(),
            "latitude": pd.to_numeric(frame[resolved["Site_Latitude"]], errors="coerce"),
            "longitude": pd.to_numeric(frame[resolved["Site_Longitude"]], errors="coerce"),
            "coarse_mode_aod_500nm": pd.to_numeric(frame[resolved["Coarse_Mode_AOD_500nm"]], errors="coerce"),
            "fine_mode_aod_500nm": pd.to_numeric(frame[resolved["Fine_Mode_AOD_500nm"]], errors="coerce"),
            "total_aod_500nm": pd.to_numeric(frame[resolved["Total_AOD_500nm"]], errors="coerce"),
            "data_quality_level": frame["data_quality_level"],
        }
    )
    elev = next((c for c in frame.columns if "Site_Elevation" in c), None)
    if elev:
        out["site_elevation_m"] = pd.to_numeric(frame[elev], errors="coerce")
    fmf = next((c for c in frame.columns if "FineModeFraction_500nm" in c), None)
    if fmf:
        out["fine_mode_fraction_500nm"] = pd.to_numeric(frame[fmf], errors="coerce")
    ncoarse = next((c for c in frame.columns if c.startswith("N[") and "Coarse_Mode_AOD_500nm" in c), None)
    if ncoarse:
        out["n_coarse_mode_observations"] = pd.to_numeric(frame[ncoarse], errors="coerce")

    missing_sentinel_counts = {}
    for column in [
        "coarse_mode_aod_500nm",
        "fine_mode_aod_500nm",
        "total_aod_500nm",
        "fine_mode_fraction_500nm",
        "n_coarse_mode_observations",
    ]:
        if column in out:
            values = pd.to_numeric(out[column], errors="coerce")
            sentinel = values <= -900
            missing_sentinel_counts[column] = int(sentinel.sum())
            out[column] = values.mask(sentinel)
    out["coarse_mode_aod_nonnegative"] = out["coarse_mode_aod_500nm"].ge(0)

    if out["site_name"].isna().any() or out[["latitude", "longitude"]].isna().any().any():
        raise ValueError("AERONET response contains missing site identifiers or coordinates")
    if not out["data_quality_level"].str.lower().eq("lev20").all():
        raise ValueError("Non-Level-2.0 records passed the AERONET quality filter")
    negative_counts = {
        column: int((out[column].dropna() < 0).sum())
        for column in ["coarse_mode_aod_500nm", "fine_mode_aod_500nm", "total_aod_500nm"]
    }
    return out.sort_values(["site_name", "date", "time_local"]).reset_index(drop=True), {
        "sda_version": "4.1",
        "retrieval_level": "2.0",
        "header": "\n".join(header_lines),
        "missing_sentinel_counts": missing_sentinel_counts,
        "negative_value_counts": negative_counts,
        "missing_sentinel_value": -999.0,
    }


def build_site_inventory(
    observations: pd.DataFrame, boundary_path: Path = DEFAULT_BOUNDARY
) -> tuple[pd.DataFrame, dict[str, Any]]:
    polygons = gpd.read_file(boundary_path, layer="adm1_governorates").to_crs("EPSG:4326")
    syria_wgs84 = polygons.geometry.union_all()
    local_crs = CRS.from_proj4(
        "+proj=aeqd +lat_0=35 +lon_0=38 +datum=WGS84 +units=m +no_defs"
    )
    syria_local = gpd.GeoSeries([syria_wgs84], crs="EPSG:4326").to_crs(local_crs).iloc[0]
    transformer = Transformer.from_crs("EPSG:4326", local_crs, always_xy=True)
    rows = []
    for site, group in observations.groupby("site_name", sort=True):
        lat = float(group["latitude"].iloc[0])
        lon = float(group["longitude"].iloc[0])
        x, y = transformer.transform(lon, lat)
        point = Point(x, y)
        inside = bool(syria_local.covers(point))
        distance_km = 0.0 if inside else float(point.distance(syria_local.boundary) / 1000.0)
        coarse = group["coarse_mode_aod_500nm"].dropna()
        coarse_nonnegative = coarse.loc[coarse >= 0]
        rows.append(
            {
                "site_name": site,
                "latitude": lat,
                "longitude": lon,
                "first_date": group["date"].min(),
                "last_date": group["date"].max(),
                "daily_records": int(len(group)),
                "valid_coarse_mode_aod_records": int(coarse.size),
                "missing_coarse_mode_aod_records": int(group["coarse_mode_aod_500nm"].isna().sum()),
                "negative_coarse_mode_aod_records": int((coarse < 0).sum()),
                "nonnegative_coarse_mode_aod_records": int(coarse_nonnegative.size),
                "mean_coarse_mode_aod_all_nonmissing": float(coarse.mean()) if not coarse.empty else None,
                "mean_nonnegative_coarse_mode_aod_500nm": float(coarse_nonnegative.mean()) if not coarse_nonnegative.empty else None,
                "median_nonnegative_coarse_mode_aod_500nm": float(coarse_nonnegative.median()) if not coarse_nonnegative.empty else None,
                "p95_nonnegative_coarse_mode_aod_500nm": float(coarse_nonnegative.quantile(0.95)) if not coarse_nonnegative.empty else None,
                "inside_syria_adm1": inside,
                "distance_to_syria_boundary_km": round(distance_km, 3),
                "within_500km_of_syria": distance_km <= 500.0,
            }
        )
    inventory = pd.DataFrame(rows).sort_values("distance_to_syria_boundary_km").reset_index(drop=True)
    summary = {
        "governorate_polygon_count": int(len(polygons)),
        "sites_in_bbox": int(len(inventory)),
        "sites_inside_syria": int(inventory["inside_syria_adm1"].sum()),
        "sites_within_500km": int(inventory["within_500km_of_syria"].sum()),
        "nearest_site_distance_km": float(inventory["distance_to_syria_boundary_km"].min()),
        "nearest_site_name": str(inventory.iloc[0]["site_name"]),
    }
    return inventory, summary


def acquire(
    output_dir: Path = DEFAULT_OUTPUT,
    boundary_path: Path = DEFAULT_BOUNDARY,
    request_get: Callable[..., Any] = requests.get,
) -> str:
    output_dir = Path(output_dir)
    existing = [output_dir / name for name in OUTPUT_NAMES if (output_dir / name).exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing AERONET output set: "
            + ", ".join(str(path) for path in existing)
        )
    response = request_get(
        API_URL,
        params=REQUEST_PARAMS,
        timeout=120,
        headers={"User-Agent": "Syrian-Nighttime-Lights-Monitoring/1.0"},
    )
    response.raise_for_status()
    raw_bytes = response.content
    raw_text = raw_bytes.decode("utf-8-sig", errors="strict")
    observations, version_info = parse_aeronet_sda20_text(raw_text)
    inventory, spatial_summary = build_site_inventory(observations, boundary_path)

    def _build(stage: Path) -> None:
        raw_path = stage / OUTPUT_NAMES[0]
        raw_path.write_bytes(raw_bytes)
        observations.to_csv(stage / OUTPUT_NAMES[1], index=False, encoding="utf-8-sig")
        inventory.to_csv(stage / OUTPUT_NAMES[2], index=False, encoding="utf-8-sig")
        summary = {
            "source": "NASA AERONET Version 3 SDA Level 2.0",
            "api_url": API_URL,
            "request_params": REQUEST_PARAMS,
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            "http_status": int(response.status_code),
            "response_content_type": response.headers.get("Content-Type"),
            "response_bytes": int(len(raw_bytes)),
            "response_sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "sda_version": version_info["sda_version"],
            "retrieval_level": version_info["retrieval_level"],
            "missing_sentinel_value": version_info["missing_sentinel_value"],
            "missing_sentinel_counts": version_info["missing_sentinel_counts"],
            "negative_value_counts_after_sentinel_mask": version_info["negative_value_counts"],
            "daily_average_mode": "AVG=20",
            "period": ["2023-01-01", "2025-05-31"],
            "bbox_lat_lon": [29.0, 25.0, 40.0, 43.0],
            "quality_filter": "Data_Quality_Level == lev20",
            "rows_after_filter": int(len(observations)),
            "site_count": int(observations["site_name"].nunique()),
            "spatial_summary": spatial_summary,
            "site_inventory": inventory.to_dict("records"),
            "limitations": [
                "All AERONET sites are outside Syria ADM1 in this queried bbox; regional comparator only.",
                "Coarse-mode AOD is not dust-specific; sea salt and other coarse aerosols can contribute.",
                "SDA inversion products are sparse and require suitable sky-scan geometry; absence is not zero aerosol.",
                "This acquisition does not close the independent Syrian dust-residual validation gate.",
            ],
            "citation_guidance": "Cite AERONET Version 3 and acknowledge site principal investigators per NASA AERONET data-use guidance.",
            "data_use_guidance_url": "https://aeronet.gsfc.nasa.gov/new_web/data_usage.html",
        }
        summary_path = stage / OUTPUT_NAMES[3]
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        file_hashes = {}
        for name in OUTPUT_NAMES[:4]:
            path = stage / name
            file_hashes[name] = {"size_bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        manifest = {
            "source": "NASA AERONET Version 3 SDA Level 2.0",
            "retrieved_utc": summary["retrieved_utc"],
            "api_url": API_URL,
            "request_params": REQUEST_PARAMS,
            "period": summary["period"],
            "quality_filter": summary["quality_filter"],
            "files": file_hashes,
        }
        (stage / OUTPUT_NAMES[4]).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return run_staged_output_set(output_dir, TRANSACTION, OUTPUT_NAMES, _build)


DEFAULT_INTERIM_OUTPUT = ROOT / "data/interim/aeronet_sda20_eastern_med_2023_2025_v2"
REPROCESS_OUTPUT_NAMES = [
    "aeronet_sda20_daily_regional_2023_2025.csv",
    "aeronet_sda20_site_inventory_2023_2025.csv",
    "aeronet_sda20_regional_summary_2023_2025.json",
    "source_manifest.json",
]


def reprocess_existing_raw(
    raw_path: Path = DEFAULT_OUTPUT / OUTPUT_NAMES[0],
    output_dir: Path = DEFAULT_INTERIM_OUTPUT,
    boundary_path: Path = DEFAULT_BOUNDARY,
) -> str:
    raw_path = Path(raw_path)
    if not raw_path.is_file():
        raise FileNotFoundError(raw_path)
    raw_bytes = raw_path.read_bytes()
    raw_text = raw_bytes.decode("utf-8-sig", errors="strict")
    observations, version_info = parse_aeronet_sda20_text(raw_text)
    inventory, spatial_summary = build_site_inventory(observations, boundary_path)
    raw_sha = hashlib.sha256(raw_bytes).hexdigest()

    def _build(stage: Path) -> None:
        observations.to_csv(stage / REPROCESS_OUTPUT_NAMES[0], index=False, encoding="utf-8-sig")
        inventory.to_csv(stage / REPROCESS_OUTPUT_NAMES[1], index=False, encoding="utf-8-sig")
        summary = {
            "source": "NASA AERONET Version 3 SDA Level 2.0",
            "raw_source_path": raw_path.relative_to(ROOT).as_posix(),
            "raw_source_sha256": raw_sha,
            "sda_version": version_info["sda_version"],
            "retrieval_level": version_info["retrieval_level"],
            "period": ["2023-01-01", "2025-05-31"],
            "quality_filter": "Data_Quality_Level == lev20",
            "missing_sentinel_value": version_info["missing_sentinel_value"],
            "missing_sentinel_counts": version_info["missing_sentinel_counts"],
            "negative_value_counts_after_sentinel_mask": version_info["negative_value_counts"],
            "rows_after_filter": int(len(observations)),
            "site_count": int(observations["site_name"].nunique()),
            "spatial_summary": spatial_summary,
            "site_inventory": inventory.to_dict("records"),
            "limitations": [
                "All AERONET sites are outside Syria ADM1 in this queried bbox; regional comparator only.",
                "Coarse-mode AOD is not dust-specific; sea salt and other coarse aerosols can contribute.",
                "The AERONET -999 fill value is masked as missing; other negative coarse-mode retrievals are retained and separately flagged.",
                "SDA inversion products are sparse and require suitable sky-scan geometry; absence is not zero aerosol.",
                "This acquisition does not close the independent Syrian dust-residual validation gate.",
            ],
            "citation_guidance": "Cite AERONET Version 3 and acknowledge site principal investigators per NASA AERONET data-use guidance.",
            "data_use_guidance_url": "https://aeronet.gsfc.nasa.gov/new_web/data_usage.html",
        }
        (stage / REPROCESS_OUTPUT_NAMES[2]).write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        files = {}
        for name in REPROCESS_OUTPUT_NAMES[:3]:
            path = stage / name
            files[name] = {"size_bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        manifest = {
            "source": "NASA AERONET Version 3 SDA Level 2.0",
            "raw_source_path": raw_path.relative_to(ROOT).as_posix(),
            "raw_source_sha256": raw_sha,
            "processing": "Mask -999 fill values as missing; retain and flag other negative retrievals; daily AVG=20; Data_Quality_Level lev20.",
            "files": files,
        }
        (stage / REPROCESS_OUTPUT_NAMES[3]).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return run_staged_output_set(Path(output_dir), "aeronet_sda20_reprocess", REPROCESS_OUTPUT_NAMES, _build)


if __name__ == "__main__":
    print(acquire())
