import json
from pathlib import Path

from scripts.audit_authoritative_manifest_pointer_consistency_20261204 import audit

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"


def test_all_current_document_manifest_pointers_match_closure_status():
    result = audit()
    assert result["status"] == "PASS"
    assert result["checks"] == 7
    assert result["passed"] == 7
    assert result["failed"] == 0


def test_manifest_pointer_audit_evidence_is_passed_and_scoped():
    result = json.loads(
        (
            CLOSURE / "authoritative_manifest_pointer_consistency_2026_12_04.json"
        ).read_text(encoding="utf-8")
    )
    assert result["status"] == "PASS"
    assert "Historical manifest checkpoints" in result["interpretation"]
