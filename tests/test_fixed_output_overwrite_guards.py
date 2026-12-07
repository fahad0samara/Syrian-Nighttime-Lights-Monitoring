import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    ("spatial_pilot_2023_01.py", "run_pilot"),
    ("spatial_pilot_2023_02.py", "run_pilot"),
    ("spatial_pilot_2023_03.py", "run_pilot"),
    ("spatial_pilot_2023_04.py", "run_pilot"),
    ("spatial_pilot_2023_05.py", "run_pilot"),
    ("spatial_pilot_2024_04.py", "main"),
    ("acquire_2024_04_4cd.py", "main"),
    ("acquire_2024_08_4cp.py", "main"),
    ("spatial_pilot_2023_08.py", "main"),
    ("spatial_pilot_2023_09.py", "main"),
    ("spatial_pilot_2024_01.py", "main"),
    ("acquire_2024_02.py", "main"),
    ("acquire_2025_05_4dq.py", "main"),
    ("audit_4c_1.py", "main"),
    ("audit_4c_3.py", "main"),
    ("audit_4d_1.py", "main"),
    ("audit_4e_2.py", "main"),
    ("audit_4i_1.py", "main"),
    ("audit_4k_1.py", "main"),
    ("audit_4v_1.py", "main"),
    ("cross_month_review.py", "main"),
    ("forensic_boundary_4v2.py", "main"),
    ("generate_v3_and_reports_4c_5.py", "main"),
)


def _calls(node):
    return [child for child in ast.walk(node) if isinstance(child, ast.Call)]


@pytest.mark.parametrize(("filename", "function_name"), CASES)
def test_fixed_output_directories_are_blocked_before_any_output_open(
    filename, function_name
):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    function = next(
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == function_name
    )

    calls = _calls(function)
    inventory_calls = [
        call
        for call in calls
        if isinstance(call.func, ast.Attribute)
        and isinstance(call.func.value, ast.Name)
        and call.func.value.id == "os"
        and call.func.attr == "listdir"
    ]
    assert inventory_calls, f"{filename} has no destination-entry inventory"

    blocking_guards = [
        node
        for node in ast.walk(function)
        if isinstance(node, ast.If)
        and "existing_items" in ast.unparse(node.test)
        and "SystemExit" in ast.unparse(node)
    ]
    assert blocking_guards, f"{filename} has no blocking non-empty-directory guard"

    output_lines = []
    for call in calls:
        name = (
            call.func.attr
            if isinstance(call.func, ast.Attribute)
            else call.func.id
            if isinstance(call.func, ast.Name)
            else ""
        )
        is_writer = name in {
            "to_csv",
            "to_file",
            "to_hdf",
            "to_parquet",
            "to_excel",
            "write_text",
            "write_bytes",
            "makedirs",
        }
        if name == "open" and len(call.args) > 1:
            mode = call.args[1]
            is_writer = (
                isinstance(mode, ast.Constant)
                and isinstance(mode.value, str)
                and any(flag in mode.value for flag in "wax+")
            )
        if is_writer:
            output_lines.append(call.lineno)

    assert output_lines, f"{filename} has no detected output writer"
    assert min(call.lineno for call in inventory_calls) < min(output_lines), (
        f"{filename} opens/writes outputs before inspecting the destination"
    )


@pytest.mark.parametrize(
    ("filename", "expected_outputs"),
    (
        (
            "audit_jan2024_qa_snow_landwater_intersections.py",
            {
                "jan2024_qa_snow_landwater_intersections.csv",
                "jan2024_qa_snow_landwater_intersections.json",
            },
        ),
        (
            "audit_qa_landwater_population_29_months.py",
            {
                "qa_landwater_population_29_months.csv",
                "qa_landwater_population_29_months_summary.json",
            },
        ),
    ),
)
def test_safe_audit_output_guard_covers_every_fixed_output(filename, expected_outputs):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    calls = _calls(function)
    guard_calls = [
        call
        for call in calls
        if isinstance(call.func, ast.Name) and call.func.id == "ensure_outputs_absent"
    ]
    assert guard_calls, f"{filename} does not preflight output paths"
    guarded_names = {
        node.value
        for call in guard_calls
        for node in ast.walk(call)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value.lower().endswith((".csv", ".json", ".md", ".txt"))
    }
    assert expected_outputs <= guarded_names

    writer_lines = [
        call.lineno
        for call in calls
        if (isinstance(call.func, ast.Attribute) and call.func.attr == "write_text")
        or (
            isinstance(call.func, ast.Attribute)
            and call.func.attr == "open"
            and len(call.args) > 0
            and isinstance(call.args[0], ast.Constant)
            and isinstance(call.args[0].value, str)
            and any(flag in call.args[0].value for flag in "wax+")
        )
    ]
    assert writer_lines
    assert min(call.lineno for call in guard_calls) < min(writer_lines)
