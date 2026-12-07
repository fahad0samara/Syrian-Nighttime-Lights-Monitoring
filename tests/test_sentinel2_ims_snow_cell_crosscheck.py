import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/audit_sentinel2_ims_snow_cell_crosscheck_2026_12_06.py"
SPEC = importlib.util.spec_from_file_location(
    "sentinel2_ims_snow_cell_crosscheck", SCRIPT
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/sentinel2_ims_snow_cell_crosscheck_2026_12_06"
)


def load_audit():
    return json.loads(
        (EVIDENCE / "sentinel2_ims_snow_cell_crosscheck_2026_12_06.json").read_text(
            encoding="utf-8-sig"
        )
    )


def test_sentinel2_confirms_selected_february_ims_snow_cells():
    audit = load_audit()
    positive = audit["snow_positive_check"]
    assert audit["ims_snow_cells"]["2024-02-09"]["count"] == 65
    assert positive["cells_covered"] == 36
    assert positive["valid_land_pixels"] == 914961
    assert positive["scl_snow_ice_pixels"] == 701337
    assert positive["joint_scl11_ndsi_ge_0_4_pixels"] == 594531
    assert positive["cloud_shadow_fraction_roi"] < 0.003


def test_may_controls_show_near_zero_or_zero_snow_and_cloudy_control_is_flagged():
    audit = load_audit()
    c24 = audit["controls"]["2024-05-14"]
    c25 = audit["controls"]["2025-05-11"]
    cloudy = audit["controls"]["2025-05-14"]
    assert c24["scl_snow_ice_pixels"] == 350
    assert c24["scl11_and_ndsi_ge_0_4_pixels"] == 92
    assert c25["scl_snow_ice_pixels"] == 0
    assert c25["scl11_and_ndsi_ge_0_4_pixels"] == 0
    assert cloudy["status"] == "SAMPLED"
    assert cloudy["cloud_shadow_fraction_roi"] > 0.4
    assert audit["viirs_snow_residual_gate"] == "OPEN_NOT_DIRECTLY_VALIDATED"


def test_january_ims_snow_event_remains_unverified_due_cloud_or_no_coverage():
    audit = load_audit()
    jan = audit["january_2024_event"]
    assert jan["ims_snow_cells"] == 15
    assert jan["jan04_scene_cell_overlap"] == 0
    assert jan["jan05_scene"]["ims_snow_cells_in_footprint"] == 6
    assert jan["jan05_scene"]["valid_land_pixels"] == 0
    assert jan["jan05_scene"]["cloud_shadow_fraction_roi"] == 1.0


def test_existing_output_directory_blocks_before_network(monkeypatch, tmp_path):
    output = tmp_path / "existing"
    output.mkdir()
    monkeypatch.setattr(MODULE, "OUTPUT", output)

    def fail_if_called(*args, **kwargs):
        raise AssertionError("network must not be used when output already exists")

    monkeypatch.setattr(MODULE.requests, "get", fail_if_called)
    try:
        MODULE.run_analysis()
    except FileExistsError:
        pass
    else:
        raise AssertionError("existing evidence directory must block before network")
