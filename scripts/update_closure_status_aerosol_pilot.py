from __future__ import annotations

from closure_status_io import write_json_with_exclusive_backup

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"
STATUS = BASE / "closure_status.json"
MAIAC = BASE / "mcd19a2_pilot_2024_08_13_syria_summary_v3.json"
ROLLUP = BASE / "mcd19a2_pilot_2024_08_13_syria_rollup_validation.json"
MERRA2 = BASE / "merra2_monthly_aerosol_pilot_access.json"


def main() -> None:
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    maiac = json.loads(MAIAC.read_text(encoding="utf-8"))
    rollup = json.loads(ROLLUP.read_text(encoding="utf-8"))
    merra2 = json.loads(MERRA2.read_text(encoding="utf-8"))

    status["validation"]["mcd19a2_aerosol_pilot"] = {
        "product": maiac["product"],
        "dataset_doi": maiac["dataset_doi"],
        "date": maiac["date"],
        "tiles": maiac["tiles"],
        "governorates": maiac["governorates"],
        "orbit_governorate_rows": maiac["orbit_governorate_rows"],
        "syria_footprint_pixels": maiac["syria_footprint_pixels"],
        "syria_pixel_orbit_records": maiac["syria_pixel_orbit_records"],
        "aod_qa_valid_records": maiac["syria_aod_qa_valid_records"],
        "aod_best_quality_records": maiac["syria_aod_best_quality_records"],
        "glint_flagged_best_quality_records": maiac[
            "syria_glint_flagged_best_quality_records"
        ],
        "strict_clear_land_best_records": maiac["syria_strict_clear_land_best_records"],
        "dust_model_valid_records": maiac["syria_dust_model_valid_records"],
        "dust_model_best_quality_records": maiac[
            "syria_dust_model_best_quality_records"
        ],
        "dust_model_strict_records": maiac["syria_dust_model_best_records"],
        "smoke_model_valid_records": maiac["syria_smoke_model_valid_records"],
        "background_model_valid_records": maiac["syria_background_model_valid_records"],
        "strict_range_policy_difference_records": maiac[
            "syria_strict_range_policy_difference_records"
        ],
        "granule_science_quality_flags": sorted(
            {g["science_quality_flag"] for g in maiac["granules"]}
        ),
        "granule_qa_percent_out_of_bounds": sorted(
            {g["qa_percent_out_of_bounds_data"] for g in maiac["granules"]}
        ),
        "granule_vs_user_guide_valid_range_disagreement": any(
            g["file_attribute_user_guide_range_disagreement"] for g in maiac["granules"]
        ),
        "governorate_orbit_rollup_validation_passed": rollup["passed"],
        "governorate_orbit_rollup_error_count": rollup["error_count"],
        "governorate_rows_reconciled": rollup["governorate_rows"],
        "orbit_governorate_rows_reconciled": rollup["orbit_governorate_rows"],
        "audit_version": 3,
        "status": "SINGLE_DAY_PILOT_COMPLETE; GLINT_FILTER_INCLUDED; LONG_TERM_DUST_VALIDATION_OPEN",
        "evidence": maiac["outputs"]
        + [str(ROLLUP.relative_to(ROOT))]
        + [g["file"] for g in maiac["granules"]],
        "raw_vnp46a3_modified": False,
        "production_outputs_modified": False,
        "license_or_terms_accepted_by_assistant": False,
    }

    status["validation"]["merra2_monthly_aerosol_access"] = {
        "product": merra2["product"],
        "dataset_doi": merra2["dataset_doi"],
        "period": merra2["period"],
        "catalog_http_status": merra2["cmr_catalog_http_status"],
        "download_preflight_http_status": merra2["download_preflight_http_status"],
        "download_request_http_status": merra2["download_request_http_status"],
        "error_description": merra2["error_description"],
        "status": merra2["status"],
        "download_completed": merra2["download_completed"],
        "partial_file_created": merra2["partial_file_created"],
        "resolution_link_followed": merra2["resolution_link_followed"],
        "license_or_terms_accepted_by_assistant": merra2[
            "license_or_terms_accepted_by_assistant"
        ],
        "new_account_created": merra2["new_account_created"],
        "evidence": "data/readiness/project_closure_2026_11/merra2_monthly_aerosol_pilot_access.json",
    }

    limitations = [
        "MAIAC MCD19A2 aerosol screening is a one-day (2024-08-13) pilot only. It covers two Syria-intersecting tiles and all 14 governorates, but does not validate dust/aerosol effects across the 29-month VNP46A3 series. The aerosol model is an algorithm classification, not ground truth.",
        "The MCD19A2 C6.1 granules' Optical_Depth_047/055 SDS valid_range attributes [-100, 6000] differ from the current Collection 6.1 User Guide range [-100, 8000]. The strict-quality count is unchanged for the pilot date, but the metadata discrepancy requires resolution before scaling.",
        "The two MCD19A2 pilot granules report ScienceQualityFlag=Not Investigated and 32%/45% out-of-bounds data in their global QA metadata; this must remain a caution.",
        "MERRA-2 monthly aerosol data are blocked by an explicit GES DISC EULA Acceptance Failure. No acceptance link was followed, no terms were accepted, and no data file was downloaded.",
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
        STATUS.name + ".update_closure_status_aerosol_pilot.pre_update.bak"
    )
    write_json_with_exclusive_backup(STATUS, status, backup_path)
    print(
        json.dumps(
            {
                "release_status": status["release_status"],
                "mcd19a2_strict_dust_records": maiac["syria_dust_model_best_records"],
                "merra2_status": merra2["status"],
                "remaining_limitations": len(status["remaining_limitations"]),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
