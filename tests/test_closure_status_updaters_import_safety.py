import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = (
    "update_closure_status_aerosol_pilot.py",
    "update_closure_status_cmr_event_metadata.py",
    "update_closure_status_laads_v2_metadata.py",
    "update_closure_status_snow_validation.py",
    "update_closure_status_vnp46a3_input_lineage.py",
    "update_closure_status_vnp46a3_reprocessing_metadata.py",
    "update_closure_status_inputpointer.py",
    "update_closure_status_landwater_class5.py",
    "update_closure_status_mcd19a2_range_discrepancy.py",
    "update_closure_status_qa_num_semantics.py",
)


def test_closure_status_updaters_defer_all_work_until_main():
    for filename in SCRIPTS:
        source = (ROOT / "scripts" / filename).read_text(encoding="utf-8")
        tree = ast.parse(source, filename=filename)
        assert any(
            isinstance(node, ast.FunctionDef) and node.name == "main"
            for node in tree.body
        ), filename
        guards = [node for node in tree.body if isinstance(node, ast.If)]
        assert any(
            ast.unparse(node.test).replace(chr(39), chr(34)) == '__name__ == "__main__"'
            for node in guards
        ), filename
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.If)):
                continue
            if isinstance(node, ast.Assign):
                assert not isinstance(node.value, ast.Call), (
                    f"top-level call in {filename}:{node.lineno}"
                )
            elif isinstance(node, ast.AnnAssign):
                assert not isinstance(node.value, ast.Call), (
                    f"top-level call in {filename}:{node.lineno}"
                )
            elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                raise AssertionError(f"top-level call in {filename}:{node.lineno}")
