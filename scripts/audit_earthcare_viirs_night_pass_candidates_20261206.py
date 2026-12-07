from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
BOUNDARY = ROOT / "data/processed/boundaries/syria_adm.gpkg"
OUTPUT = CLOSURE / "earthcare_viirs_night_pass_candidates_2026_12_06"
STAC_URL = "https://catalog.maap.eo.esa.int/catalogue/search"
CMR_URL = "https://cmr.earthdata.nasa.gov/search/granules.json"
COLLECTION = "EarthCAREL2Validated_MAAP"
PRODUCT_TYPE = "ATL_TC__2A"
BBOX = [25.0, 29.0, 43.0, 40.0]
TARGET_DATE = "2024-08-11"
TARGET_ID = "ECA_EXBA_ATL_TC__2A_20240811T225622Z_20250904T171112Z_01167B"
EASTERN_GOVERNORATES = {"Al-Hasakeh", "Deir-ez-Zor", "Ar-Raqqa"}
MAIAC_DATES = ("2024-08-07", "2024-08-14")
VIIRS_PRODUCTS = ("VNP46A1", "VJ146A1", "VNP46A2", "VJ146A2")


def is_night_pass(timestamp: str) -> bool:
    hour = int(timestamp[11:13])
    return hour >= 18 or hour < 7


def line_governorate_lengths(
    geometry: dict[str, Any], adm1: gpd.GeoDataFrame
) -> dict[str, float]:
    line = gpd.GeoSeries([shape(geometry)], crs="EPSG:4326").to_crs("EPSG:6933").iloc[0]
    result: dict[str, float] = {}
    for _, row in adm1.iterrows():
        intersection = line.intersection(row.geometry)
        if not intersection.is_empty:
            result[str(row["adm1_name"])] = round(float(intersection.length / 1000), 3)
    return result


def summarize_maiac(date: str) -> dict[str, Any]:
    source = (
        CLOSURE
        / "mcd19a2_8day_sample_2023_2025"
        / date
        / f"mcd19a2_sample_{date.replace('-', '_')}_syria_orbit_governorates_v1.csv"
    )
    frame = pd.read_csv(source)
    frame = frame[frame["governorate_en"].isin(EASTERN_GOVERNORATES)]
    rows = []
    for (governorate, timestamp), group in frame.groupby(
        ["governorate_en", "orbit_timestamp"], sort=True
    ):
        rows.append(
            {
                "governorate": str(governorate),
                "orbit_timestamp": str(timestamp),
                "footprint_pixels": int(group["footprint_pixels"].sum()),
                "aod_qa_valid_records": int(group["aod_qa_valid_records"].sum()),
                "aod_best_quality_records": int(
                    group["aod_best_quality_records"].sum()
                ),
                "dust_model_valid_records": int(
                    group["dust_model_valid_records"].sum()
                ),
                "dust_model_best_quality_records": int(
                    group["dust_model_best_quality_records"].sum()
                ),
            }
        )
    return {"date": date, "source": str(source.relative_to(ROOT)), "rows": rows}


