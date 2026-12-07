import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "data/readiness/project_closure_2026_11"


def test_national_governorate_reconciliation_evidence_passes():
    summary = json.loads(
        (AUDIT / "national_governorate_reconciliation_audit.json").read_text(
            encoding="utf-8"
        )
    )
    assert summary["checks_total"] == 522
    assert summary["status_counts"] == {"PASS": 522}
    assert len(summary["months_checked"]) == 17
    assert summary["table_month_pairs"] == 41
    with (AUDIT / "national_governorate_reconciliation_audit.csv").open(
        encoding="utf-8-sig", newline=""
    ) as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == summary["checks_total"]
    assert all(row["status"] == "PASS" for row in rows)


def test_national_governorate_reconciliation_writer_publishes_pair(tmp_path):
    from scripts.audit_national_governorate_reconciliation import write_outputs

    checks = [
        {
            "month": "2024_01",
            "table": "metrics",
            "metric": "valid_pixels",
            "difference": 0.0,
            "tolerance": 0.01,
            "status": "PASS",
        }
    ]
    summary = {"checks_total": 1, "status_counts": {"PASS": 1}}
    assert write_outputs(checks, summary, tmp_path) == "PUBLISHED"
    assert (tmp_path / "national_governorate_reconciliation_audit.csv").is_file()
    assert (tmp_path / "national_governorate_reconciliation_audit.json").is_file()


def test_national_governorate_reconciliation_writer_rolls_back_on_json_failure(
    tmp_path, monkeypatch
):
    import pytest
    from scripts.audit_national_governorate_reconciliation import write_outputs

    checks = [
        {
            "month": "2024_01",
            "table": "metrics",
            "metric": "valid_pixels",
            "difference": 0.0,
            "tolerance": 0.01,
            "status": "PASS",
        }
    ]
    summary = {"checks_total": 1, "status_counts": {"PASS": 1}}
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if (
            path.name == "national_governorate_reconciliation_audit.json"
            and path.parent.name.endswith(".building")
        ):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        write_outputs(checks, summary, tmp_path)
    assert not list(tmp_path.glob("national_governorate_reconciliation_audit.*"))
