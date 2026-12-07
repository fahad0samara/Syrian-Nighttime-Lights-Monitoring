import ast
import importlib
import os
from pathlib import Path

import pytest

from scripts.safe_acquisition_io import (
    all_targets_verified,
    atomic_write_text,
    cmr_size_to_decimal_bytes,
    promote_file_no_overwrite,
    parse_optional_content_length,
    recover_interrupted_promotion,
    validate_hdf5_metadata_rows,
    validate_integrity_rows,
)

ROOT = Path(__file__).resolve().parents[1]
ACQUISITION_SCRIPTS = (
    "acquire_2024_01.py",
    "acquire_2024_02.py",
    "acquire_2024_03.py",
    "acquire_2024_04_4cd.py",
    "acquire_2024_05_4cg.py",
    "acquire_2024_06_4cj.py",
    "acquire_2024_07_4cm.py",
    "acquire_2024_08_4cp.py",
    "acquire_2024_09_4cs.py",
    "acquire_2024_10_4cv.py",
    "acquire_2024_11_4cy.py",
    "acquire_2024_12_4db.py",
    "acquire_2025_01_4de.py",
    "acquire_2025_02_4dh.py",
    "acquire_2025_03_4dk.py",
    "acquire_2025_04_4dn.py",
    "acquire_2025_05_4dq.py",
)


def _calls(node):
    return [child for child in ast.walk(node) if isinstance(child, ast.Call)]


def _contains_raise(node):
    return any(isinstance(child, ast.Raise) for child in ast.walk(node))


def _execute_guard(node, variable, existing_path):
    module = ast.Module(body=[node], type_ignores=[])
    code = compile(ast.fix_missing_locations(module), "<overwrite-guard>", "exec")
    namespace = {
        "os": os,
        "log": lambda *args, **kwargs: None,
        variable: str(existing_path),
    }
    with pytest.raises((FileExistsError, RuntimeError)):
        exec(code, namespace)


def _acquisition_function(tree):
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        source = ast.unparse(node)
        has_part_assignment = (
            "part_path = dest_path + '.part'" in source
            or 'part_path = dest_path + ".part"' in source
        )
        has_promotion = "promote_file_no_overwrite(part_path, dest_path)" in source
        if has_part_assignment and has_promotion:
            return node
    raise AssertionError(
        "Could not locate acquisition function with staging and promotion"
    )


@pytest.mark.parametrize("filename", ACQUISITION_SCRIPTS)
def test_acquisition_preserves_existing_part_and_final_files(filename, tmp_path):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    function = _acquisition_function(tree)
    calls = _calls(function)

    part_guards = [
        node
        for node in ast.walk(function)
        if isinstance(node, ast.If)
        and "os.path.exists(part_path)" in ast.unparse(node.test)
        and _contains_raise(node)
    ]
    assert part_guards, f"{filename} does not block an existing .part file"
    part_guard = min(part_guards, key=lambda node: node.lineno)

    promotions = [
        call
        for call in calls
        if isinstance(call.func, ast.Name)
        and call.func.id == "promote_file_no_overwrite"
        and len(call.args) >= 2
        and "part_path" in ast.unparse(call.args[0])
        and "dest_path" in ast.unparse(call.args[1])
    ]
    assert promotions, f"{filename} has no detected atomic promotion"
    first_promotion = min(promotions, key=lambda call: call.lineno)

    dest_guards = [
        node
        for node in ast.walk(function)
        if isinstance(node, ast.If)
        and "os.path.exists(dest_path)" in ast.unparse(node.test)
        and _contains_raise(node)
        and node.lineno < first_promotion.lineno
    ]
    assert dest_guards, f"{filename} does not block an existing final destination"
    dest_guard = max(dest_guards, key=lambda node: node.lineno)

    staging_writers = []
    for call in calls:
        func = call.func
        name = (
            func.attr
            if isinstance(func, ast.Attribute)
            else (func.id if isinstance(func, ast.Name) else "")
        )
        if name != "open":
            continue
        if isinstance(func, ast.Attribute):
            path_expr = func.value
            mode_args = call.args
        else:
            path_expr = call.args[0] if call.args else None
            mode_args = call.args[1:]
        if path_expr is None or "part_path" not in ast.unparse(path_expr):
            continue
        if mode_args and isinstance(mode_args[0], ast.Constant):
            if isinstance(mode_args[0].value, str) and any(
                flag in mode_args[0].value for flag in "wax+"
            ):
                staging_writers.append(call.lineno)
    assert staging_writers, f"{filename} has no detected staging-file writer"
    assert part_guard.lineno < min(staging_writers)
    assert dest_guard.lineno < first_promotion.lineno

    part_file = tmp_path / "existing.part"
    part_file.write_bytes(b"keep-part-evidence")
    _execute_guard(part_guard, "part_path", part_file)
    assert part_file.read_bytes() == b"keep-part-evidence"

    final_file = tmp_path / "existing.h5"
    final_file.write_bytes(b"keep-final-evidence")
    _execute_guard(dest_guard, "dest_path", final_file)
    assert final_file.read_bytes() == b"keep-final-evidence"


