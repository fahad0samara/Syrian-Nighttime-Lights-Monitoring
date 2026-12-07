import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_monthly_validation_statuses_20261203.py"


def test_monthly_status_audit_script_is_import_safe_and_main_guarded():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    allowed = (
        ast.Import,
        ast.ImportFrom,
        ast.Assign,
        ast.AnnAssign,
        ast.FunctionDef,
        ast.If,
        ast.Try,
    )
    assert all(isinstance(node, allowed) for node in tree.body)
    assert any(
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "__name__"
        for node in tree.body
    )


def test_monthly_status_audit_preflights_all_fixed_outputs_before_manifest_read():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    source = SCRIPT.read_text(encoding="utf-8")
    assert "monthly_validation_status_audit_2026_12_04_v2.csv" in source
    assert "monthly_validation_status_audit_2026_12_04_v2.json" in source
    assert "monthly_validation_status_audit_2026_12_04_v2.md" in source
    assert "raise FileExistsError" in source
    calls = [node for node in ast.walk(main) if isinstance(node, ast.Call)]
    manifest_read = next(
        i
        for i, node in enumerate(main.body)
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "manifest" for t in node.targets)
    )
    assert isinstance(main.body[0], ast.For)
    assert any(isinstance(node, ast.Raise) for node in ast.walk(main.body[0]))
    assert manifest_read > 0
    assert calls


def _load_audit_module():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "monthly_status_audit_under_test", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_monthly_status_audit_staged_writer_publishes_all_three_outputs(tmp_path):
    module = _load_audit_module()
    module.OUT = tmp_path
    rows = [{"month": "2023_01", "status": "ACCEPTED"}]
    payload = {"reports_reviewed": 1, "rows": rows}
    assert module.write_outputs(rows, payload, "# Audit\n") == "PUBLISHED"
    assert (tmp_path / "monthly_validation_status_audit_2026_12_04_v2.csv").is_file()
    assert (tmp_path / "monthly_validation_status_audit_2026_12_04_v2.json").is_file()
    assert (
        tmp_path / "monthly_validation_status_audit_2026_12_04_v2.md"
    ).read_text() == "# Audit\n"


def test_monthly_status_audit_staged_writer_rolls_back_on_json_failure(
    tmp_path, monkeypatch
):
    import pytest

    module = _load_audit_module()
    module.OUT = tmp_path
    rows = [{"month": "2023_01", "status": "ACCEPTED"}]
    payload = {"reports_reviewed": 1, "rows": rows}
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if (
            path.name == "monthly_validation_status_audit_2026_12_04_v2.json"
            and path.parent.name.endswith(".building")
        ):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        module.write_outputs(rows, payload, "# Audit\n")
    assert not list(tmp_path.glob("monthly_validation_status_audit_2026_12_04_v2.*"))
