import ast
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_TARGETS = (
    ("acquire_2024_01.py", "TARGET_DIR"),
    ("acquire_2025_04_4dn.py", "TARGET_DIR"),
    ("audit_2024_02_4x1.py", "TARGET_DIR"),
    ("audit_2024_03_4aa1.py", "TARGET_DIR"),
    ("audit_4g_1.py", "AUDIT_DIR"),
    ("audit_4s_1.py", "AUDIT_DIR"),
    ("audit_4e_1.py", "AUDIT_DIR"),
    ("audit_4m_1.py", "AUDIT_DIR"),
    ("audit_4o_1.py", "AUDIT_DIR"),
    ("audit_4q_1.py", "AUDIT_DIR"),
    ("spatial_pilot_2023_06.py", "JUNE_DIR"),
    ("spatial_pilot_2023_07.py", "JULY_DIR"),
    ("spatial_pilot_2023_10.py", "OCT_DIR"),
    ("spatial_pilot_2023_11.py", "NOV_DIR"),
    ("spatial_pilot_2023_12.py", "DEC_DIR"),
    ("preflight_2023_09.py", "AUDIT_DIR"),
    ("preflight_2023_11.py", "TARGET_DIR"),
    ("preflight_2023_12.py", "TARGET_DIR"),
    ("quality_assessment_2023.py", "OUTPUT_DIR"),
    ("preflight_2023_06.py", "AUDIT_DIR"),
    ("preflight_2023_07.py", "AUDIT_DIR"),
    ("preflight_2023_08.py", "AUDIT_DIR"),
    ("phase_3_1_investigation.py", "OUTPUT_DIR"),
    ("phase_3_2_verification.py", "OUTPUT_DIR"),
    ("reconciliation_2023_01.py", "RECON_DIR"),
    ("reconciliation_2023_02.py", "RECON_DIR"),
    ("reconciliation_2023_03.py", "RECON_DIR"),
    ("execute_phase_4c_6.py", "TARGET_DIR"),
    ("execute_phase_4d_2.py", "TARGET_DIR"),
    ("finalize_documentation_4c_4.py", "TARGET_DIR"),
    ("preflight_and_review_4c_5.py", "TARGET_DIR"),
    ("execute_phase_4e_audit.py", "AUDIT_DIR"),
    ("audit_2025_04_4do3.py", "OUTPUT_DIR"),
    ("audit_2025_04_4do4.py", "OUTPUT_DIR"),
    ("independent_audit_2025_05.py", "AUDIT_DIR"),
    ("investigate_2024_06_peak_pixel.py", "INVESTIGATION_DIR"),
    ("preflight_2024_02_4w.py", "TARGET_DIR"),
)
STATUS_UPDATERS = (
    "update_closure_status_aerosol_pilot.py",
    "update_closure_status_cmr_event_metadata.py",
    "update_closure_status_laads_v2_metadata.py",
    "update_closure_status_inputpointer.py",
    "update_closure_status_landwater_class5.py",
    "update_closure_status_mcd19a2_range_discrepancy.py",
    "update_closure_status_qa_num_semantics.py",
    "update_closure_status_snow_validation.py",
    "update_closure_status_vnp46a3_input_lineage.py",
    "update_closure_status_vnp46a3_reprocessing_metadata.py",
)


def test_phase4do5_builder_checks_final_path_and_stages_before_directory_promotion():
    source = (ROOT / "scripts" / "build_2025_04_4do5_errata.py").read_text(
        encoding="utf-8-sig"
    )
    tree = ast.parse(source)
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    body = ast.get_source_segment(source, main)
    assert "os.path.exists(OUTPUT_DIR)" in body
    assert "os.path.exists(staging_dir)" in body
    assert "os.makedirs(staging_dir, exist_ok=False)" in body
    assert "_build_into(staging_dir)" in body
    assert "os.rename(staging_dir, OUTPUT_DIR)" in body
    assert (
        body.index("os.path.exists(OUTPUT_DIR)")
        < body.index("os.makedirs(staging_dir, exist_ok=False)")
        < body.index("_build_into(staging_dir)")
        < body.index("os.rename(staging_dir, OUTPUT_DIR)")
    )