def test_resumable_downloader_protects_final_destinations_and_keeps_restart_semantics(
    tmp_path,
):
    source = (ROOT / "scripts" / "download_pilot_granules.py").read_text(
        encoding="utf-8-sig"
    )
    tree = ast.parse(source)
    function = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and "promote_file_no_overwrite" in ast.unparse(node)
        and "dest_path" in ast.unparse(node)
    )

    response_200 = next(
        node
        for node in ast.walk(function)
        if isinstance(node, ast.If)
        and ast.unparse(node.test).strip() == "response.status_code == 200"
    )
    assert any(
        isinstance(node, ast.Constant) and node.value == "wb"
        for node in ast.walk(response_200)
    )

    promotions = [
        node
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "promote_file_no_overwrite"
    ]
    assert len(promotions) == 2

    dest_guards = [
        node
        for node in ast.walk(function)
        if isinstance(node, ast.If)
        and "os.path.exists(dest_path)" in ast.unparse(node.test)
        and _contains_raise(node)
    ]
    assert len(dest_guards) >= 2
    for index, dest_guard in enumerate(
        sorted(dest_guards, key=lambda node: node.lineno)
    ):
        final_file = tmp_path / f"existing-{index}.h5"
        final_file.write_bytes(b"keep-final-evidence")
        _execute_guard(dest_guard, "dest_path", final_file)
        assert final_file.read_bytes() == b"keep-final-evidence"


@pytest.mark.parametrize(
    "filename",
    ("acquire_2025_02_4dh.py", "acquire_2025_03_4dk.py"),
)
def test_acquisition_brain_report_copy_refuses_existing_artifact(filename, tmp_path):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    guard = next(
        node
        for node in ast.walk(main)
        if isinstance(node, ast.If)
        and "os.path.exists(BRAIN_REPORT)" in ast.unparse(node.test)
        and _contains_raise(node)
    )
    copy_calls = [
        call
        for call in _calls(main)
        if isinstance(call.func, ast.Attribute)
        and call.func.attr == "copy2"
        and len(call.args) >= 2
        and ast.unparse(call.args[1]) == "BRAIN_REPORT"
    ]
    assert copy_calls
    assert guard.lineno < min(call.lineno for call in copy_calls)

    report = tmp_path / "existing_brain_report.md"
    report.write_bytes(b"keep-existing-brain-report")
    _execute_guard(guard, "BRAIN_REPORT", report)
    assert report.read_bytes() == b"keep-existing-brain-report"

def test_march_acquisition_refuses_existing_phase_output_directory(tmp_path):
    source = (ROOT / "scripts" / "acquire_2024_03.py").read_text(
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
        and "os.path.exists(TARGET_DIR)" in ast.unparse(node.test)
        and _contains_raise(node)
    ]
    assert guards, "March acquisition must refuse an existing phase output directory"
    guard = min(guards, key=lambda node: node.lineno)
    mkdir_calls = [
        call
        for call in _calls(main)
        if isinstance(call.func, ast.Attribute)
        and call.func.attr == "makedirs"
        and call.lineno > guard.lineno
    ]
    assert mkdir_calls, "March acquisition must create a fresh output directory after the guard"
    existing_dir = tmp_path / "phase_4aa"
    existing_dir.mkdir()
    evidence = existing_dir / "phase_4aa_summary.json"
    evidence.write_text("preserve-this-evidence", encoding="utf-8")
    _execute_guard(guard, "TARGET_DIR", existing_dir)
    assert evidence.read_text(encoding="utf-8") == "preserve-this-evidence"

def test_march_existing_granule_requires_trusted_size_and_sha256(tmp_path):
    source = (ROOT / "scripts" / "acquire_2024_03.py").read_text(
        encoding="utf-8-sig"
    )
    tree = ast.parse(source)
    helper = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "verify_existing_granule"
    )
    payload = b"trusted-granule-fixture"
    digest = __import__("hashlib").sha256(payload).hexdigest()
    namespace = {
        "os": os,
        "compute_sha256": lambda path: __import__("hashlib").sha256(
            Path(path).read_bytes()
        ).hexdigest(),
        "EXPECTED_EXISTING_GRANULES": {
            "h21v05": {"size_bytes": len(payload), "sha256": digest}
        },
    }
    exec(compile(ast.fix_missing_locations(ast.Module(body=[helper], type_ignores=[])),
                 "<march-existing-granule-guard>", "exec"), namespace)
    valid = tmp_path / "valid.h5"
    valid.write_bytes(payload)
    assert namespace["verify_existing_granule"](valid, "h21v05") == (
        len(payload), digest
    )

    wrong_size = tmp_path / "wrong_size.h5"
    wrong_size.write_bytes(payload + b"x")
    with pytest.raises(ValueError, match="size mismatch"):
        namespace["verify_existing_granule"](wrong_size, "h21v05")

    wrong_hash = tmp_path / "wrong_hash.h5"
    wrong_hash.write_bytes(b"different-data-same-length")
    namespace["EXPECTED_EXISTING_GRANULES"]["h21v05"]["size_bytes"] = wrong_hash.stat().st_size
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        namespace["verify_existing_granule"](wrong_hash, "h21v05")

    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "verify_existing_granule"
        for node in ast.walk(main)
    ), "March main() must call the trusted existing-granule verifier"

