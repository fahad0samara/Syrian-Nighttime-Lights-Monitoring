import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/dependency_closure_reproducibility_2026_12_05/dependency_closure_reproducibility.json"
)


def load():
    return json.loads(EVIDENCE.read_text(encoding="utf-8"))


def test_all_project_python_sources_parse_and_import_roots_resolve():
    data = load()
    scan = data["source_scan"]
    closure = data["dependency_closure"]
    assert scan["python_files"] == 464
    assert scan["parsed_files"] == scan["python_files"]
    assert scan["parse_errors"] == []
    assert closure["unresolved_import_roots"] == []
    assert closure["missing_transitive_requirements"] == []


def test_observed_transitive_dependency_closure_is_complete_for_current_platform():
    data = load()
    closure = data["dependency_closure"]
    assert len(closure["direct_distributions"]) == 17
    assert closure["transitive_distribution_count"] == 37
    assert len(closure["transitive_distributions"]) == 37
    assert all(row["version_observed"] for row in closure["transitive_distributions"])


def test_inventory_does_not_misrepresent_observed_versions_as_clean_lockfile():
    data = load()
    assert data["packaging"]["present"] == []
    assert data["interpretation"]["observed_versions_are_not_a_lockfile"] is True
    assert data["interpretation"]["clean_environment_installation_tested"] is False
    assert data["interpretation"]["no_package_changes"] is True
    assert data["interpretation"]["no_network_used"] is True
    assert data["interpretation"]["no_raw_or_production_data_modified"] is True


def test_dynamic_import_sites_are_preserved_for_manual_review():
    data = load()
    sites = data["source_scan"]["dynamic_import_sites"]
    assert len(sites) == 38
    assert all(item["file"] and item["line"] > 0 for item in sites)
