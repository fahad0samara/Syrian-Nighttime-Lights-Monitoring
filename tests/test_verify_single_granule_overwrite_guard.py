import ast
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts" / "verify_single_granule.py"


def test_single_granule_refuses_existing_raw_or_audit_before_network_or_writes(
    tmp_path,
):
    source = SOURCE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "run_single_granule_verification"
    )
    guard = next(
        node
        for node in function.body
        if isinstance(node, ast.If)
        and "DEST_PATH" in ast.unparse(node.test)
        and "AUDIT_PATH" in ast.unparse(node.test)
    )
    assert "FileExistsError" in ast.unparse(guard)
    first_network = next(
        node
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "requests"
        and node.func.attr == "head"
    )
    first_download = next(
        node
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "download_granule_resumable"
    )
    assert guard.lineno < first_network.lineno < first_download.lineno
    assert 'open(AUDIT_PATH, "x"' in source

    guard_module = ast.Module(body=[guard], type_ignores=[])
    code = compile(ast.fix_missing_locations(guard_module), "<overwrite-guard>", "exec")
    raw = tmp_path / "existing_granule.h5"
    audit = tmp_path / "existing_audit.json"
    raw.write_bytes(b"raw-evidence-sentinel")
    audit.write_bytes(b"audit-evidence-sentinel")

    for raw_path, audit_path in (
        (raw, tmp_path / "absent.json"),
        (tmp_path / "absent.h5", audit),
    ):
        with __import__("pytest").raises(FileExistsError):
            exec(
                code,
                {"os": os, "DEST_PATH": str(raw_path), "AUDIT_PATH": str(audit_path)},
            )
    assert raw.read_bytes() == b"raw-evidence-sentinel"
    assert audit.read_bytes() == b"audit-evidence-sentinel"
