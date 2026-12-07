import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"


def test_local_reproducibility_inventory_records_limits_without_overclaiming():
    result = json.loads(
        (
            CLOSURE / "local_environment_reproducibility_inventory_2026_12_04.json"
        ).read_text(encoding="utf-8")
    )
    assert result["source_scan"]["python_files"] == result["source_scan"]["ast_parsed"]
    assert result["source_scan"]["parse_errors"] == []
    assert all(
        item["importable"] for item in result["source_scan"]["third_party_roots"]
    )
    assert (
        result["packaging_metadata"]["canonical_dependency_specification_present"]
        is False
    )
    assert result["packaging_metadata"]["git_repository_detected"] is False
    assert result["installed_environment"]["pip_check_conflicts"]
    assert result["preservation"]["raw_hdf5_modified"] is False
    assert result["preservation"]["packages_changed"] is False


def test_inventory_does_not_claim_clean_environment_or_install_recipe():
    text = (
        CLOSURE / "local_environment_reproducibility_inventory_2026_12_04.md"
    ).read_text(encoding="utf-8")
    assert "no canonical dependency/lock file found" in text
    assert "No clean-environment installation or end-to-end rerun is claimed" in text
    assert "not a lockfile or installation recipe" in text
