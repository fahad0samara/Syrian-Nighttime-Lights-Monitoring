from __future__ import annotations

from closure_status_io import write_json_with_exclusive_backup

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
STATUS = CLOSURE / "closure_status.json"
EVIDENCE = CLOSURE / "vnp46a3_event_input_production_lineage_v2.json"


def main() -> None:
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    lineage = status["validation"]["vnp46a3_inputpointer_event_lineage"]
    lineage.update(
        {
            "calendar_day_full_coverage_is_validated_requirement": False,
            "numberofinputgranules_matches_vnp46a2_pointer_count_all_24": evidence[
                "all_numberofinputgranules_match_vnp46a2_input_counts"
            ],
            "all_inputpointer_counts_match_daily_csv": evidence[
                "all_inputpointer_counts_match_daily_csv"
            ],
            "calibration_window_vnp46a1_references": 92,
            "calibration_window_vnp46a2_references": 104,
            "calibration_window_vnp46a1_production_dates": [
                "2024-12-03",
                "2025-01-14",
                "2025-01-15",
            ],
            "calibration_window_vnp46a2_production_dates": [
                "2025-02-10",
                "2025-02-11",
                "2025-02-12",
            ],
            "corrected_lut_lineage_confirmed": False,
            "interpretation_correction": (
                "The former 1,460 full-calendar reference count is a theoretical comparator, "
                "not a validated completeness requirement. All 1,368 listed pointers parse; "
                "in all 24 monthly granules NumberofInputGranules equals the VNP46A2 pointer "
                "count, while InputPointer contains both A1 and A2. Daily inputs within the "
                "Aug-Oct 2024 calibration windows were produced after the Oct 10, 2024 NASA "
                "issue notice, but timestamps do not prove corrected LUT lineage."
            ),
            "followup_script": "scripts/diagnose_vnp46a3_event_input_production_lineage.py",
            "followup_evidence": "data/readiness/project_closure_2026_11/vnp46a3_event_input_production_lineage_v2.json",
        }
    )
    status["remaining_limitations"] = [
        (
            "The 12-month VNP46A3 InputPointer audit compared 1,368 listed daily references "
            "with a theoretical 1,460 full-calendar A1/A2 reference count. Full calendar-day "
            "coverage is not established as a required completeness rule. Event-window dates "
            "not referenced in InputPointer overlap some NASA outages; cause and Syria pixel "
            "impact are not proven. Aug-Oct 2024 daily input production timestamps post-date "
            "NASA's Oct 10 notice, but corrected calibration LUT lineage remains unconfirmed."
            if "VNP46A3 InputPointer audit for 12 NASA event months parsed 1,368"
            in item
            else item
        )
        for item in status["remaining_limitations"]
    ]
    backup_path = STATUS.with_name(
        "closure_status.json.vnp46a3_input_lineage.pre_update.bak"
    )
    if backup_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite closure-status backup: {backup_path}"
        )
    write_json_with_exclusive_backup(STATUS, status, backup_path)
    print(
        "Updated closure status with corrected InputPointer completeness interpretation and daily-input production lineage."
    )


if __name__ == "__main__":
    main()
