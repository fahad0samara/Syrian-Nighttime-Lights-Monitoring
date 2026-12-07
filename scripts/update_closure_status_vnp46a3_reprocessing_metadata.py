from __future__ import annotations

from closure_status_io import write_json_with_exclusive_backup

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
STATUS = CLOSURE / "closure_status.json"
EVIDENCE = CLOSURE / "vnp46a3_reprocessing_metadata_inventory_v1.json"


def main() -> None:
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    status["validation"]["vnp46a3_monthly_reprocessing_metadata"] = {
        "granules": evidence["granules"],
        "reprocessing_planned_present": sum(
            row["ReprocessingPlanned"] is not None for row in evidence["records"]
        ),
        "reprocessing_actual_present": sum(
            row["ReprocessingActual"] is not None for row in evidence["records"]
        ),
        "pge_version_distribution": evidence["distributions"]["PGEVersion"],
        "algorithm_version_distribution": evidence["distributions"]["AlgorithmVersion"],
        "science_quality_flag_present": sum(
            row["ScienceQualityFlag"] is not None for row in evidence["records"]
        ),
        "status": "NO_REPROCESSING_OR_SCIENCE_QUALITY_LINEAGE_FIELDS_IN_LOCAL_MONTHLY_METADATA",
        "interpretation": (
            "All 58 monthly granules lack ReprocessingPlanned, ReprocessingActual, "
            "and ScienceQualityFlag attributes. All report PGEVersion 2.0.5 and "
            "AlgorithmVersion NPP_PR46A3 2.0.0. These fields do not identify the LUT "
            "used by daily inputs; corrected calibration lineage remains unconfirmed."
        ),
        "script": "scripts/inspect_vnp46a3_reprocessing_metadata.py",
        "evidence": "data/readiness/project_closure_2026_11/vnp46a3_reprocessing_metadata_inventory_v1.json",
    }
    backup_path = STATUS.with_name(
        "closure_status.json.vnp46a3_reprocessing_metadata.pre_update.bak"
    )
    if backup_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite closure-status backup: {backup_path}"
        )
    write_json_with_exclusive_backup(STATUS, status, backup_path)
    print(
        "Updated closure status with monthly VNP46A3 reprocessing metadata inventory."
    )


if __name__ == "__main__":
    main()
