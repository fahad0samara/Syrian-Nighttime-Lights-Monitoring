import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = (
    "update_closure_status_inputpointer.py",
    "update_closure_status_landwater_class5.py",
    "update_closure_status_qa_num_semantics.py",
    "validate_schema_harmonized_tables.py",
)


def test_additional_closure_scripts_are_import_safe():
    for filename in SCRIPTS:
        tree = ast.parse((ROOT / "scripts" / filename).read_text(encoding="utf-8"))
        assert any(
            isinstance(n, ast.FunctionDef) and n.name == "main" for n in tree.body
        ), filename
        assert any(
            isinstance(n, ast.If)
            and ast.unparse(n.test).replace(chr(39), chr(34))
            == '__name__ == "__main__"'
            for n in tree.body
        ), filename
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.If)):
                continue
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                fn = node.value.func
                name = (
                    fn.id
                    if isinstance(fn, ast.Name)
                    else fn.attr
                    if isinstance(fn, ast.Attribute)
                    else ""
                )
                assert name in {"Path"}, (
                    f"unexpected top-level call {name} in {filename}:{node.lineno}"
                )
            elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                raise AssertionError(f"top-level call in {filename}:{node.lineno}")
