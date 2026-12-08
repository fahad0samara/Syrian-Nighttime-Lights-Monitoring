import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/readiness/project_closure_2026_11"


def test_mcd19a2_integrity_gate_matches_232_granule_evidence():
    missing = [
        str(path.relative_to(ROOT))
        for path in (
            BASE / "closure_status.json",
            BASE / "mcd19a2_8day_sample_integrated_closure_audit_2026_12_05.json",
            BASE / "mcd19a2_integrity_gate_logic_reconciliation_2026_12_05.json",
        )
        if not path.is_file()
    ]
    if missing:
        pytest.skip("private/local evidence is not published: " + ", ".join(missing))
    status = json.loads((BASE / "closure_status.json").read_text(encoding="utf-8"))
    audit = json.loads(
        (
            BASE / "mcd19a2_8day_sample_integrated_closure_audit_2026_12_05.json"
        ).read_text(encoding="utf-8")
    )
    report = json.loads(
        (
            BASE / "mcd19a2_integrity_gate_logic_reconciliation_2026_12_05.json"
        ).read_text(encoding="utf-8")
    )
    integrity = audit["integrity_validation"]
    expected = (
        integrity["audit_rollup_errors"] == 0
        and len(integrity["size_hash_mismatches"]) == 0
        and integrity["audit_granules"] == 232
        and integrity["downloaded"] == 232
        and integrity["part_file_count"] == 0
        and len(integrity["sidecar_missing"]) == 0
    )
    gate = status["scientific_release_gate_reconciliation_2026_12_05"]
    assert expected is True
    assert gate["checks"]["mcd19a2_232_granule_integrity"] is expected
    assert gate["all_preconditions_pass"] is True
    assert report["status"] == "PASS"
    assert report["previous_gate_value"] is False
    assert report["corrected_gate_value"] is True
    assert report["error_count"] == 0


def test_mcd19a2_dust_science_gate_remains_open():
    missing = [
        str(path.relative_to(ROOT))
        for path in (
            BASE / "closure_status.json",
            BASE / "mcd19a2_8day_sample_integrated_closure_audit_2026_12_05.json",
        )
        if not path.is_file()
    ]
    if missing:
        pytest.skip("private/local evidence is not published: " + ", ".join(missing))
    status = json.loads((BASE / "closure_status.json").read_text(encoding="utf-8"))
    audit = json.loads(
        (
            BASE / "mcd19a2_8day_sample_integrated_closure_audit_2026_12_05.json"
        ).read_text(encoding="utf-8")
    )
    gate = status["scientific_release_gate_reconciliation_2026_12_05"]["gates"][
        "dust_residual"
    ]
    integrity = audit["integrity_validation"]
    assert gate["status"] == "OPEN_NOT_INDEPENDENTLY_VALIDATED"
    assert integrity["science_quality_flag_counts"] == {"Not Investigated": 232}
    assert integrity["dust_model_best_share_of_strict_pct"] < 0.1
    assert "AOD is not dust-specific" in gate["remaining_gap"]
