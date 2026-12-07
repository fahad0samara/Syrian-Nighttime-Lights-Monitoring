import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "data/readiness/project_closure_2026_11"


def test_monthly_mask_and_rounding_audit_passes():
    summary = json.loads(
        (AUDIT / "mask_rounding_semantics_audit.json").read_text(encoding="utf-8")
    )
    assert summary["month_count"] == 29
    assert summary["governorate_months"] == 406
    assert summary["checks_total"] == 4858
    assert summary["status_counts"] == {"PASS": 4858}
    with (AUDIT / "mask_rounding_semantics_audit.csv").open(
        encoding="utf-8-sig", newline=""
    ) as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == summary["checks_total"]
    assert all(row["status"] == "PASS" for row in rows)


def test_raw_granule_mask_integrity_audit_passes():
    summary = json.loads(
        (AUDIT / "raw_granule_mask_integrity_audit.json").read_text(encoding="utf-8")
    )
    assert summary["granules_checked"] == 58
    assert summary["checks_total"] == 348
    assert summary["status_counts"] == {"PASS": 348}
    assert summary["raw_hdf5_modified"] is False
