import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "flagged_script_output_and_import_safety_2026_12_05_v4"
    / "flagged_script_output_and_import_safety.json"
)


def load():
    return json.loads(EVIDENCE.read_text(encoding="utf-8"))


def test_all_twenty_previously_flagged_scripts_are_reviewed():
    data = load()
    assert data["reviewed_script_count"] == 20
    assert len(data["scripts"]) == 20
    assert len({row["script"] for row in data["scripts"]}) == 20


def test_every_reviewed_script_has_main_guard_and_no_module_level_writer():
    data = load()
    assert data["all_reviewed_scripts_have_main_guard"] is True
    assert data["all_reviewed_scripts_have_no_module_level_writer_calls"] is True
    assert all(row["main_guard"] for row in data["scripts"])
    assert all(row["module_level_writer_calls"] == [] for row in data["scripts"])
    assert all(row["static_import_safe"] for row in data["scripts"])


def test_all_reviewed_scripts_have_a_fail_closed_output_strategy():
    data = load()
    assert data["output_guard_counts"] == {
        "ensure_outputs_absent": 16,
        "run_staged_output_set": 3,
        "manual_existing_output_preflight": 1,
    }
    assert data["unguarded_scripts"] == []
    assert data["import_unsafe_scripts"] == []
    assert all(row["output_guard_call_present"] for row in data["scripts"])


def test_scope_and_non_execution_limits_are_explicit():
    data = load()
    assert data["disposition"] == "PASS_FOR_THE_20_PREVIOUSLY_FLAGGED_SCRIPTS"
    assert "not a claim that every script in the repository" in data["scope"]
    assert data["raw_inputs_modified"] is False
    assert data["production_outputs_modified"] is False
    assert data["scripts_executed"] is False
    assert data["release_status"] == "PARTIALLY_COMPLETE"
