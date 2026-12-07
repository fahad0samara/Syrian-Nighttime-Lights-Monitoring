import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = (
    "acquire_2024_09_4cs.py",
    "acquire_2024_10_4cv.py",
    "acquire_2024_11_4cy.py",
    "audit_2024_08_4cp1.py",
    "audit_2024_08_4cq1.py",
    "audit_2024_09_4ct1.py",
    "audit_2024_10_4cw1.py",
    "readiness_assessment_2024_10_4cu.py",
    "spatial_pilot_2024_07.py",
    "spatial_pilot_2024_08.py",
    "spatial_pilot_2024_09.py",
    "spatial_pilot_2024_10.py",
    "spatial_pilot_2024_11.py",
    "spatial_pilot_2024_12.py",
)


def is_os_listdir(node):
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "os"
        and node.func.attr == "listdir"
    )


@pytest.mark.parametrize("filename", SCRIPTS)
def test_existing_execution_log_is_included_in_destination_collision_check(filename):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    if filename in {
        "spatial_pilot_2024_08.py",
        "spatial_pilot_2024_09.py",
        "spatial_pilot_2024_10.py",
        "spatial_pilot_2024_11.py",
        "spatial_pilot_2024_12.py",
        "spatial_pilot_2025_01.py",
        "spatial_pilot_2025_02.py",
        "spatial_pilot_2025_03.py",
        "spatial_pilot_2025_04.py",
        "spatial_pilot_2025_05.py",
    }:
        exclusive_dirs = [
            node
            for node in ast.walk(main)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "makedirs"
            and any(
                keyword.arg == "exist_ok"
                and isinstance(keyword.value, ast.Constant)
                and keyword.value.value is False
                for keyword in node.keywords
            )
        ]
        exclusive_logs = [
            node
            for node in ast.walk(main)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "open"
            and len(node.args) > 1
            and isinstance(node.args[1], ast.Constant)
            and node.args[1].value == "x"
        ]
        assert exclusive_dirs, (
            f"No exclusive output-directory reservation in {filename}"
        )
        assert exclusive_logs, f"No exclusive execution-log creation in {filename}"
        return

    assignments = []
    for node in ast.walk(main):
        if isinstance(node, ast.Assign):
            names = {
                target.id for target in node.targets if isinstance(target, ast.Name)
            }
            if names.intersection({"existing", "existing_items"}):
                assignments.append(node.value)
    assert assignments, f"No destination-entry inventory in {filename}"
    inventory = next(
        value
        for value in assignments
        if is_os_listdir(value)
        or (
            isinstance(value, ast.ListComp)
            and any(is_os_listdir(gen.iter) for gen in value.generators)
        )
    )
    if isinstance(inventory, ast.ListComp):
        assert all(not generator.ifs for generator in inventory.generators)
    assert "execution_log" not in ast.unparse(inventory).lower()
    assert any(
        isinstance(node, ast.If)
        and any(
            name in ast.unparse(node.test) for name in ("existing", "existing_items")
        )
        for node in ast.walk(main)
    ), f"No blocking guard consumes the directory inventory in {filename}"