def run() -> dict[str, Any]:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUTPUT}")

    adm1 = gpd.read_file(BOUNDARY, layer="adm1_governorates").to_crs("EPSG:6933")
    params = {
        "collections": COLLECTION,
        "bbox": ",".join(str(value) for value in BBOX),
        "datetime": "2024-01-01T00:00:00Z/2025-01-01T00:00:00Z",
        "filter": f"product:type = '{PRODUCT_TYPE}'",
        "filter-lang": "cql2-text",
        "limit": 500,
    }
    response = requests.get(STAC_URL, params=params, timeout=90)
    response.raise_for_status()
    features = response.json().get("features", [])
    if not features:
        raise RuntimeError("No EarthCARE ATL_TC features returned")

    night_intersections = []
    for feature in features:
        properties = feature.get("properties", {})
        timestamp = properties.get("start_datetime") or properties.get("datetime")
        geometry = feature.get("geometry")
        if not timestamp or not geometry or not is_night_pass(timestamp):
            continue
        lengths = line_governorate_lengths(geometry, adm1)
        if not lengths:
            continue
        eastern = {
            key: value for key, value in lengths.items() if key in EASTERN_GOVERNORATES
        }
        if eastern:
            night_intersections.append(
                {
                    "id": feature.get("id"),
                    "start_datetime_utc": timestamp,
                    "end_datetime_utc": properties.get("end_datetime"),
                    "governorate_intersection_km": eastern,
                    "product_type": properties.get("product:type"),
                }
            )

    candidate = next(
        (row for row in night_intersections if row["id"] == TARGET_ID), None
    )
    if candidate is None:
        raise RuntimeError("Selected candidate no longer intersects eastern Syria")

    cmr_rows = []
    for short_name in VIIRS_PRODUCTS:
        cmr_params = {
            "short_name": short_name,
            "temporal": f"{TARGET_DATE}T00:00:00Z,{TARGET_DATE}T23:59:59Z",
            "bounding_box": "35,32,43,38",
            "page_size": 100,
        }
        cmr_response = requests.get(
            CMR_URL,
            params=cmr_params,
            headers={"Accept": "application/json"},
            timeout=90,
        )
        cmr_response.raise_for_status()
        entries = cmr_response.json().get("feed", {}).get("entry", [])
        for entry in entries:
            if str(entry.get("time_start", "")).startswith(TARGET_DATE):
                cmr_rows.append(
                    {
                        "short_name": short_name,
                        "producer_granule_id": entry.get("producer_granule_id"),
                        "time_start": entry.get("time_start"),
                        "online_access_flag": entry.get("online_access_flag"),
                    }
                )

    maiac = [summarize_maiac(date) for date in MAIAC_DATES]
    dust_totals = {}
    for sample in maiac:
        for row in sample["rows"]:
            key = (sample["date"], row["governorate"])
            dust_totals.setdefault(key, 0)
            dust_totals[key] += row["dust_model_best_quality_records"]

    audit = {
        "audit": "EarthCARE nighttime pass and same-date VIIRS metadata candidate screen",
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "status": "PASS_CANDIDATE_METADATA_ONLY_AUTHENTICATED_DOWNLOAD_AND_PIXEL_COLLOCATION_PENDING",
        "stac": {
            "endpoint": STAC_URL,
            "collection": COLLECTION,
            "product_type": PRODUCT_TYPE,
            "bbox_wgs84": BBOX,
            "year": 2024,
            "features_returned": len(features),
            "nighttime_tracks_intersecting_eastern_governorates": len(
                night_intersections
            ),
            "candidate": candidate,
        },
        "candidate_earthcare_products": [
            {
                "product_type": "ATL_FM__2A",
                "id": "ECA_EXBA_ATL_FM__2A_20240811T225622Z_20250904T144147Z_01167B",
                "bytes": 4324124,
            },
            {
                "product_type": "ATL_AER_2A",
                "id": "ECA_EXBA_ATL_AER_2A_20240811T225622Z_20250904T171025Z_01167B",
                "bytes": 43192539,
            },
            {
                "product_type": "ATL_TC__2A",
                "id": TARGET_ID,
                "bytes": 17318100,
            },
        ],
        "viirs_cmr_metadata": {
            "endpoint": CMR_URL,
            "target_utc_date": TARGET_DATE,
            "granules": cmr_rows,
            "granule_count": len(cmr_rows),
            "data_downloaded": False,
        },
        "maiac_context": {
            "samples": maiac,
            "dust_model_best_quality_totals": [
                {
                    "date": date,
                    "governorate": governorate,
                    "records": count,
                }
                for (date, governorate), count in sorted(dust_totals.items())
            ],
            "interpretation": "MAIAC best-quality dust-model records are sparse and fall on 7 and 14 August, not on the 11 August EarthCARE pass date. These are temporal context only, not a same-time match.",
        },
        "limitations": [
            "STAC line intersections are catalogue geometry; ATLID profile coordinates in the HDF5 products have not been verified for this candidate.",
            "CMR confirms same-UTC-date VIIRS granule metadata for SNPP and NOAA-20, but the granules have not been downloaded or pixel-level observation times inspected.",
            "No same-pixel/same-time VIIRS residual match has been established.",
            "MAIAC samples are 3-4 days from the candidate pass and are not same-time corroboration.",
            "No dust causality or VIIRS correction is supported by this screening.",
        ],
        "download_status": {
            "earthcare_products_downloaded": False,
            "viirs_products_downloaded": False,
            "authentication_required": True,
            "raw_or_production_data_modified": False,
        },
        "release_status": "PARTIALLY_COMPLETE",
    }

    OUTPUT.mkdir(parents=False, exist_ok=False)
    (OUTPUT / "earthcare_viirs_night_pass_candidates_20261206.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (OUTPUT / "earthcare_viirs_eastern_night_passes_2024.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "id",
                "start_datetime_utc",
                "end_datetime_utc",
                "governorate_intersection_km",
                "product_type",
            ],
        )
        writer.writeheader()
        for row in night_intersections:
            writer.writerow(
                {
                    **row,
                    "governorate_intersection_km": json.dumps(
                        row["governorate_intersection_km"], ensure_ascii=False
                    ),
                }
            )

    markdown = [
        "# EarthCARE–VIIRS nighttime candidate screen",
        "",
        f"- STAC ATL_TC items in 2024 search: **{len(features)}**.",
        f"- Nighttime tracks intersecting eastern Syrian governorates: **{len(night_intersections)}**.",
        f"- Selected candidate: **{TARGET_ID}**.",
        "- Pass time: **2024-08-11 22:56:22–23:08:09 UTC**.",
        "- Track intersection: **Al-Hasakeh 116.9 km; Deir-ez-Zor 155.8 km**.",
        f"- Same-date VIIRS CMR granules found: **{len(cmr_rows)}** across four products (SNPP/NOAA-20, A1/A2).",
        "- MAIAC dust context: best-quality dust records in Deir ez-Zor on 7 August (3) and 14 August (2); neither is same-time with the 11 August pass.",
        "",
        "## Disposition",
        "",
        "This is the strongest metadata-level nighttime candidate found in the current screen because the EarthCARE track crosses both eastern governorates and CMR lists same-date SNPP/NOAA-20 daily products. It is not yet a collocation: EarthCARE HDF profile coordinates, VIIRS pixels/UTC observation times, and residual values have not been inspected.",
        "",
        "No authenticated data downloads, raw-data changes, production changes, causal claims, or radiance corrections were made.",
        "",
        "Release status remains **PARTIALLY_COMPLETE**.",
        "",
    ]
    (OUTPUT / "README.md").write_text("\n".join(markdown), encoding="utf-8")
    print(json.dumps(audit, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run()