@pytest.mark.parametrize("filename", ("acquire_2024_02.py", "acquire_2024_03.py"))
def test_monthly_acquisition_rejects_partial_content_responses(filename):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    status_guards = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.If)
        and ast.unparse(node.test).strip() == "http_status != 200"
    ]
    assert status_guards, (
        f"{filename} must reject HTTP 206 because the downloader does not request byte ranges"
    )
    guard = min(status_guards, key=lambda node: node.lineno)
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "remove"
        and "part_path" in ast.unparse(node)
        for node in ast.walk(guard)
    ), f"{filename} must remove a partial staging file on non-200 response"

@pytest.mark.parametrize("filename", ("acquire_2024_01.py", "acquire_2024_02.py", "acquire_2024_03.py"))
def test_monthly_payload_hdf5_validation_precedes_atomic_promotion(filename):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    acquisition = _acquisition_function(tree)
    calls = [
        node for node in ast.walk(acquisition)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "validate_hdf5_payload"
    ]
    promotions = [
        node for node in ast.walk(acquisition)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "promote_file_no_overwrite"
    ]
    staged_calls = [
        node for node in calls
        if node.args and "part_path" in ast.unparse(node.args[0])
    ]
    assert staged_calls, f"{filename} must validate the staged .part payload"
    assert promotions, f"{filename} must retain atomic no-overwrite promotion"
    assert min(node.lineno for node in staged_calls) < min(node.lineno for node in promotions)


@pytest.mark.parametrize("filename", ("acquire_2024_01.py", "acquire_2024_02.py", "acquire_2024_03.py"))
def test_monthly_hdf5_validator_rejects_corrupt_missing_and_wrong_shape_payloads(
    filename, tmp_path
):
    import h5py

    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    helper = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "validate_hdf5_payload"
    )
    required = [
        "AllAngle_Composite_Snow_Free",
        "AllAngle_Composite_Snow_Covered",
        "AllAngle_Composite_Snow_Free_Quality",
        "AllAngle_Composite_Snow_Free_Num",
        "Land_Water_Mask",
    ]
    namespace = {"h5py": h5py, "REQUIRED_DATASETS": required}
    exec(
        compile(ast.fix_missing_locations(ast.Module(body=[helper], type_ignores=[])),
                "<hdf5-payload-validator>", "exec"),
        namespace,
    )

    valid = tmp_path / "valid.h5"
    with h5py.File(valid, "w") as hf:
        group = hf.create_group("HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields")
        for name in required:
            group.create_dataset(name, shape=(2400, 2400), dtype="u1", chunks=(100, 100))
    assert namespace["validate_hdf5_payload"](valid) is True

    missing = tmp_path / "missing_dataset.h5"
    with h5py.File(missing, "w") as hf:
        group = hf.create_group("HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields")
        for name in required[:-1]:
            group.create_dataset(name, shape=(2400, 2400), dtype="u1", chunks=(100, 100))
    with pytest.raises(ValueError, match="missing required dataset"):
        namespace["validate_hdf5_payload"](missing)

    wrong_shape = tmp_path / "wrong_shape.h5"
    with h5py.File(wrong_shape, "w") as hf:
        group = hf.create_group("HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields")
        for index, name in enumerate(required):
            shape = (2399, 2400) if index == 0 else (2400, 2400)
            group.create_dataset(name, shape=shape, dtype="u1", chunks=(100, 100))
    with pytest.raises(ValueError, match=r"expected \(2400, 2400\)"):
        namespace["validate_hdf5_payload"](wrong_shape)

    corrupt = tmp_path / "corrupt.h5"
    corrupt.write_bytes(b"not-an-hdf5-container")
    with pytest.raises(OSError):
        namespace["validate_hdf5_payload"](corrupt)



def test_january_download_exception_removes_partial_staging_file():
    source = (ROOT / "scripts" / "acquire_2024_01.py").read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main")
    handlers = [node for node in ast.walk(main) if isinstance(node, ast.ExceptHandler)]
    cleanup_handlers = [
        node for node in handlers
        if any(
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and call.func.attr == "remove"
            and "part_path" in ast.unparse(call)
            for call in ast.walk(node)
        )
    ]
    assert cleanup_handlers, "January must remove incomplete .part files after transfer exceptions"

