import ast
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (
    ("audit_2025_01_4df1.py", "BRAIN_ARTIFACT_PATH"),
    ("audit_2025_02_4dh1.py", "BRAIN_REPORT"),
    ("audit_2025_02_4di1.py", "BRAIN_ARTIFACT_PATH"),
    ("audit_2025_03_4dk1.py", "BRAIN_REPORT"),
    ("audit_2025_03_4dl1.py", "BRAIN_ARTIFACT_PATH"),
    ("readiness_assessment_2025_02_4dg.py", "BRAIN_ARTIFACT_PATH"),
    ("readiness_assessment_2025_03_4dj.py", "BRAIN_ARTIFACT_PATH"),
)


@pytest.mark.parametrize(("filename", "artifact_variable"), TARGETS)
def test_existing_brain_artifact_blocks_run_before_output_creation(
    filename, artifact_variable, tmp_path
):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    guards = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.If)
        and f"os.path.exists({artifact_variable})" == ast.unparse(node.test)
        and any(isinstance(child, ast.Raise) for child in ast.walk(node))
    ]
    assert len(guards) == 1, filename
    guard = guards[0]

    output_creations = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "makedirs"
        and node.lineno > main.lineno
    ]
    assert output_creations, filename
    assert guard.lineno < min(node.lineno for node in output_creations)

    existing_artifact = tmp_path / "existing_brain_report.md"
    existing_artifact.write_bytes(b"preserve-existing-brain-artifact")
    module = ast.Module(body=[guard], type_ignores=[])
    code = compile(ast.fix_missing_locations(module), "<brain-artifact-guard>", "exec")
    namespace = {"os": os, artifact_variable: str(existing_artifact)}
    with pytest.raises(FileExistsError):
        exec(code, namespace)
    assert existing_artifact.read_bytes() == b"preserve-existing-brain-artifact"
