import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "spatial_pilot_2025_04.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "spatial_pilot_2025_04_review", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_preflight_refuses_to_truncate_existing_execution_log(tmp_path):
    module = load_module()
    output = tmp_path / "evidence"
    output.mkdir()
    log = output / "phase_4do_execution_log.txt"
    log.write_text("accepted evidence - preserve", encoding="utf-8")
    with pytest.raises(SystemExit, match="Overwrite prohibited"):
        module.preflight_output_directories([str(output)])
    assert log.read_text(encoding="utf-8") == "accepted evidence - preserve"


def test_preflight_refuses_any_existing_file_or_subdirectory(tmp_path):
    module = load_module()
    file_dir = tmp_path / "with_file"
    file_dir.mkdir()
    (file_dir / "existing.csv").write_text("x", encoding="utf-8")
    sub_dir = tmp_path / "with_subdir"
    sub_dir.mkdir()
    (sub_dir / "nested").mkdir()
    for output in (file_dir, sub_dir):
        with pytest.raises(SystemExit, match="Overwrite prohibited"):
            module.preflight_output_directories([str(output)])


def test_preflight_allows_missing_or_empty_output_directories(tmp_path):
    module = load_module()
    missing = tmp_path / "missing"
    empty = tmp_path / "empty"
    empty.mkdir()
    module.preflight_output_directories([str(missing), str(empty)])


def test_phase4do_method_and_class5_labels_match_verified_semantics():
    content = SCRIPT.read_text(encoding="utf-8")
    assert "lwm_class5_coastal_confirmed_reported_separately" in content
    assert "Class 5 is labeled Coastal" in content
    assert "| Confirmed label; separate total |" in content
    assert "geodesic_rasterize_numpy_linear_type7" not in content
    assert "projected_planar_area_epsg32637_rasterize_numpy_linear_type7" in content
    assert "Full geodesic area aggregation" not in content
    assert "area after projection to EPSG:32637" in content