@pytest.mark.parametrize("filename", ("acquire_2024_01.py", "acquire_2024_02.py", "acquire_2024_03.py"))
def test_monthly_hdf5_validator_reads_all_chunks_and_detects_chunk_corruption(
    filename, tmp_path
):
    import h5py
    import numpy as np

    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    helper = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "validate_hdf5_payload"
    )
    required = [
        "AllAngle_Composite_Snow_Free",
        "AllAngle_Composite_Snow_Covered",
        "AllAngle_Composite_Snow_Free_Quality",
        "AllAngle_Composite_Snow_Free_Num",
        "Land_Water_Mask",
    ]
    namespace = {"h5py": h5py, "REQUIRED_DATASETS": required}
    exec(
        compile(ast.fix_missing_locations(ast.Module(body=[helper], type_ignores=[])),
                "<hdf5-chunk-validator>", "exec"),
        namespace,
    )
    corrupted = tmp_path / "corrupt_chunk.h5"
    with h5py.File(corrupted, "w") as hf:
        group = hf.create_group("HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields")
        for index, name in enumerate(required):
            dataset = group.create_dataset(
                name, shape=(2400, 2400), dtype="u1", chunks=(100, 100),
                compression="gzip", fletcher32=True,
            )
            if index == 0:
                dataset[:100, :100] = np.arange(10000, dtype="u1").reshape(100, 100)
    with h5py.File(corrupted, "r") as hf:
        dataset = hf["HDFEOS"]["GRIDS"]["VIIRS_Grid_DNB_2d"]["Data Fields"][required[0]]
        chunk = dataset.id.get_chunk_info(0)
        byte_offset = int(chunk.byte_offset)
        byte_size = int(chunk.size)
    assert byte_size > 0
    with corrupted.open("r+b") as stream:
        stream.seek(byte_offset + byte_size // 2)
        original = stream.read(1)
        stream.seek(byte_offset + byte_size // 2)
        stream.write(bytes([original[0] ^ 0x01]))
    with pytest.raises(OSError):
        namespace["validate_hdf5_payload"](corrupted)

@pytest.mark.parametrize("filename", ("acquire_2024_01.py", "acquire_2024_02.py", "acquire_2024_03.py"))
def test_content_length_header_is_validated_for_jan_feb_mar(filename):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    helper = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "parse_content_length"
    )
    namespace = {}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[helper], type_ignores=[])),
                 "<content-length-validator>", "exec"), namespace)
    parse = namespace["parse_content_length"]
    assert parse({}) is None
    assert parse({"Content-Length": "0"}) == 0
    assert parse({"Content-Length": "001024"}) == 1024
    for invalid in ("", " ", "-1", "+1", "1.5", "1x", "???"):
        with pytest.raises(ValueError):
            parse({"Content-Length": invalid})
    if filename == "acquire_2024_01.py":
        assert "elif resp.status_code == 200:" in source
        assert "elif resp.status_code in (200, 206):" not in source

@pytest.mark.parametrize("filename", ("acquire_2024_01.py", "acquire_2024_02.py", "acquire_2024_03.py"))
def test_http_response_is_closed_in_finally_even_when_transfer_raises(filename):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    transfer_tries = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Try)
        and any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == "get" for n in ast.walk(node))
        and any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == "iter_content" for n in ast.walk(node))
    ]
    assert len(transfer_tries) == 1
    finalbody = transfer_tries[0].finalbody
    assert finalbody, "HTTP response cleanup must be in a finally block"
    close_calls = [
        n for n in ast.walk(ast.Module(body=finalbody, type_ignores=[]))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and n.func.attr == "close"
    ]
    assert close_calls, "response.close() must run from finally"
    assert "resp = None" in source
    assert "session.close()" in source

@pytest.mark.parametrize("filename", ("acquire_2024_01.py", "acquire_2024_02.py", "acquire_2024_03.py"))
def test_staged_download_is_flushed_and_fsynced_before_validation_and_promotion(filename):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    stream_contexts = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.With)
        and any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == "iter_content" for n in ast.walk(node))
    ]
    assert len(stream_contexts) == 1
    body = stream_contexts[0].body
    flush_positions = [i for i,n in enumerate(body) if isinstance(n, ast.Expr)
        and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute)
        and n.value.func.attr == "flush"]
    fsync_positions = [i for i,n in enumerate(body) if isinstance(n, ast.Expr)
        and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute)
        and n.value.func.attr == "fsync"]
    assert flush_positions and fsync_positions
    loop_positions = [i for i,n in enumerate(body) if isinstance(n, ast.For)
        and any(isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute)
                and x.func.attr == "iter_content" for x in ast.walk(n))]
    assert loop_positions and loop_positions[0] < flush_positions[0] < fsync_positions[0]
    assert "os.fsync(f.fileno())" in source



