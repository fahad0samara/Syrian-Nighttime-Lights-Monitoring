import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
V4 = (
    CLOSURE
    / "phase4do_downstream_consumer_inventory_2026_12_03"
    / "monthly_validation_report_current_copies_v4"
)
V5 = (
    CLOSURE
    / "phase4do_downstream_consumer_inventory_2026_12_03"
    / "monthly_validation_report_current_copies_v5"
)


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _numeric_tokens(text):
    return re.findall(r"\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?", text)


def _text(path):
    return path.read_text(encoding="utf-8-sig")


def _manifest():
    return json.loads((V5 / "manifest.json").read_text(encoding="utf-8-sig"))


def test_v5_report_copy_set_preserves_all_29_source_and_v4_files():
    manifest = _manifest()
    assert manifest["summary"]["source_reports"] == 29
    assert manifest["summary"]["copies"] == 29
    assert manifest["summary"]["source_reports_modified"] is False
    assert manifest["summary"]["v4_copies_modified"] is False
    for row in manifest["reports"]:
        source = ROOT / row["source"]
        previous = ROOT / row["previous_copy"]
        current = ROOT / row["copy"]
        assert _sha(source) == row["source_sha256"]
        assert _sha(previous) == row["previous_copy_sha256"]
        assert _sha(current) == row["copy_sha256"]
        assert _numeric_tokens(_text(previous)) == _numeric_tokens(_text(current))


def test_all_class5_reports_carry_the_caveat_and_no_confirmed_coastal_claim():
    manifest = _manifest()
    class5_rows = [
        x for x in manifest["reports"] if x["class5_interpretation_note_added"]
    ]
    assert len(class5_rows) == 19
    for row in class5_rows:
        content = _text(ROOT / row["copy"])
        assert "Class Five interpretation note" in content
        assert "Class Five in this project remains under review" in content
        assert "confirmed Coastal label" not in content


def test_all_22_overconfident_label_occurrences_were_corrected():
    manifest = _manifest()
    assert (
        manifest["summary"]["reports_with_confirmed_coastal_assertion_corrected"] == 14
    )
    assert manifest["summary"]["confirmed_coastal_assertion_occurrences_replaced"] == 22
    for row in manifest["reports"]:
        content = _text(ROOT / row["copy"])
        assert "confirmed Coastal label" not in content
        assert row["numeric_token_sequences_identical_to_v4"] is True
