import hashlib
import json
from pathlib import Path

from scripts.audit_monthly_validation_statuses_20261203 import (
    numeric_tokens_match_approved_correction,
    prioritize_evidence_paths,
)

ROOT = Path(__file__).resolve().parents[1]
APRIL = ROOT / "data" / "readiness" / "2025_04"


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_recheck_evidence_is_prioritized_over_earlier_attempts():
    paths = [
        Path("phase_4do_4/phase_4do_4_summary.json"),
        Path("phase_4do_3_final/phase_4do_3_summary.json"),
        Path("phase_4do_4_recheck/phase_4do_4_summary.json"),
    ]
    ordered = prioritize_evidence_paths(paths)
    assert ordered[0].as_posix().startswith("phase_4do_4_recheck/")
    assert ordered[1].as_posix().startswith("phase_4do_3_final/")
    assert ordered[2].as_posix().startswith("phase_4do_4/")


def test_v6_numeric_tokens_allow_only_the_documented_june_percentage_change():
    v6 = (
        ROOT
        / "data/readiness/project_closure_2026_11/phase4do_downstream_consumer_inventory_2026_12_03/monthly_validation_report_current_copies_v6"
    )
    manifest = json.loads((v6 / "manifest.json").read_text(encoding="utf-8-sig"))
    for row in manifest["reports"]:
        source = (ROOT / row["source"]).read_text(encoding="utf-8-sig")
        copy = (ROOT / row["copy"]).read_text(encoding="utf-8-sig")
        assert numeric_tokens_match_approved_correction(
            source, copy, row.get("approved_numeric_correction")
        )


def test_april_recheck_supersedes_two_old_tracking_failures():
    old = json.loads(
        (APRIL / "phase_4do_4/phase_4do_4_summary.json").read_text(encoding="utf-8-sig")
    )
    folder = APRIL / "phase_4do_4_recheck"
    current = json.loads(
        (folder / "phase_4do_4_summary.json").read_text(encoding="utf-8-sig")
    )
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8-sig"))
    assert old["tracking_failures"] == 2
    assert current["tracking_failures"] == 0
    assert current["national_radiance_failures"] == 0
    assert current["governorate_radiance_rows"] == 238
    assert current["governorate_radiance_failures"] == 0
    assert current["qa_num_failures"] == 0
    assert len(current["tracking"]) == 3
    assert all(x["status"] == "PASS" for x in current["tracking"])
    assert current["raw_sources"] == old["raw_sources"]
    for name, info in manifest["outputs"].items():
        p = folder / name
        assert p.is_file() and p.stat().st_size == info["bytes"]
        assert _sha(p) == info["sha256"]


def test_v2_monthly_audit_includes_april_recheck_before_superseded_failure():
    audit = (
        ROOT
        / "data/readiness/project_closure_2026_11/monthly_validation_status_audit_2026_12_04_v2.json"
    )
    data = json.loads(audit.read_text(encoding="utf-8-sig"))
    row = next(x for x in data["rows"] if x["month"] == "2025_04")
    assert row["report_status"] == "PROCESSED_AND_VALIDATED"
    assert "phase_4do_4_recheck" in row["status_evidence"]
    assert "tracking[0].status=PASS" in row["status_evidence"]
    assert "tracking[1].status=PASS" in row["status_evidence"]
    assert "tracking[2].status=PASS" in row["status_evidence"]
    assert (
        "phase_4do_4\\phase_4do_4_summary.json::tracking_failures=2"
        in row["warning_evidence"]
    )
    assert row["numeric_tokens_match_approved_corrections"] is True
