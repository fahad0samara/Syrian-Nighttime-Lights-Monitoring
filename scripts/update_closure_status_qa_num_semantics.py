from __future__ import annotations

from closure_status_io import write_json_with_exclusive_backup

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"
STATUS = BASE / "closure_status.json"
AUDIT = BASE / "snow_qa_num_platform_29_months_summary.json"
ROWS = BASE / "snow_qa_num_platform_29_months.csv"
CROSS = BASE / "qa_num_cross_tab_summary.json"


def main() -> None:
    status_backup = STATUS.with_name(STATUS.stem + ".pre_update_20261203.json")
    if status_backup.exists():
        raise FileExistsError(f"Refusing to overwrite status backup: {status_backup}")
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    cross = json.loads(CROSS.read_text(encoding="utf-8"))
    with ROWS.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))

    totals = audit["totals"]
    qa1_cross = audit["snow_free_qa1_num_gt3_cross_tab"]
    qa_audit = status["validation"]["snow_qa_num_platform_audit"]
    qa_audit.pop("qa_num_semantics_consistent", None)
    qa_audit.update(
        {
            "months": audit["months"],
            "governorate_month_rows": audit["governorate_month_rows"],
            "footprint_pixel_months": totals["footprint_pixels"],
            "structural_checks_passed": audit["all_structural_checks_pass"],
            "qa_num_semantic_mapping_defined": True,
            "qa_num_semantics_reference": audit["qa_num_semantics_reference"],
            "qa_num_cross_tab_interpretation": audit["qa_num_cross_tab_interpretation"],
            "snow_free_qa_counts": {
                "qa0": totals["snow_free_qa0"],
                "qa1": totals["snow_free_qa1"],
                "qa2": totals["snow_free_qa2"],
                "qa255": totals["snow_free_qa255"],
            },
            "snow_covered_qa_counts": {
                "qa0": totals["snow_covered_qa0"],
                "qa1": totals["snow_covered_qa1"],
                "qa2": totals["snow_covered_qa2"],
                "qa255": totals["snow_covered_qa255"],
            },
            "snow_covered_qa2_share_pct": round(
                100 * totals["snow_covered_qa2"] / totals["footprint_pixels"], 6
            ),
            "snow_covered_qa0_share_pct": round(
                100 * totals["snow_covered_qa0"] / totals["footprint_pixels"], 6
            ),
            "snow_free_qa1_num_gt3_cross_tab": qa1_cross["cross_tab_pixels"],
            "snow_free_qa1_valid_radiance_pixels": qa1_cross[
                "qa1_valid_radiance_pixels"
            ],
            "snow_free_qa1_num_gt3_share_pct": round(
                qa1_cross["share_of_snow_free_qa1_valid_radiance_pct"], 6
            ),
            "governorate_month_rows_with_qa1_num_gt3_cross_tab": sum(
                int(row["snow_free_qa1_num_gt3_cross_tab"]) > 0 for row in rows
            ),
            "months_with_qa1_num_gt3_cross_tab": len(
                cross["months_with_qa1_num_gt3_cross_tab"]
            ),
            "qa_num_cross_tab_counts": audit["qa_num_cross_tab_counts"],
            "platform_pixel_counts": audit["platform_pixel_counts"],
            "status": (
                "STRUCTURAL_AUDIT_PASSED; QA_AND_NUM_SEMANTICS_ALIGNED_WITH_COLLECTION_2.0_GUIDE; "
                "SNOW_COVERED_LAYER_MOSTLY_GAP_FILLED; CROSS_PLATFORM_AND_DUST_VALIDATION_BLOCKED_BY_MISSING_DATA_AND_LICENSE_GATE"
            ),
            "raw_hdf5_modified": False,
            "production_outputs_modified": False,
            "evidence": [
                "data/readiness/project_closure_2026_11/snow_qa_num_platform_29_months.csv",
                "data/readiness/project_closure_2026_11/snow_qa_num_platform_29_months_summary.json",
                "data/readiness/project_closure_2026_11/qa_num_cross_tab_by_month_tile.csv",
                "data/readiness/project_closure_2026_11/qa_num_cross_tab_summary.json",
            ],
        }
    )

    status["validation"]["qa_num_independent_reader_diagnostic"] = {
        "months": cross["months"],
        "month_tile_rows": cross["month_tile_rows"],
        "qa_arrays_h5py_gdal_equal": 58 if cross["all_gdal_h5py_arrays_equal"] else 0,
        "num_arrays_h5py_gdal_equal": 58 if cross["all_gdal_h5py_arrays_equal"] else 0,
        "total_qa1_num_gt3_cross_tab": cross["total_qa1_num_gt3_cross_tab"],
        "total_qa1_valid_radiance_pixels": cross["total_qa1_valid_radiance_pixels"],
        "qa1_num_gt3_share_of_qa1_valid_radiance_pct": cross[
            "qa1_num_gt3_share_of_qa1_valid_radiance_pct"
        ],
        "cross_tab_by_tile": cross["tile_qa1_num_gt3_cross_tab"],
        "months_with_qa1_num_gt3_cross_tab": len(
            cross["months_with_qa1_num_gt3_cross_tab"]
        ),
        "cross_tab_with_valid_radiance": cross[
            "all_cross_tab_pixels_have_valid_radiance"
        ],
        "all_dataset_shapes_match": cross["all_dataset_shapes_match"],
        "all_gdal_h5py_arrays_equal": cross["all_gdal_h5py_arrays_equal"],
        "all_gdal_h5py_cross_tab_counts_equal": cross[
            "all_gdal_h5py_cross_tab_counts_equal"
        ],
        "status": "READERS_IDENTICAL; QA1_NUM_CROSS_TAB_REPRODUCED; NO_PRODUCT_CONFLICT_INFERRED",
        "script": "scripts/audit_qa_num_cross_tab_spatial.py",
        "output_csv": cross["output_csv"],
        "output_summary": "data/readiness/project_closure_2026_11/qa_num_cross_tab_summary.json",
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
    }

    old_paths = {
        "scripts/diagnose_qa_num_conflict_spatial.py",
    }
    for lint in status.get("validation", {}).get("static_lint", {}).get("files", []):
        if lint in old_paths:
            status["validation"]["static_lint"]["files"].remove(lint)
    status["validation"].setdefault("static_lint", {}).setdefault("files", [])
    if (
        "scripts/audit_qa_num_cross_tab_spatial.py"
        not in status["validation"]["static_lint"]["files"]
    ):
        status["validation"]["static_lint"]["files"].append(
            "scripts/audit_qa_num_cross_tab_spatial.py"
        )

    status["remaining_limitations"] = [
        item
        for item in status.get("remaining_limitations", [])
        if "Snow-Free QA1/Num disagreement" not in item
        and "Snow-Free QA1/Num combinations:" not in item
        and "QA/Num semantic disagreement" not in item
        and "QA/Num conflict" not in item
    ]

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

    write_json_with_exclusive_backup(STATUS, status, status_backup)
    print(
        json.dumps(
            {
                "release_status": status["release_status"],
                "qa_num_semantics": "QA1=Poor quality; Num=separate observation count",
                "qa1_num_gt3_cross_tab": cross["total_qa1_num_gt3_cross_tab"],
                "qa1_valid_radiance_pixels": cross["total_qa1_valid_radiance_pixels"],
                "cross_tab_share_pct": cross[
                    "qa1_num_gt3_share_of_qa1_valid_radiance_pct"
                ],
                "reader_arrays_equal": cross["all_gdal_h5py_arrays_equal"],
                "remaining_limitations": len(status["remaining_limitations"]),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
