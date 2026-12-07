from __future__ import annotations

from closure_status_io import write_json_with_exclusive_backup

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"
STATUS = BASE / "closure_status.json"
SUMMARY = BASE / "vnp46a3_inputpointer_event_overlap_summary_v2.json"


def main() -> None:
    status_backup = STATUS.with_name(STATUS.stem + ".pre_update_20261203.json")
    if status_backup.exists():
        raise FileExistsError(f"Refusing to overwrite status backup: {status_backup}")
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    manifest_path = BASE / "closure_artifacts_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    bad_hashes = []
    for item in manifest["files"]:
        artifact = ROOT / item["path"]
        if not artifact.is_file():
            bad_hashes.append(item["path"] + ":missing")
            continue
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        if digest != item["sha256"]:
            bad_hashes.append(item["path"] + ":hash_mismatch")
    status["validation"]["closure_artifact_manifest"] = {
        "entries": manifest["file_count"],
        "sha256_valid": not bad_hashes,
        "bad_hashes": len(bad_hashes),
        "scope": "closure artifacts, changed code/docs, audit outputs and backups; not a full-project data manifest",
    }
    if bad_hashes:
        raise SystemExit(
            "Manifest hash validation failed: " + ", ".join(bad_hashes[:10])
        )
    events = summary["event_input_overlaps"]

    event_missing = {
        key: {
            "expected": value["expected_daily_input_records"],
            "present": value["present_daily_input_records"],
            "missing": value["missing_expected_daily_input_records"],
            "missing_dates": sorted(
                {item["input_date"] for item in value["missing_expected_inputs"]}
            ),
        }
        for key, value in events.items()
    }

    status["validation"]["vnp46a3_inputpointer_event_lineage"] = {
        "monthly_granules": summary["monthly_granules_audited"],
        "daily_input_records_parsed": summary["daily_input_records"],
        "expected_if_all_calendar_days_listed": summary[
            "expected_daily_input_records_if_all_calendar_days_listed"
        ],
        "missing_daily_input_records": summary[
            "missing_daily_input_records_vs_full_month_expectation"
        ],
        "all_monthly_granules_have_inputpointer": summary[
            "all_granules_have_inputpointer"
        ],
        "all_input_tokens_parse": summary["all_input_tokens_parse"],
        "a1_a2_date_sets_equal": summary["a1_a2_daily_date_sets_equal"],
        "all_full_calendar_coverage": summary[
            "all_daily_inputs_cover_full_calendar_month"
        ],
        "event_missing_input_records": event_missing,
        "calibration_lut_lineage_confirmed": False,
        "syria_spatial_event_impact_confirmed": False,
        "status": "INPUTPOINTERS_PARSED; EVENT_DATE_GAPS_IDENTIFIED; CAUSALITY_AND_CORRECTED_LUT_UNVERIFIED",
        "script": "scripts/audit_vnp46a3_inputpointer_event_overlap.py",
        "evidence": [
            "data/readiness/project_closure_2026_11/vnp46a3_inputpointer_event_overlap_monthly_v2.csv",
            "data/readiness/project_closure_2026_11/vnp46a3_inputpointer_daily_inputs_v2.csv",
            "data/readiness/project_closure_2026_11/vnp46a3_inputpointer_event_overlap_summary_v2.json",
        ],
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
    }

    for key in ("known_calibration_event_2024", "snpp_event_window_audit"):
        audit = status["validation"].get(key)
        if audit is not None:
            audit["inputpointer_daily_inputs_parsed"] = True
            audit["inputpointer_daily_input_records"] = summary["daily_input_records"]
            audit["inputpointer_missing_vs_full_calendar_expectation"] = summary[
                "missing_daily_input_records_vs_full_month_expectation"
            ]
            audit["monthly_input_reprocessing_lineage_confirmed"] = False
            audit["spatial_event_impact_confirmed"] = False
            audit["status"] = (
                "EVENT_WINDOWS_AND_INPUTPOINTERS_SCREENED; CAUSALITY, CORRECTED_LUT_AND_SYRIA_SPATIAL_IMPACTS_UNVERIFIED"
            )

    limitation = (
        "VNP46A3 InputPointer audit for 12 NASA event months parsed 1,368 of 1,460 "
        "expected VNP46A1/A2 daily input references; 92 expected entries are absent. "
        "Several missing-date patterns overlap documented SNPP outages, but causality, "
        "corrected calibration LUT lineage and Syria spatial impact remain unconfirmed."
    )
    if limitation not in status["remaining_limitations"]:
        status["remaining_limitations"].append(limitation)

    write_json_with_exclusive_backup(STATUS, status, status_backup)
    print(
        json.dumps(
            {
                "status": status["release_status"],
                "inputpointer_daily_records": summary["daily_input_records"],
                "missing": summary[
                    "missing_daily_input_records_vs_full_month_expectation"
                ],
                "validation_key_added": "vnp46a3_inputpointer_event_lineage"
                in status["validation"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