@pytest.mark.parametrize(("filename", "directory_variable"), OUTPUT_TARGETS)
def test_existing_output_directory_blocks_before_log_or_output_write(
    filename, directory_variable, tmp_path
):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    entrypoint = {
        "phase_3_1_investigation.py": "run_investigation",
        "phase_3_2_verification.py": "run_verification",
    }.get(filename, "main")
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == entrypoint
    )
    creates = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "os"
        and node.func.attr == "makedirs"
        and node.args
        and ast.unparse(node.args[0]) == directory_variable
        and any(
            keyword.arg == "exist_ok"
            and isinstance(keyword.value, ast.Constant)
            and keyword.value.value is False
            for keyword in node.keywords
        )
    ]
    assert len(creates) == 1, filename
    create = creates[0]
    writers = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "open"
        and len(node.args) > 1
        and isinstance(node.args[1], ast.Constant)
        and isinstance(node.args[1].value, str)
        and any(flag in node.args[1].value for flag in "wax+")
    ]
    assert writers, filename
    assert create.lineno < min(node.lineno for node in writers)

    existing_dir = tmp_path / "existing_output"
    existing_dir.mkdir()
    sentinel = existing_dir / "previous_evidence.txt"
    sentinel.write_bytes(b"preserve-existing-output")
    module = ast.Module(body=[ast.Expr(value=create)], type_ignores=[])
    code = compile(ast.fix_missing_locations(module), "<exclusive-output-dir>", "exec")
    with pytest.raises(FileExistsError):
        exec(code, {"os": os, directory_variable: str(existing_dir)})
    assert sentinel.read_bytes() == b"preserve-existing-output"


@pytest.mark.parametrize("filename", STATUS_UPDATERS)
def test_status_updater_uses_shared_exclusive_atomic_writer(filename):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source, filename=filename)
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    writers = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "write_json_with_exclusive_backup"
    ]
    assert len(writers) == 1, filename
    call = writers[0]
    assert len(call.args) == 3, filename
    assert ast.unparse(call.args[0]) == "STATUS", filename
    assert ast.unparse(call.args[1]) == "status", filename
    assert ast.unparse(call.args[2]) in {"backup_path", "status_backup"}, filename
    assert "from closure_status_io import write_json_with_exclusive_backup" in source
    direct_writes = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "STATUS"
        and node.func.attr in {"write_text", "write_bytes"}
    ]
    assert not direct_writes, filename


def test_4bb1_audit_uses_atomic_fail_closed_directory_creation():
    source = (ROOT / "scripts" / "audit_2024_03_4bb1.py").read_text(
        encoding="utf-8-sig"
    )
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
        and ast.unparse(node.test) == "os.path.exists(AUDIT_DIR)"
        and any(isinstance(child, ast.Raise) for child in ast.walk(node))
    ]
    creates = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "os"
        and node.func.attr == "makedirs"
        and node.args
        and ast.unparse(node.args[0]) == "AUDIT_DIR"
        and any(
            k.arg == "exist_ok"
            and isinstance(k.value, ast.Constant)
            and k.value.value is False
            for k in node.keywords
        )
    ]
    writers = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "open"
        and len(node.args) > 1
        and isinstance(node.args[1], ast.Constant)
        and isinstance(node.args[1].value, str)
        and any(flag in node.args[1].value for flag in "wax+")
    ]
    assert len(guards) == len(creates) == 1
    assert writers and creates[0].lineno < min(node.lineno for node in writers)


@pytest.mark.parametrize(
    ("filename", "directory_expression", "log_filename"),
    (
        ("spatial_pilot_2024_08.py", "d", "phase_4cq_execution_log.txt"),
        ("spatial_pilot_2024_09.py", "target_dir", "phase_4ct_execution_log.txt"),
        ("audit_2024_07_4cn1.py", "candidate_dir", "phase_4cn_1_execution_log.txt"),
    ),
)
def test_monthly_run_directories_and_logs_are_exclusive(
    filename, directory_expression, log_filename
):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    exclusive_mkdirs = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "makedirs"
        and node.args
        and ast.unparse(node.args[0]) == directory_expression
        and any(
            keyword.arg == "exist_ok"
            and isinstance(keyword.value, ast.Constant)
            and keyword.value.value is False
            for keyword in node.keywords
        )
    ]
    assert exclusive_mkdirs, filename
    log_opens = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "open"
        and len(node.args) > 1
        and isinstance(node.args[1], ast.Constant)
        and node.args[1].value == "x"
    ]
    assert log_opens, filename
    log_path_assignments = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "exec_log_path"
            for target in node.targets
        )
        and log_filename in ast.unparse(node.value)
    ]
    assert log_path_assignments, filename


@pytest.mark.parametrize(
    "filename",
    (
        "spatial_pilot_2024_10.py",
        "spatial_pilot_2024_11.py",
        "spatial_pilot_2024_12.py",
        "spatial_pilot_2025_01.py",
        "spatial_pilot_2025_02.py",
        "spatial_pilot_2025_03.py",
        "spatial_pilot_2025_04.py",
        "spatial_pilot_2025_05.py",
        "audit_2024_07_4cm1.py",
        "audit_2025_04_4do1.py",
    ),
)
def test_monthly_processing_and_audit_directories_are_exclusive(filename):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    creates = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "makedirs"
        and any(
            k.arg == "exist_ok"
            and isinstance(k.value, ast.Constant)
            and k.value.value is False
            for k in node.keywords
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
    assert creates, filename
    assert exclusive_logs, filename
