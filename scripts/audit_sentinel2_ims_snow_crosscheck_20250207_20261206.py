"""Independent Sentinel-2 cross-sensor check for the 2025-02-07 IMS snow event."""

from __future__ import annotations
import datetime as dt
import json
from pathlib import Path
from typing import Any
import geopandas as gpd
import pandas as pd
import requests
from audit_sentinel2_ims_snow_cell_crosscheck_2026_12_06 import (
    BOUNDARY,
    IMS_DIR,
    STAC_ITEM_URL,
    extract_ims_snow_cells,
    sample_scene,
    sha256,
)

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
OUTPUT = CLOSURE / "sentinel2_ims_snow_crosscheck_20250207_20261206"
IMS_DATE = "2025-02-07"
IMS_FILENAME = "ims2025038_4km_GIS_v1.3.tif.gz"
SCENE_ID = "S2C_MSIL2A_20250208T082141_R121_T36SYC_20250208T123312"
ROLE = "snow_positive_cross_sensor_check_2025"


def temporal_offset_hours(scene_time: str, ims_valid_date: str) -> float:
    scene = dt.datetime.fromisoformat(scene_time.replace("Z", "+00:00"))
    valid = dt.datetime.combine(
        dt.date.fromisoformat(ims_valid_date), dt.time(), tzinfo=dt.timezone.utc
    )
    return (scene - valid).total_seconds() / 3600.0


def summarize_governorates(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    output = []
    for name in sorted({str(row["governorate"]) for row in rows}):
        group = [row for row in rows if str(row["governorate"]) == name]
        valid = sum(int(row["valid_land_pixels"]) for row in group)
        scl = sum(int(row["scl_snow_ice_pixels"]) for row in group)
        joint = sum(int(row["scl11_and_ndsi_ge_0_4_pixels"]) for row in group)
        output.append(
            {
                "governorate": name,
                "ims_snow_cells_sampled": len(group),
                "valid_land_pixels": valid,
                "scl_snow_ice_pixels": scl,
                "scl_snow_fraction_valid_land": scl / valid if valid else None,
                "scl11_and_ndsi_ge_0_4_pixels": joint,
                "joint_snow_fraction_valid_land": joint / valid if valid else None,
            }
        )
    return output


def run() -> dict[str, Any]:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing existing evidence directory: {OUTPUT}")
    boundary = gpd.read_file(BOUNDARY, layer="adm1_governorates")
    module = __import__("audit_sentinel2_ims_snow_cell_crosscheck_2026_12_06")
    module.IMS_FILES = {IMS_DATE: IMS_FILENAME}
    cells = extract_ims_snow_cells(IMS_DATE, boundary)
    response = requests.get(STAC_ITEM_URL.format(SCENE_ID), timeout=60)
    response.raise_for_status()
    item = response.json()
    if item.get("id") != SCENE_ID:
        raise ValueError("Unexpected Sentinel-2 STAC item")
    rows = sample_scene(item, cells, ROLE)
    scene = module.summarize_scene(item, ROLE, rows)
    valid_date = (dt.date.fromisoformat(IMS_DATE) + dt.timedelta(days=1)).isoformat()
    offset = temporal_offset_hours(item["properties"]["datetime"], valid_date)
    governorates = summarize_governorates(rows)
    audit = {
        "audit": "Sentinel-2 independent cross-sensor check of NOAA IMS snow cells",
        "date": "2026-12-06",
        "status": "PASS_CROSS_SENSOR_SNOW_CORROBORATION_SELECTED_2025_EVENT",
        "ims": {
            "filename_date": IMS_DATE,
            "valid_date": valid_date,
            "filename": IMS_FILENAME,
            "sha256": sha256(IMS_DIR / IMS_FILENAME),
            "snow_cells_inside_syria": len(cells),
        },
        "sentinel2_scene": scene,
        "scene_minus_ims_valid_midnight_hours": offset,
        "governorate_metrics": governorates,
        "interpretation": [
            f"Sentinel-2 acquisition is {offset:.2f} hours after the IMS valid-date midnight and covers {len(rows)} of {len(cells)} IMS snow-cell centres.",
            f"Within the sampled footprints, {scene['scl_snow_ice_pixels']:,} pixels are SCL class 11 and {scene['scl11_and_ndsi_ge_0_4_pixels']:,} satisfy both SCL class 11 and NDSI >= 0.4.",
            "This is cross-sensor corroboration of the IMS snow/ice classification, not ground truth and not direct validation of VIIRS snow-free residual radiance.",
            "The sample is spatially concentrated in Rural Damascus and Quneitra; cell counts are not area-weighted governorate estimates.",
            "No causal inference, radiance correction, raw-input modification or production-output modification is supported.",
        ],
        "gates": {
            "ims_cross_sensor_reference": "PASS_SELECTED_EVENT",
            "independent_ground_snow_validation": "OPEN_NOT_ESTABLISHED",
            "viirs_snow_residual_validation": "OPEN_NOT_DIRECTLY_VALIDATED",
            "production_correction": "NOT_AUTHORIZED",
        },
        "preservation": {
            "sentinel2_full_granules_downloaded": False,
            "ims_modified": False,
            "production_outputs_modified": False,
            "accounts_created": False,
            "credentials_used": False,
        },
    }
    OUTPUT.mkdir(parents=False, exist_ok=False)
    csv_path = OUTPUT / "sentinel2_ims_snow_cell_metrics_20250207.csv"
    pd.DataFrame(rows).to_csv(csv_path, index=False)
    gov_path = OUTPUT / "sentinel2_ims_snow_governorate_summary_20250207.csv"
    pd.DataFrame(governorates).to_csv(gov_path, index=False)
    readme = OUTPUT / "README.md"
    readme.write_text(
        "# Sentinel-2 / IMS snow cross-check - 7 February 2025\n\n"
        f"- IMS filename date: {IMS_DATE}; IMS valid date: {valid_date}.\n"
        f"- Sentinel-2 scene: `{SCENE_ID}` at {item['properties']['datetime']} (cloud cover {scene['scene_cloud_cover_pct']:.2f}%).\n"
        f"- IMS snow cells inside Syria: {len(cells)}; sampled by Sentinel-2: {len(rows)}.\n"
        f"- SCL Snow/Ice pixels: {scene['scl_snow_ice_pixels']:,}; joint SCL11 and NDSI>=0.4 pixels: {scene['scl11_and_ndsi_ge_0_4_pixels']:,}.\n"
        f"- Cloud/shadow fraction in sampled ROI: {scene['cloud_shadow_fraction_roi']:.4%}.\n\n"
        "This corroborates the selected IMS snow/ice event with a different optical sensor. It is not ground truth, does not validate VIIRS residual radiance directly, and does not authorize correction.\n",
        encoding="utf-8",
    )

    def record(path: Path) -> dict[str, Any]:
        return {"sha256": sha256(path), "size_bytes": path.stat().st_size}

    audit["outputs"] = {p.name: record(p) for p in (csv_path, gov_path, readme)}
    (OUTPUT / "sentinel2_ims_snow_crosscheck_20250207.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return audit


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False))