def test_atomic_promotion_creates_destination_and_removes_staging(tmp_path):
    part = tmp_path / "payload.h5.part"
    dest = tmp_path / "payload.h5"
    part.write_bytes(b"validated-payload")
    promote_file_no_overwrite(part, dest)
    assert dest.read_bytes() == b"validated-payload"
    assert not part.exists()


def test_atomic_promotion_refuses_existing_destination_without_mutation(tmp_path):
    part = tmp_path / "payload.h5.part"
    dest = tmp_path / "payload.h5"
    part.write_bytes(b"staged")
    dest.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        promote_file_no_overwrite(part, dest)
    assert part.read_bytes() == b"staged"
    assert dest.read_bytes() == b"existing"


def test_interrupted_hardlink_promotion_is_recovered_only_for_same_file(tmp_path, monkeypatch):
    part = tmp_path / "payload.h5.part"
    dest = tmp_path / "payload.h5"
    part.write_bytes(b"durable-payload")
    original_unlink = Path.unlink
    def fail_staging_unlink(self, *args, **kwargs):
        if self == part:
            raise PermissionError("simulated staging unlink interruption")
        return original_unlink(self, *args, **kwargs)
    monkeypatch.setattr(Path, "unlink", fail_staging_unlink)
    promote_file_no_overwrite(part, dest)
    assert part.exists() and dest.exists()
    assert os.path.samefile(part, dest)
    monkeypatch.setattr(Path, "unlink", original_unlink)
    assert recover_interrupted_promotion(part, dest) is True
    assert dest.read_bytes() == b"durable-payload"
    assert not part.exists()


def test_recovery_preserves_different_staging_and_destination_files(tmp_path):
    part = tmp_path / "payload.h5.part"
    dest = tmp_path / "payload.h5"
    part.write_bytes(b"unverified-stage")
    dest.write_bytes(b"different-final")
    assert recover_interrupted_promotion(part, dest) is False
    assert part.read_bytes() == b"unverified-stage"
    assert dest.read_bytes() == b"different-final"


def test_recovery_does_not_remove_staging_without_destination(tmp_path):
    part = tmp_path / "payload.h5.part"
    dest = tmp_path / "payload.h5"
    part.write_bytes(b"stage-only")
    assert recover_interrupted_promotion(part, dest) is False
    assert part.read_bytes() == b"stage-only"

@pytest.mark.parametrize(
    "rows, expected",
    [
        ([{"tile": "h21v05", "acquisition_status": "DOWNLOADED_AND_VERIFIED"}, {"tile": "h22v05", "acquisition_status": "EXISTING_VERIFIED"}], True),
        ([{"tile": "h21v05", "acquisition_status": "DOWNLOADED_AND_VERIFIED"}, {"tile": "h22v05", "acquisition_status": "FAILED_HTTP_403"}], False),
        ([{"tile": "h21v05", "acquisition_status": "DOWNLOADED_AND_VERIFIED"}], False),
        ([{"tile": "h21v05", "acquisition_status": "DOWNLOADED_AND_VERIFIED"}, {"tile": "h21v05", "acquisition_status": "EXISTING_VERIFIED"}, {"tile": "h22v05", "acquisition_status": "DOWNLOADED_AND_VERIFIED"}], False),
        ([{"tile": "h21v05", "acquisition_status": "DOWNLOADED_AND_VERIFIED"}, {"tile": "h22v05", "acquisition_status": "FAILED_EXCEPTION"}], False),
        ([{"tile": "h21v05", "acquisition_status": "DOWNLOADED_AND_VERIFIED"}, {"tile": "h22v05", "acquisition_status": "FAILED_SIZE_MISMATCH"}], False),
    ],
)
def test_all_targets_verified_requires_one_success_row_per_tile(rows, expected):
    assert all_targets_verified(
        ("h21v05", "h22v05"),
        rows,
        {"DOWNLOADED_AND_VERIFIED", "EXISTING_VERIFIED"},
    ) is expected


def test_january_final_status_uses_all_target_verification_gate():
    source = (ROOT / "scripts" / "acquire_2024_01.py").read_text(encoding="utf-8")
    assert "targets_verified = all_targets_verified(" in source
    assert '"ACQUIRED_AND_VERIFIED"' in source
    assert 'if targets_verified and not auth_blocker_detected' in source
    assert 'final_status = "FAILED" if auth_blocker_detected else "ACQUIRED_AND_VERIFIED"' not in source

def test_atomic_write_text_replaces_only_after_complete_staged_write(tmp_path):
    destination = tmp_path / "deliverable.json"
    destination.write_text("previous-valid-content", encoding="utf-8")
    atomic_write_text(destination, '{"status":"complete"}\n')
    assert destination.read_text(encoding="utf-8") == '{"status":"complete"}\n'
    assert list(tmp_path.glob(".deliverable.json.*.part")) == []


