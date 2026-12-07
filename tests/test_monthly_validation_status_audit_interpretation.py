import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPATIAL = ROOT / "data" / "processed" / "spatial_pilot"


def _read_json(month, relative):
    return json.loads((SPATIAL / month / relative).read_text(encoding="utf-8-sig"))


def test_june_2023_two_warnings_are_separate_from_not_available_checks():
    summary = _read_json("2023_06", "readiness_audit/phase_4f_summary.json")
    log = (SPATIAL / "2023_06/readiness_audit/validation_log.txt").read_text(
        encoding="utf-8-sig"
    )
    assert summary["check_counts"]["warning_checks"] == 2
    assert summary["check_counts"]["not_available_checks"] == 4
    assert len(summary["warnings_detail"]) == 3
    assert len(re.findall(r"Check\s+\d+.*?:\s*WARNING\b", log, re.I)) == 2
    assert len(re.findall(r"Check\s+\d+.*?:\s*NOT_AVAILABLE\b", log, re.I)) == 4
    assert any("daily" in item.lower() for item in summary["warnings_detail"])


def test_september_2023_seven_warning_checks_match_log_and_check_array():
    summary = _read_json("2023_09", "readiness_audit/phase_4l_readiness_summary.json")
    log = (SPATIAL / "2023_09/readiness_audit/readiness_execution_log.txt").read_text(
        encoding="utf-8-sig"
    )
    assert summary["audit_metadata"]["warning_checks"] == 7
    assert sum(x.get("compliance") == "WARNING" for x in summary["checks"]) == 7
    assert len(re.findall(r"\[WARNING\]", log)) == 7
    assert (
        len(summary["operational_warnings"]) == 3
    )  # category summaries, not check rows


def test_october_2023_five_warning_rows_are_summarized_as_two_categories():
    summary = _read_json("2023_10", "readiness_audit/phase_4n_readiness_summary.json")
    csv_path = SPATIAL / "2023_10/readiness_audit/dependency_and_methodology_check.csv"
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert summary["preflight_metadata"]["warn_checks"] == 5
    assert len(summary["warnings"]) == 2
    assert sum(x["status"] == "WARN" for x in rows) == 5


def test_audit_script_does_not_misclassify_june_not_available_note_as_warning_mismatch():
    source = (ROOT / "scripts/audit_monthly_validation_statuses_20261203.py").read_text(
        encoding="utf-8"
    )
    assert "not as a third warning" in source
    assert "NOT_AVAILABLE` checks" in source
    assert "warning-count inconsistency needs explicit reconciliation" not in source
