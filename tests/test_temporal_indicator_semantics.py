import json
from pathlib import Path

from scripts.audit_temporal_indicator_semantics_20261204 import audit

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"


def test_temporal_indicator_populations_and_denominators_reconcile():
    result = audit()
    assert result["status"] == "PASS"
    assert result["checks"] == 9
    assert result["passed"] == 9
    assert result["failed"] == 0
    assert result["national_temporal_rows"] == 29
    assert result["governorate_temporal_rows"] == 406
    assert result["joint_qa_lwm_rows"] == 13050
    contract = result["metric_population_contract"]
    assert (
        "unstratified"
        in contract["national_temporal_mean_p95_positive_count_zero_share"]
    )
    assert "QA0-only" in contract["governorate_temporal_mean_p95"]
    assert "not settlement" in contract["pip_gt1_pct"]


def test_published_semantics_evidence_matches_read_only_audit():
    result = json.loads(
        (CLOSURE / "temporal_indicator_semantics_audit_2026_12_04.json").read_text(
            encoding="utf-8"
        )
    )
    assert result["status"] == "PASS"
    assert result["preservation"]["raw_hdf5_modified"] is False
    assert result["preservation"]["production_outputs_modified"] is False
    assert result["preservation"]["historical_temporal_outputs_modified"] is False
    assert result["preservation"]["scientific_gate_dispositions_changed"] is False
