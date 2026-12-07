import ast
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    ("audit_2024_04_4ce1.py", "AUDIT_DIR"),
    ("audit_2024_05_4cg1.py", "TARGET_DIR"),
)


def _guard(filename):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source, filename=filename)
    main = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"
    )
    guard = next(
        n
        for n in main.body
        if isinstance(n, ast.If)
        and isinstance(n.test, ast.Call)
        and ast.unparse(n.test).startswith("os.path.exists(")
    )
    return compile(ast.Module(body=[guard], type_ignores=[]), filename, "exec")


@pytest.mark.parametrize(("filename", "directory_name"), CASES)
def test_nonempty_existing_audit_directory_is_rejected_without_touching_evidence(
    filename, directory_name, tmp_path
):
    directory = tmp_path / "existing-output"
    directory.mkdir()
    sentinel = directory / "prior-evidence.bin"
    sentinel.write_bytes(b"immutable-prior-evidence")
    with pytest.raises(SystemExit):
        exec(_guard(filename), {"os": os, "sys": sys, directory_name: str(directory)})
    assert sentinel.read_bytes() == b"immutable-prior-evidence"


@pytest.mark.parametrize(("filename", "directory_name"), CASES)
def test_empty_existing_directory_is_the_only_resumable_case(
    filename, directory_name, tmp_path
):
    directory = tmp_path / "empty-output"
    directory.mkdir()
    exec(_guard(filename), {"os": os, "sys": sys, directory_name: str(directory)})
    assert list(directory.iterdir()) == []
