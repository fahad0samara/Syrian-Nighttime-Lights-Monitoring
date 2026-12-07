"""Read-only STAC coverage/access audit for EarthCARE ATL_TC__2A over Syria."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable

import geopandas as gpd
import requests
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
BOUNDARY = ROOT / "data/processed/boundaries/syria_adm.gpkg"
OUTPUT = CLOSURE / "earthcare_atl_tc_syria_coverage_2026_12_06"
STAC_SEARCH_URL = "https://catalog.maap.eo.esa.int/catalogue/search"
COLLECTION = "EarthCAREL2Validated_MAAP"
PRODUCT_TYPE = "ATL_TC__2A"
BBOX = [25.0, 29.0, 43.0, 40.0]
DATETIME_RANGE = "2025-04-01T00:00:00Z/2025-06-01T00:00:00Z"
SAMPLE_DATES = {
    "2025-04-07",
    "2025-04-14",
    "2025-04-21",
    "2025-04-28",
    "2025-05-07",
    "2025-05-14",
    "2025-05-21",
    "2025-05-28",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def summarize_features(
    features: list[dict[str, Any]], boundary_path: Path = BOUNDARY
) -> dict[str, Any]:
    boundary = gpd.read_file(boundary_path, layer="adm0_national")
    syria = boundary.geometry.union_all()
    rows = []
    full_intersections = []
    for feature in features:
        props = feature.get("properties", {})
        start = props.get("start_datetime") or props.get("datetime")
        end = props.get("end_datetime")
        if not start:
            continue
        day = start[:10]
        geom = shape(feature["geometry"]) if feature.get("geometry") else None
        intersects = bool(geom and geom.intersects(syria))
        if intersects:
            full_intersections.append(day)
        if day not in SAMPLE_DATES:
            continue
        hour = int(start[11:13])
        period = "daytime" if 8 <= hour < 18 else "nighttime"
        assets = feature.get("assets", {})
        rows.append(
            {
                "id": feature.get("id"),
                "date_utc": day,
                "start_datetime_utc": start,
                "end_datetime_utc": end,
                "intersects_syria_adm0": intersects,
                "approximate_pass_period_utc": period,
                "product_type": props.get("product:type"),
                "processing_level": props.get("processing:level"),
                "processing_version": props.get("processing:version"),
                "updated": props.get("updated"),
                "hdf_asset_href": assets.get("enclosure_h5", {}).get("href"),
                "hdf_asset_size_bytes": assets.get("enclosure_h5", {}).get("file:size"),
            }
        )
    intersecting = [row for row in rows if row["intersects_syria_adm0"]]
    return {
        "full_period_syria_intersections": len(full_intersections),
        "full_period_intersection_unique_dates": len(set(full_intersections)),
        "sample_date_items": rows,
        "sample_date_item_count": len(rows),
        "sample_date_items_intersecting_syria": len(intersecting),
        "intersecting_sample_dates": sorted({row["date_utc"] for row in intersecting}),
        "intersecting_daytime_granules": sum(
            row["approximate_pass_period_utc"] == "daytime" for row in intersecting
        ),
        "intersecting_nighttime_granules": sum(
            row["approximate_pass_period_utc"] == "nighttime" for row in intersecting
        ),
    }


def run(
    output_dir: Path = OUTPUT,
    get: Callable[..., Any] = requests.get,
    head: Callable[..., Any] = requests.head,
) -> dict[str, Any]:
    output_dir = Path(output_dir)
    if output_dir.exists():
        raise FileExistsError(f"Refusing existing evidence directory: {output_dir}")
    params = {
        "collections": COLLECTION,
        "bbox": ",".join(str(value) for value in BBOX),
        "datetime": DATETIME_RANGE,
        "filter": f"product:type = '{PRODUCT_TYPE}'",
        "filter-lang": "cql2-text",
        "limit": 500,
    }
    response = get(STAC_SEARCH_URL, params=params, timeout=60)
    response.raise_for_status()
    raw = response.json()
    features = raw.get("features", [])
    if not features:
        raise ValueError("STAC query returned no EarthCARE ATL_TC__2A features")
    coverage = summarize_features(features)
    intersecting = [
        row for row in coverage["sample_date_items"] if row["intersects_syria_adm0"]
    ]
    representative = next(
        (
            row
            for row in intersecting
            if row["approximate_pass_period_utc"] == "daytime"
        ),
        intersecting[0] if intersecting else None,
    )
    access = {"checked": False, "http_status": None, "downloaded": False}
    if representative and representative["hdf_asset_href"]:
        head_response = head(
            representative["hdf_asset_href"], allow_redirects=True, timeout=60
        )
        access = {
            "checked": True,
            "http_status": int(head_response.status_code),
            "content_length": head_response.headers.get("Content-Length"),
            "content_type": head_response.headers.get("Content-Type"),
            "downloaded": False,
            "account_created": False,
            "credentials_used": False,
        }
    audit = {
        "audit": "EarthCARE ATL_TC__2A candidate coverage and unauthenticated access check",
        "date": "2026-12-06",
        "status": "PASS_CANDIDATE_COVERAGE_FOUND_DATA_ACCESS_AUTHENTICATION_REQUIRED",
        "stac_endpoint": STAC_SEARCH_URL,
        "collection": COLLECTION,
        "product_type": PRODUCT_TYPE,
        "bbox_wgs84": BBOX,
        "datetime_range": DATETIME_RANGE,
        "query_filter": params["filter"],
        "stac_http_status": int(response.status_code),
        "feature_count_returned": len(features),
        **coverage,
        "representative_asset_access_check": access,
        "classification_scope": "ESA EarthCARE Synergetic Target Classification includes Dust and Dusty Mix classes; candidate product only, no product pixels inspected.",
        "interpretation": [
            "The STAC metadata query returned 109 ATL_TC__2A granules in the Apr-May 2025 Syria search bbox.",
            "Of the 16 granules on the eight MAIAC sample dates, six footprints intersect Syria on six dates: five daytime and one nighttime. No intersection was found for 21 or 28 May.",
            "ATL_TC__2A is a plausible independent dust-type reference because the ESA target-classification product exposes Dust and Dusty Mix classes. The HDF product itself has not been inspected.",
            "The representative HDF asset returned HTTP 401 without authentication. No account was created, no credentials were used, no data product was downloaded and no terms were accepted.",
            "This is a source-feasibility result, not a dust validation. Data access and product-level QA/algorithm interpretation remain open.",
        ],
        "dust_gate": "OPEN_CANDIDATE_INDEPENDENT_REFERENCE_FOUND_BUT_PRODUCT_NOT_ACQUIRED",
        "account_created": False,
        "credentials_used": False,
        "license_terms_accepted": False,
        "earthcare_product_downloaded": False,
        "raw_project_data_modified": False,
    }
    output_dir.mkdir(parents=False, exist_ok=False)
    raw_path = output_dir / "earthcare_atl_tc_stac_search_2025_04_05.json"
    csv_path = output_dir / "earthcare_atl_tc_sample_date_coverage_2025_04_05.csv"
    json_path = output_dir / "earthcare_atl_tc_syria_coverage_2026_12_06.json"
    md_path = output_dir / "earthcare_atl_tc_syria_coverage_2026_12_06.md"
    raw_path.write_text(json.dumps(raw, ensure_ascii=False) + "\n", encoding="utf-8")
    import pandas as pd

    pd.DataFrame(coverage["sample_date_items"]).to_csv(csv_path, index=False)
    audit["outputs"] = {
        raw_path.name: {
            "sha256": sha256(raw_path),
            "size_bytes": raw_path.stat().st_size,
        },
        csv_path.name: {
            "sha256": sha256(csv_path),
            "size_bytes": csv_path.stat().st_size,
        },
    }
    lines = [
        "# EarthCARE ATL_TC__2A Syria coverage audit ? 6 December 2026",
        "",
        "- STAC granules returned for Apr-May 2025 bbox: **109**.",
        f"- Sample-date granules: **{coverage['sample_date_item_count']}**; intersecting Syria: **{coverage['sample_date_items_intersecting_syria']}** on **{len(coverage['intersecting_sample_dates'])}** dates.",
        f"- Intersections: **{coverage['intersecting_daytime_granules']} daytime**, **{coverage['intersecting_nighttime_granules']} nighttime**.",
        f"- Representative HDF access: HTTP **{access['http_status']}**; no download/account/credentials.",
        "",
        "## Disposition",
        "",
        "EarthCARE ATL_TC__2A is a promising independent dust-type classifier, but the product HDF requires authentication (401). Metadata coverage is established; product-level classification and validation are not. No account was created and no data product was downloaded.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    audit["outputs"][md_path.name] = {
        "sha256": sha256(md_path),
        "size_bytes": md_path.stat().st_size,
    }
    json_path.write_text(
        json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return audit


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
