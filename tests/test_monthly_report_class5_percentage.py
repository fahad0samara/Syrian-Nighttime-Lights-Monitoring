import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
V5 = (
    CLOSURE
    / "phase4do_downstream_consumer_inventory_2026_12_03"
    / "monthly_validation_report_current_copies_v5"
)
V6 = (
    CLOSURE
    / "phase4do_downstream_consumer_inventory_2026_12_03"
    / "monthly_validation_report_current_copies_v6"
)


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tokens(text):
    return re.findall(r"\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?", text)


def _manifest():
    return json.loads((V6 / "manifest.json").read_text(encoding="utf-8-sig"))


def test_june_2023_class5_percentage_matches_csv_denominator():
    report = next(V6.glob("2023_06_*_CURRENT.md"))
    content = report.read_text(encoding="utf-8-sig")
    csv_path = (
        ROOT / "data/processed/spatial_pilot/2023_06/governorate_land_water_2023_06.csv"
    )
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    count = sum(int(row["class_5_coastal_count"]) for row in rows)
    denominator = sum(int(row["total_pixels"]) for row in rows)
    assert count == 8817
    assert denominator == 1_070_304
    assert f"{count:,} cells** (0.82% nationwide)" in content
    assert f"{count:,} cells** (0.84% nationwide)" not in content
    assert round(count / denominator * 100, 2) == 0.82


def test_only_one_approved_numeric_token_correction_from_v5_to_v6():
    manifest = _manifest()
    assert manifest["summary"]["source_reports"] == 29
    assert manifest["summary"]["numeric_token_corrections"] == 1
    assert manifest["summary"]["national_percentage_statements_checked"] == 14
    assert (
        manifest["summary"]["national_percentage_statements_matching_after_correction"]
        == 14
    )
    for row in manifest["reports"]:
        old = ROOT / row["v5_copy"]
        new = ROOT / row["copy"]
        assert _sha(old) == row["v5_copy_sha256"]
        assert _sha(new) == row["copy_sha256"]
        old_tokens = _tokens(old.read_text(encoding="utf-8-sig"))
        new_tokens = _tokens(new.read_text(encoding="utf-8-sig"))
        changes = [(a, b) for a, b in zip(old_tokens, new_tokens) if a != b]
        if row["approved_numeric_correction"]:
            assert row["copy"].endswith("2023_06_phase_4g_validation_report_CURRENT.md")
            assert changes == [("0.84", "0.82")]
        else:
            assert old_tokens == new_tokens


def test_national_and_governorate_percentage_reconciliation_addendum():
    data = json.loads(
        (
            CLOSURE
            / "monthly_validation_class5_percentage_reconciliation_2026_12_04.json"
        ).read_text(encoding="utf-8-sig")
    )
    assert data["national_percentage_statements_checked"] == 14
    assert data["national_percentage_statements_matching_after_correction"] == 14
    assert len(data["national_percentage_corrections"]) == 1
    assert data["governorate_percentage_rows_checked"] == 33
    assert data["governorate_percentage_mismatches"] == 0
    assert data["v5_copies_modified"] is False
    assert data["source_reports_modified"] is False
