import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = (
    "spatial_pilot_2025_01.py",
    "spatial_pilot_2025_02.py",
    "spatial_pilot_2025_03.py",
    "spatial_pilot_2025_05.py",
)


def load_script(filename):
    path = ROOT / "scripts" / filename
    spec = importlib.util.spec_from_file_location(
        f"overwrite_guard_{filename.replace('.', '_')}", path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("filename", SCRIPTS)
def test_empty_output_directories_are_allowed(filename, tmp_path):
    module = load_script(filename)
    targets = [tmp_path / "spatial", tmp_path / "viirs", tmp_path / "evidence"]
    for target in targets:
        target.mkdir()
    module.preflight_output_directories([str(path) for path in targets])


@pytest.mark.parametrize(
    "filename,log_name",
    [
        ("spatial_pilot_2025_01.py", "phase_4df_execution_log.txt"),
        ("spatial_pilot_2025_02.py", "phase_4di_execution_log.txt"),
        ("spatial_pilot_2025_03.py", "phase_4dl_execution_log.txt"),
        ("spatial_pilot_2025_05.py", "phase_4dr_execution_log.txt"),
    ],
)
def test_existing_execution_log_alone_blocks_reuse(filename, log_name, tmp_path):
    module = load_script(filename)
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    log = evidence / log_name
    log.write_text("protected historical log\n", encoding="utf-8")
    before = log.read_bytes()
    with pytest.raises(SystemExit, match="Overwrite prohibited"):
        module.preflight_output_directories([str(evidence)])
    assert log.read_bytes() == before


@pytest.mark.parametrize("filename", SCRIPTS)
def test_existing_non_directory_output_path_is_rejected(filename, tmp_path):
    module = load_script(filename)
    target = tmp_path / "not_a_directory"
    target.write_text("protected", encoding="utf-8")
    with pytest.raises(SystemExit, match="not a directory"):
        module.preflight_output_directories([str(target)])
