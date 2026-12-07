import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/core_dependency_scope_audit_2026_12_04.json"
)


def test_core_dependency_scope_is_available_and_conflicts_are_scoped():
    result = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    assert result["findings"]["core_import_roots_missing"] == []
    assert result["findings"]["all_core_import_roots_available"] is True
    assert len(result["pip_check"]["conflicts"]) == 11
    assert all(
        c["classification"] == "SHARED_ENVIRONMENT_OTHER_APPLICATION"
        for c in result["pip_check"]["conflicts"]
    )
    assert result["findings"]["clean_environment_tested"] is False
    assert result["findings"]["requirements_lock_created"] is False
    assert result["preservation"]["packages_changed"] is False


def test_invalid_distribution_warnings_are_recorded_not_repaired():
    result = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    assert len(result["pip_check"]["invalid_distribution_warnings"]) == 3
    assert result["preservation"]["network_used"] is False
