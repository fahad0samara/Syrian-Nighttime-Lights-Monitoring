import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "reconcile_scientific_release_gates_20261203.py"
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def test_scientific_gate_reconciliation_is_import_safe_and_fail_closed():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    assert any(
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "__name__"
        for node in tree.body
    )
    source = SCRIPT.read_text(encoding="utf-8")
    assert "Refusing to overwrite existing reconciliation" in source
    assert "run_staged_output_set" in source
    assert "OUTPUT_MD.write_text" not in source
    assert "OUTPUT_JSON.write_text" not in source


def test_scientific_gate_reconciliation_keeps_only_evidence_supported_open_gates():
    evidence = json.loads(
        (CLOSURE / "scientific_release_gate_reconciliation_2026_12_03.json").read_text(
            encoding="utf-8"
        )
    )
    gates = evidence["gates"]
    assert evidence["all_preconditions_pass"] is True
    assert evidence["overall_release_status"] == "PARTIALLY_COMPLETE"
    assert gates["calibration_lut"]["status"] == "OPEN_NOT_CONFIRMED"
    assert gates["snow_residual"]["status"] == "OPEN_NOT_INDEPENDENTLY_VALIDATED"
    assert gates["dust_residual"]["status"] == "OPEN_NOT_INDEPENDENTLY_VALIDATED"
    assert gates["platform_comparability"]["status"] == "OPEN_NO_OVERLAP_DATA"
    assert gates["landwater_class5"]["status"] == "RESOLVED_SEMANTICS_AND_PARTITION"
    assert gates["qa_num_semantics"]["status"] == "RESOLVED_AS_SEPARATE_FIELDS"
    assert evidence["no_production_changes"] is True
    assert evidence["license_terms_accepted"] is False
    assert len(evidence["evidence"]) == 8
    for item in evidence["evidence"]:
        path = ROOT / item["path"]
        assert path.is_file()
        assert path.stat().st_size == item["size_bytes"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]


def _load_script_module():
    import importlib.util

    spec = importlib.util.spec_from_file_location("scientific_gate_reconcile", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_scientific_gate_reconciliation_staged_writer_publishes_complete_pair(tmp_path):
    module = _load_script_module()
    module.CLOSURE = tmp_path
    module.OUTPUT_MD = tmp_path / "report.md"
    module.OUTPUT_JSON = tmp_path / "report.json"

    publication = module.write_outputs({"status": "ok"}, "complete report")
    assert publication == "PUBLISHED"
    assert module.OUTPUT_MD.read_text(encoding="utf-8") == "complete report"
    assert json.loads(module.OUTPUT_JSON.read_text(encoding="utf-8")) == {
        "status": "ok"
    }


def test_scientific_gate_reconciliation_staged_writer_discards_failed_second_write(
    tmp_path, monkeypatch
):
    module = _load_script_module()
    module.CLOSURE = tmp_path
    module.OUTPUT_MD = tmp_path / "report.md"
    module.OUTPUT_JSON = tmp_path / "report.json"
    original = Path.write_text

    def fail_json_write(path, data, *args, **kwargs):
        if path.name == "report.json" and path.parent.name.endswith(".building"):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json_write)
    import pytest

    with pytest.raises(OSError, match="simulated JSON write failure"):
        module.write_outputs({"status": "ok"}, "complete report")
    assert not module.OUTPUT_MD.exists()
    assert not module.OUTPUT_JSON.exists()
    assert not list(tmp_path.glob("*.building"))
    assert not list(tmp_path.glob(".*.building"))
