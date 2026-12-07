import ast
import importlib.util
import hashlib
import json
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_event_window_input_coverage_context_20261203.py"
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def test_event_window_audit_is_import_safe_and_refuses_overwrite():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    assert any(
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "__name__"
        for node in tree.body
    )
    source = SCRIPT.read_text(encoding="utf-8")
    assert "Refusing to overwrite existing event-window audit" in source
    assert "run_staged_output_set" in source
    assert "OUTPUT_MD.write_text" not in source
    assert "OUTPUT_JSON.write_text" not in source


def test_event_window_audit_does_not_promote_inputpointer_gaps_to_pixel_failures():
    result = json.loads(
        (CLOSURE / "event_window_input_coverage_context_2026_12_03.json").read_text(
            encoding="utf-8"
        )
    )
    totals = result["totals"]
    assert totals["event_windows_reviewed"] == 12
    assert totals["event_grid_expected_records"] == 440
    assert totals["inputpointer_listed_records"] == 348
    assert totals["unlisted_event_occurrences"] == 92
    assert totals["unique_unlisted_input_references"] == 86
    assert totals["duplicate_event_occurrences"] == 6
    assert totals["event_windows_overlap"] is True
    assert (
        totals["event_grid_comparator_is_validated_completeness_requirement"] is False
    )
    assert totals["causal_impact_established"] is False
    assert totals["syria_pixel_impact_established"] is False
    assert result["safeguards"]["production_outputs_modified"] is False
    for item in result["source_evidence"]:
        path = ROOT / item["path"]
        assert path.is_file()
        assert path.stat().st_size == item["size_bytes"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]


def _load_event_window_module():
    spec = importlib.util.spec_from_file_location("event_window_audit_writer", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_event_window_staged_writer_publishes_complete_pair(tmp_path):
    module = _load_event_window_module()
    module.CLOSURE = tmp_path
    module.OUTPUT_MD = tmp_path / "report.md"
    module.OUTPUT_JSON = tmp_path / "report.json"
    assert module.write_outputs({"status": "ok"}, "report") == "PUBLISHED"
    assert module.OUTPUT_MD.read_text(encoding="utf-8") == "report"
    assert json.loads(module.OUTPUT_JSON.read_text(encoding="utf-8")) == {
        "status": "ok"
    }


def test_event_window_staged_writer_discards_pair_on_second_write_failure(
    tmp_path, monkeypatch
):
    module = _load_event_window_module()
    module.CLOSURE = tmp_path
    module.OUTPUT_MD = tmp_path / "report.md"
    module.OUTPUT_JSON = tmp_path / "report.json"
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if path.name == "report.json" and path.parent.name.endswith(".building"):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        module.write_outputs({"status": "ok"}, "report")
    assert not module.OUTPUT_MD.exists()
    assert not module.OUTPUT_JSON.exists()
