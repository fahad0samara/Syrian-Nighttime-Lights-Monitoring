import importlib.util
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts/acquire_aeronet_sda20_all_points_regional_2025_04_05_20261206.py"
)
SPEC = importlib.util.spec_from_file_location(
    "aeronet_sda20_all_points_acquisition", SCRIPT
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_request_is_one_consolidated_all_points_level2_request():
    assert MODULE.REQUEST_PARAMS["AVG"] == 10
    assert MODULE.REQUEST_PARAMS["SDA20"] == 1
    assert "site" not in MODULE.REQUEST_PARAMS
    assert MODULE.REQUEST_PARAMS["year"] == MODULE.REQUEST_PARAMS["year2"] == 2025
    assert MODULE.REQUEST_PARAMS["month"] == 4 and MODULE.REQUEST_PARAMS["month2"] == 5


def test_existing_output_blocks_before_network_request(monkeypatch, tmp_path):
    output = tmp_path / "existing"
    output.mkdir()
    (output / MODULE.OUTPUT_NAMES[0]).write_text("sentinel", encoding="utf-8")

    def fail_if_called(*args, **kwargs):
        raise AssertionError("network request must not run when output exists")

    try:
        MODULE.acquire(output_dir=output, request_get=fail_if_called)
    except FileExistsError:
        pass
    else:
        raise AssertionError("existing raw output must block acquisition")
    assert (output / MODULE.OUTPUT_NAMES[0]).read_text(encoding="utf-8") == "sentinel"
