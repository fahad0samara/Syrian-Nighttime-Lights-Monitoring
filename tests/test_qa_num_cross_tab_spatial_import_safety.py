import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_qa_num_cross_tab_spatial.py"


def test_qa_num_cross_tab_audit_is_import_safe_and_fail_closed():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    assert any(isinstance(n, ast.FunctionDef) and n.name == "main" for n in tree.body)
    assert any(
        isinstance(n, ast.If)
        and ast.unparse(n.test).replace(chr(39), chr(34)) == '__name__ == "__main__"'
        for n in tree.body
    )
    main = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"
    )
    calls = [n for n in ast.walk(main) if isinstance(n, ast.Call)]
    assert any(
        isinstance(c.func, ast.Name) and c.func.id == "FileExistsError" for c in calls
    )
    assert any(isinstance(n, ast.ListComp) for n in ast.walk(main))
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.If)):
            continue
        if isinstance(node, ast.Assign):
            if isinstance(node.value, ast.Call):
                fn = node.value.func
                name = (
                    fn.id
                    if isinstance(fn, ast.Name)
                    else f"{fn.value.id}.{fn.attr}"
                    if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name)
                    else ""
                )
                assert name in {"Path", "np.uint16", "np.float32"}, (
                    f"unsafe top-level call {name} at line {node.lineno}"
                )
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            raise AssertionError(f"top-level call at line {node.lineno}")