def test_atomic_write_text_preserves_previous_file_when_replace_fails(tmp_path, monkeypatch):
    destination = tmp_path / "deliverable.json"
    destination.write_text("previous-valid-content", encoding="utf-8")

    def fail_replace(source, target):
        raise OSError("injected atomic replace failure")

    monkeypatch.setattr("scripts.safe_acquisition_io.os.replace", fail_replace)
    with pytest.raises(OSError, match="injected atomic replace failure"):
        atomic_write_text(destination, '{"status":"new"}\n')

    assert destination.read_text(encoding="utf-8") == "previous-valid-content"
    assert list(tmp_path.glob(".deliverable.json.*.part")) == []


def test_acquisition_deliverables_use_atomic_writer():
    for script_name in ("acquire_2024_01.py", "acquire_2024_02.py", "acquire_2024_03.py"):
        source = (ROOT / "scripts" / script_name).read_text(encoding="utf-8")
        assert "atomic_write_text(" in source
        assert "json.dump(summary_data" not in source

def test_january_execution_log_is_staged_fsynced_then_promoted():
    source = (ROOT / "scripts" / "acquire_2024_01.py").read_text(encoding="utf-8")
    assert 'log_file = open(log_stage_path, "x", encoding="utf-8")' in source
    assert 'os.fsync(log_file.fileno())' in source
    assert 'promote_file_no_overwrite(Path(log_stage_path), Path(log_path))' in source

def test_all_acquisition_csv_deliverables_are_published_atomically():
    import ast

    for script_name in ("acquire_2024_01.py", "acquire_2024_02.py", "acquire_2024_03.py"):
        source = (ROOT / "scripts" / script_name).read_text(encoding="utf-8")
        tree = ast.parse(source)
        parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
        csv_calls = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "to_csv"
        ]
        assert csv_calls, script_name
        for call in csv_calls:
            parent = parents.get(call)
            assert (
                isinstance(parent, ast.Call)
                and isinstance(parent.func, ast.Name)
                and parent.func.id == "atomic_write_text"
            ), f"Non-atomic CSV output in {script_name} at line {call.lineno}"


def test_acquisition_output_directories_fail_closed_when_prior_run_artifacts_exist():
    january = (ROOT / "scripts" / "acquire_2024_01.py").read_text(encoding="utf-8")
    february = (ROOT / "scripts" / "acquire_2024_02.py").read_text(encoding="utf-8")
    march = (ROOT / "scripts" / "acquire_2024_03.py").read_text(encoding="utf-8")
    assert "os.makedirs(TARGET_DIR, exist_ok=False)" in january
    assert "if existing_items:" in february and "Overwrite prohibited." in february
    assert "Phase 4AA output directory already exists" in march



def test_hdf5_metadata_gate_requires_exact_tile_dataset_coverage():
    tiles = ("h21v05", "h22v05")
    datasets = ("radiance", "quality")
    rows = [
        {"tile": tile, "dataset_name": dataset, "shape": "[2400, 2400]", "status": "VALID"}
        for tile in tiles for dataset in datasets
    ]
    assert validate_hdf5_metadata_rows(rows, tiles, datasets)
    assert not validate_hdf5_metadata_rows(rows[:-1], tiles, datasets)
    assert not validate_hdf5_metadata_rows(rows + [rows[0]], tiles, datasets)
    assert not validate_hdf5_metadata_rows(rows + [{**rows[0], "tile": "unexpected"}], tiles, datasets)
    assert not validate_hdf5_metadata_rows([{**row, "status": "INVALID"} if i == 0 else row for i, row in enumerate(rows)], tiles, datasets)
    assert not validate_hdf5_metadata_rows([{**row, "shape": "[1, 1]"} if i == 0 else row for i, row in enumerate(rows)], tiles, datasets)


def test_integrity_gate_requires_complete_all_passing_rows():
    rows = [
        {"status": "PASS"},
        {"status": "PASS_FORENSICALLY_VERIFIED"},
        {"status": "PASS_NEWLY_ACQUIRED"},
    ]
    assert validate_integrity_rows(rows, 3)
    assert not validate_integrity_rows(rows[:-1], 3)
    assert not validate_integrity_rows(rows + [{"status": "PASS"}], 3)
    assert not validate_integrity_rows(rows[:-1] + [{"status": "FAIL_MISMATCH"}], 3)
    assert not validate_integrity_rows([], 0)


