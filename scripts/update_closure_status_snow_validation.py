from __future__ import annotations

from closure_status_io import write_json_with_exclusive_backup

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"
STATUS = BASE / "closure_status.json"
ACQUISITION = BASE / "mod10cm_monthly_series_acquisition.json"
MOD10CM = BASE / "mod10cm_snow_2023_01_2025_05_summary.json"
MONTHS = BASE / "mod10cm_snow_2023_01_2025_05_monthly_summary.csv"
CROSS = BASE / "mod10cm_vnp46a3_snow_crossproduct_2023_01_2025_05_summary.json"
MOD10A1 = BASE / "mod10a1_snow_pilot_2024_02_13_syria_summary.json"
CODES = BASE / "mod10a1_snow_pilot_2024_02_13_code_histogram.json"


def main() -> None:
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    acquisition = json.loads(ACQUISITION.read_text(encoding="utf-8"))
    mod10cm = json.loads(MOD10CM.read_text(encoding="utf-8"))
    cross = json.loads(CROSS.read_text(encoding="utf-8"))
    mod10a1 = json.loads(MOD10A1.read_text(encoding="utf-8"))
    codes = json.loads(CODES.read_text(encoding="utf-8"))
    with MONTHS.open(encoding="utf-8-sig", newline="") as stream:
        month_rows = list(csv.DictReader(stream))

    peak = max(
        month_rows,
        key=lambda row: float(row["area_weighted_mean_snow_cover_pct_qa0"]),
    )
    daily_footprint = sum(item["footprint_pixels"] for item in codes["tiles"])
    daily_cloud = sum(item["cloud_code_250"] for item in codes["tiles"])
    daily_valid = mod10a1["syria_valid_ndsi_records"]

    status.setdefault("validation", {})
    status["validation"]["mod10cm_snow_monthly_series"] = {
        "product": mod10cm["product"],
        "dataset_doi": mod10cm["dataset_doi"],
        "period": [mod10cm["month_start"], mod10cm["month_end"]],
        "expected_month_count": mod10cm["expected_month_count"],
        "processed_month_count": mod10cm["processed_month_count"],
        "missing_months": mod10cm["missing_months"],
        "governorates": mod10cm["governorates"],
        "governorate_month_rows": mod10cm["governorate_month_rows"],
        "syria_footprint_cells": mod10cm["syria_footprint_cells"],
        "science_quality_flags": mod10cm["science_quality_flags"],
        "automatic_quality_flags": mod10cm["automatic_quality_flags"],
        "series_downloaded_new_count": acquisition["downloaded_new_count"],
        "series_reused_pilot_count": acquisition["reused_pilot_count"],
        "series_total_bytes": acquisition["total_bytes"],
        "peak_month_by_area_weighted_mean_snow_cover": {
            "month": peak["month"],
            "mean_snow_cover_pct": float(peak["area_weighted_mean_snow_cover_pct_qa0"]),
            "snow_cell_share_pct": float(peak["snow_cell_share_qa0_pct"]),
        },
        "status": "29_MONTHS_ACQUIRED_AND_AGGREGATED; CROSS_PRODUCT_SCREEN_ONLY",
        "evidence": mod10cm["outputs"]
        + [
            "data/readiness/project_closure_2026_11/mod10cm_monthly_series_acquisition.json",
            "data/raw/snow/mod10cm_monthly_2023_2025/series_manifest.json",
        ],
        "raw_vnp46a3_modified": False,
        "production_outputs_modified": False,
    }

    status["validation"]["mod10cm_vnp46a3_snow_crossproduct"] = {
        "joined_rows": cross["joined_rows"],
        "months": cross["months"],
        "governorates": cross["governorates"],
        "pooled_spearman_rho_snow_mean_vs_vnp_snow_covered_qa0": cross["primary_pair"][
            "pooled_spearman"
        ]["spearman_rho"],
        "within_governorate_median_spearman_rho": cross[
            "within_governorate_median_rho"
        ],
        "within_governorate_positive_count": cross["within_governorate_positive_count"],
        "within_governorate_negative_count": cross["within_governorate_negative_count"],
        "within_month_median_spearman_rho": cross["within_month_median_rho"],
        "snow_free_control_spearman_rho": cross["secondary_checks"][
            "mod10cm_snow_mean_vs_vnp_snow_free_qa0_control"
        ]["spearman_rho"],
        "gapfilled_qa2_spearman_rho": cross["secondary_checks"][
            "mod10cm_snow_mean_vs_vnp_snow_covered_qa2_gapfilled"
        ]["spearman_rho"],
        "status": "MIXED_CROSS_PRODUCT_CONSISTENCY; NOT_VALIDATED_SNOW_MASK",
        "evidence": cross["outputs"],
    }

    status["validation"]["mod10a1_daily_snow_pilot"] = {
        "date": mod10a1["date"],
        "product": mod10a1["product"],
        "tiles": mod10a1["tiles"],
        "syria_footprint_pixels": daily_footprint,
        "syria_valid_ndsi_records": daily_valid,
        "syria_valid_ndsi_coverage_pct": 100 * daily_valid / daily_footprint
        if daily_footprint
        else None,
        "syria_cloud_code_250": daily_cloud,
        "syria_cloud_code_250_pct": 100 * daily_cloud / daily_footprint
        if daily_footprint
        else None,
        "syria_snow_pixels_qa01": mod10a1["syria_snow_pixels_qa01"],
        "syria_strict_snow_pixels_qa01": mod10a1["syria_strict_snow_pixels_qa01"],
        "status": "DAILY_PILOT_CLOUD_LIMITED; NOT_USED_AS_PRIMARY_SNOW_SOURCE",
        "evidence": [
            "data/readiness/project_closure_2026_11/mod10a1_snow_pilot_2024_02_13_syria_summary.json",
            "data/readiness/project_closure_2026_11/mod10a1_snow_pilot_2024_02_13_code_histogram.json",
        ],
    }

    limitations = [
        "MOD10CM Collection 6.1 provides a 29-month independent-from-VIIRS snow cross-product screen at 0.05 degrees (~5 km), not ground truth. It is derived from MODIS/Terra daily MOD10C1 observations and small governorates have very few CMG cells.",
        "All 29 MOD10CM granules report ScienceQualityFlag=Not Investigated while AutomaticQualityFlag=Passed. Preserve both flags; automatic QA passing is not a science-quality validation.",
        "MOD10CM/VNP46A3 snow cross-product agreement is mixed: pooled Spearman rho 0.278, median within-governorate rho 0.472, but median within-month cross-governorate rho -0.051. This does not support a validated pixel-level snow mask or a production correction.",
        "The 2024-02-13 MOD10A1 daily snow pilot is cloud-limited: approximately 96% of Syria footprint pixels carry the cloud code and only about 3.9% have valid NDSI values. Do not use this single-day result as a national snow estimate.",
    ]
    for item in limitations:
        if item not in status["remaining_limitations"]:
            status["remaining_limitations"].append(item)

    manifest_path = BASE / "closure_artifacts_manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        bad_hashes = []
        for item in manifest["files"]:
            artifact = ROOT / item["path"]
            if not artifact.is_file():
                bad_hashes.append(item["path"] + ":missing")
                continue
            if hashlib.sha256(artifact.read_bytes()).hexdigest() != item["sha256"]:
                bad_hashes.append(item["path"] + ":hash_mismatch")
        if bad_hashes:
            raise SystemExit(
                "Manifest hash validation failed: " + ", ".join(bad_hashes[:10])
            )
        status["validation"]["closure_artifact_manifest"] = {
            "entries": manifest["file_count"],
            "sha256_valid": True,
            "bad_hashes": 0,
            "scope": "closure artifacts, changed code/docs, audit outputs and backups; not a full-project data manifest",
        }

    backup_path = STATUS.with_name(
        STATUS.name + ".update_closure_status_snow_validation.pre_update.bak"
    )
    write_json_with_exclusive_backup(STATUS, status, backup_path)
    print(
        json.dumps(
            {
                "release_status": status["release_status"],
                "mod10cm_months": mod10cm["processed_month_count"],
                "crossproduct_pooled_rho": cross["primary_pair"]["pooled_spearman"][
                    "spearman_rho"
                ],
                "crossproduct_within_month_median_rho": cross[
                    "within_month_median_rho"
                ],
                "mod10a1_daily_cloud_pct": 100 * daily_cloud / daily_footprint,
                "remaining_limitations": len(status["remaining_limitations"]),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
