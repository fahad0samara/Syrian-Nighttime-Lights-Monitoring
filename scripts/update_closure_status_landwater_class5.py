from __future__ import annotations

from closure_status_io import write_json_with_exclusive_backup

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"
STATUS = BASE / "closure_status.json"
VALIDATION = BASE / "landwater_class5_semantics_validation.json"


def main() -> None:
    status_backup = STATUS.with_name(STATUS.stem + ".pre_update_20261203.json")
    if status_backup.exists():
        raise FileExistsError(f"Refusing to overwrite status backup: {status_backup}")
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    validation = json.loads(VALIDATION.read_text(encoding="utf-8"))
    if not validation["passed"] or validation["error_count"] != 0:
        raise SystemExit("Land_Water_Mask class-5 validation did not pass.")

    status.setdefault("validation", {})
    qa_lwm = status["validation"].setdefault("qa_landwater_population_audit", {})
    qa_lwm["status"] = (
        "POPULATION_EFFECTS_QUANTIFIED; CLASS_5_COASTAL_SEMANTICS_CONFIRMED; "
        "SEPARATE_DENOMINATOR_RETAINED"
    )
    status["validation"]["landwater_class5_semantics"] = {
        "official_class_5_meaning": validation["official_class_5_meaning"],
        "months": validation["months"],
        "governorates": validation["governorates"],
        "governorate_month_rows": validation["governorate_month_rows"],
        "class5_coastal_pixel_months": validation["class5_coastal_pixel_months"],
        "class5_share_of_footprint_pct": validation["class5_share_of_footprint_pct"],
        "partition_errors": validation["partition_checks"][
            "governorate_month_surface_partition_errors"
        ],
        "qa0_partition_errors": validation["partition_checks"][
            "governorate_month_qa0_partition_errors"
        ],
        "national_reconciliation_errors": validation["partition_checks"][
            "national_month_reconciliation_errors"
        ],
        "pipeline_treatment": validation["class5_treatment"],
        "status": "SEMANTICS_CONFIRMED; EXISTING_SEPARATE_TREATMENT_VALIDATED",
        "evidence": [
            "data/readiness/project_closure_2026_11/landwater_class5_semantics_validation.json",
            "data/readiness/project_closure_2026_11/landwater_class5_by_governorate_29_months.csv",
            "data/processed/release_candidate_2026_11/national_raw_summary_29_months_metadata.json",
            "docs/release_candidate_2026_11/DATA_QUALITY.md",
            "docs/release_candidate_2026_11/METHODOLOGY.md",
        ],
        "raw_vnp46a3_modified": False,
        "production_outputs_modified": False,
    }

    old_limitation = "Land_Water_Mask Class 5 interpretation remains PENDING_REVIEW."
    new_limitation = (
        "Land_Water_Mask class 5 is officially Coastal and reconciled across 29 months; "
        "the product guide does not prescribe assigning it to land-only or water-only denominators, "
        "so the project retains it as a separate known surface class."
    )
    status["remaining_limitations"] = [
        item
        for item in status.get("remaining_limitations", [])
        if item != old_limitation
    ]
    if new_limitation not in status["remaining_limitations"]:
        status["remaining_limitations"].append(new_limitation)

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
                "class5_semantics": validation["official_class_5_meaning"],
                "class5_pixel_months": validation["class5_coastal_pixel_months"],
                "class5_share_pct": validation["class5_share_of_footprint_pct"],
                "partition_errors": validation["error_count"],
                "qa_lwm_status": qa_lwm["status"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