@pytest.mark.parametrize("filename,metadata_gate,integrity_gate", [
    ("acquire_2024_02.py", "validate_hdf5_metadata_rows", "validate_integrity_rows"),
    ("acquire_2024_03.py", "validate_hdf5_metadata_rows", "validate_integrity_rows"),
])
def test_february_and_march_status_gate_calls_evidence_validators(filename, metadata_gate, integrity_gate):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    names = {node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert metadata_gate in names
    assert integrity_gate in names


def test_optional_content_length_preserves_absence_without_fabricating_bytes():
    assert parse_optional_content_length(None) is None
    assert parse_optional_content_length("") is None
    assert parse_optional_content_length("  ") is None
    assert parse_optional_content_length("123") == 123
    assert parse_optional_content_length(123) == 123


@pytest.mark.parametrize("value", ["0", "-1", "+5", "1.5", "12 bytes", "??"])
def test_optional_content_length_rejects_non_positive_or_non_ascii_values(value):
    with pytest.raises(ValueError):
        parse_optional_content_length(value)


@pytest.mark.parametrize("filename", [
    "acquire_2024_05_4cg.py", "acquire_2024_06_4cj.py",
    "acquire_2024_07_4cm.py", "acquire_2024_08_4cp.py",
    "acquire_2024_09_4cs.py", "acquire_2024_10_4cv.py",
    "acquire_2024_11_4cy.py", "acquire_2024_12_4db.py",
    "acquire_2025_01_4de.py",
])
def test_acquisition_records_never_fabricate_missing_content_length(filename):
    source = (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    assert "parse_optional_content_length" in source
    assert "else actual_sz" not in source
    assert "else bytes_received" not in source
    assert not any(
        isinstance(node, ast.IfExp)
        and isinstance(node.test, ast.Name)
        and node.test.id in {"content_length", "content_length_int"}
        and isinstance(node.orelse, ast.Name)
        and node.orelse.id in {"actual_sz", "bytes_received"}
        for node in ast.walk(tree)
    )


def test_cmr_mib_size_conversion_preserves_decimal_precision():
    from decimal import Decimal, ROUND_HALF_UP

    exact = cmr_size_to_decimal_bytes("114.790748596191")
    assert str(exact) == "120366823.999999574016"
    assert int(exact) == 120366823
    assert int(exact.to_integral_value(rounding=ROUND_HALF_UP)) == 120366824
    assert cmr_size_to_decimal_bytes("128.6902") == Decimal("134941455.1552")
    for invalid in (None, "", "nan", "inf", "-1", "bad"):
        with pytest.raises(ValueError):
            cmr_size_to_decimal_bytes(invalid)


def test_august_acquisition_report_uses_cmr_derived_size_not_prompt_constants():
    source = (ROOT / "scripts" / "acquire_2024_08_4cp.py").read_text(encoding="utf-8-sig")
    assert "PHASE_4CO_SOURCE_METADATA" in source
    assert "load_cmr_estimated_bytes()" in source
    assert '"estimated_bytes"' in source
    assert '"cmr_estimated_bytes"' in source
    assert "CMR-Derived Estimate Bytes" in source
    assert "112,239,949" not in source
    assert "134,939,969" not in source
    assert "Catalogue Bytes" not in source


def test_september_cmr_math_uses_decimal_conversion_not_stale_float_claim():
    source = (ROOT / "scripts" / "audit_2024_09_4cs1.py").read_text(encoding="utf-8-sig")
    assert "cmr_size_to_decimal_bytes(cmr_mb_string)" in source
    assert "bytes_from_cmr_string_decimal" in source
    assert "120,366,823.14999998" not in source
    assert "0.85 bytes" not in source


def test_august_cmr_estimate_loader_uses_archived_exact_metadata(tmp_path):
    import json
    from scripts.acquire_2024_08_4cp import load_cmr_estimated_bytes, TARGET_GRANULES

    metadata = {
        "cmr_catalogue_records": {
            tile: {
                "cmr_concept_id": target["cmr_granule_id"],
                "granule_filename": target["filename"],
                "estimated_bytes": expected,
            }
            for tile, target, expected in (
                ("h21v05", TARGET_GRANULES["h21v05"], 112239211),
                ("h22v05", TARGET_GRANULES["h22v05"], 134941437),
            )
        }
    }
    path = tmp_path / "cmr.json"
    path.write_text(json.dumps(metadata), encoding="utf-8")
    assert load_cmr_estimated_bytes(path) == {
        "h21v05": 112239211,
        "h22v05": 134941437,
    }
    metadata["cmr_catalogue_records"]["h22v05"]["cmr_concept_id"] = "wrong"
    path.write_text(json.dumps(metadata), encoding="utf-8")
    with pytest.raises(ValueError, match="concept ID mismatch"):
        load_cmr_estimated_bytes(path)


def test_april_existing_files_are_not_reported_as_new_http_downloads():
    from scripts.acquire_2024_04_4cd import summarize_acquisition_evidence

    existing = {
        "transfer_attempted": False,
        "http_status": None,
        "content_length_bytes": None,
        "bytes_streamed": None,
        "actual_size_bytes": 103786615,
        "acquisition_status": "EXISTING_FILE_VERIFIED",
    }
    summary = summarize_acquisition_evidence([existing, dict(existing)])
    assert summary["final_status"] == "EXISTING_FILES_VERIFIED"
    assert summary["downloaded_file_count"] == 0
    assert summary["content_length_verified_count"] == 0
    assert "no HTTP request" in summary["transfer_summary"]
    assert "no Content-Length evidence" in summary["content_length_summary"]


def test_april_download_without_content_length_is_not_promoted_to_full_transfer_pass():
    from scripts.acquire_2024_04_4cd import summarize_acquisition_evidence

    downloaded = {
        "transfer_attempted": True,
        "http_status": 200,
        "content_length_bytes": None,
        "bytes_streamed": 1000,
        "actual_size_bytes": 1000,
        "acquisition_status": "DOWNLOADED_WITHOUT_CONTENT_LENGTH_VERIFIED",
    }
    summary = summarize_acquisition_evidence([downloaded])
    assert summary["final_status"] == "ACQUIRED_WITH_TRANSFER_EVIDENCE_LIMITATION"
    assert summary["content_length_verified_count"] == 0


def test_june_cmr_snapshot_disagreement_is_separate_from_transport_integrity():
    from scripts.audit_2024_06_4cj1 import reconcile_june_cmr_snapshots

    h21 = reconcile_june_cmr_snapshots(78575780, 78575910, 78575780, 78575780)
    assert h21["cmr_snapshot_difference_bytes"] == 130
    assert h21["phase_4ci_estimate_to_disk_delta_bytes"] == 0
    assert h21["phase_4cj_estimate_to_disk_delta_bytes"] == -130
    assert h21["transport_exact_match"] is True
    assert h21["status"] == "TRANSPORT_PASS_CMR_SNAPSHOT_DISAGREEMENT"

    h22 = reconcile_june_cmr_snapshots(88881024, 88881960, 88881025, 88881025)
    assert h22["cmr_snapshot_difference_bytes"] == 936
    assert h22["phase_4ci_estimate_to_disk_delta_bytes"] == 1
    assert h22["phase_4cj_estimate_to_disk_delta_bytes"] == -935
    assert h22["transport_exact_match"] is True


def test_july_cmr_reconciliation_uses_concept_id_and_exact_estimated_bytes():
    from scripts.audit_2024_07_4cm1 import reconcile_july_cmr_record

    spec = {
        "tile": "h21v05",
        "filename": "VNP46A3.A2024183.h21v05.002.h5",
        "cmr_concept_id": "G3988061913-LAADS",
        "catalogue_nominal_mb": 76.97,
        "recorded_sha256": "a" * 64,
    }
    cmr_info = {
        "cmr_concept_id": "G3988061913-LAADS",
        "catalogue_size_mb": 76.9654,
        "estimated_bytes": 80704109,
    }
    result = reconcile_july_cmr_record(spec, cmr_info, 80704109, "a" * 64)
    assert result["cmr_concept_id_matches_4cl"] is True
    assert result["cmr_estimated_bytes_matches_actual"] is True
    assert result["byte_difference"] == 0
    assert result["derived_bytes_from_rounded_mb_display"] == 80704071
    assert result["rounded_display_reconstruction_delta_bytes"] == 38
    assert result["cmr_reconciliation_status"] == "PASS"


def test_april_and_july_generators_do_not_claim_unsupported_exact_transfer_or_cmr_math():
    april = (ROOT / "scripts" / "acquire_2024_04_4cd.py").read_text(encoding="utf-8-sig")
    july = (ROOT / "scripts" / "audit_2024_07_4cm1.py").read_text(encoding="utf-8-sig")
    assert '"transfer_attempted": False' in april
    assert '"http_status": None' in april
    assert '"content_length_bytes": None' in april
    assert 'cmr_info.get("cmr_concept_id")' in july
    assert 'cmr_info.get("cmr_granule_id")' not in july
    assert "cmr_estimated_bytes" in july
    assert "rounded_display_reconstruction_delta_bytes" in july

@pytest.mark.parametrize(
    "module_name",
    (
        "scripts.acquire_vnp02dnb_l1b_event_inputs",
        "scripts.acquire_vnp46a1_a2_event_samples",
    ),
)
def test_event_acquisition_refuses_existing_report_before_token_or_network(
    module_name, tmp_path, monkeypatch
):
    module = importlib.import_module(module_name)
    report = tmp_path / "acquisition_report.json"
    original = b'{"preserve":"existing acquisition evidence"}'
    report.write_bytes(original)

    monkeypatch.setattr(module, "OUT", tmp_path)
    monkeypatch.setattr(module, "REPORT", report)
    monkeypatch.setattr(
        module,
        "load_token",
        lambda: pytest.fail("token loading must not occur when report already exists"),
    )
    with pytest.raises(
        FileExistsError, match="Refusing to overwrite existing acquisition report"
    ):
        module.main()

    assert report.read_bytes() == original

