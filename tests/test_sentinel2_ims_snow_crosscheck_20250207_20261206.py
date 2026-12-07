import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SCRIPT = ROOT / "scripts/audit_sentinel2_ims_snow_crosscheck_20250207_20261206.py"
SPEC = importlib.util.spec_from_file_location("s2_ims_20250207", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_temporal_offset_is_utc_hours_after_ims_valid_midnight():
    assert (
        MODULE.temporal_offset_hours("2025-02-08T08:21:41.025000Z", "2025-02-08")
        == 8.361395833333333
    )


def test_governorate_aggregation_uses_pixel_weighted_denominators():
    rows = [
        {
            "governorate": "A",
            "valid_land_pixels": 100,
            "scl_snow_ice_pixels": 80,
            "scl11_and_ndsi_ge_0_4_pixels": 60,
        },
        {
            "governorate": "A",
            "valid_land_pixels": 300,
            "scl_snow_ice_pixels": 120,
            "scl11_and_ndsi_ge_0_4_pixels": 90,
        },
        {
            "governorate": "B",
            "valid_land_pixels": 0,
            "scl_snow_ice_pixels": 0,
            "scl11_and_ndsi_ge_0_4_pixels": 0,
        },
    ]
    result = MODULE.summarize_governorates(rows)
    assert result[0]["governorate"] == "A"
    assert result[0]["scl_snow_fraction_valid_land"] == 0.5
    assert result[0]["joint_snow_fraction_valid_land"] == 0.375
    assert result[1]["scl_snow_fraction_valid_land"] is None


def test_2025_sentinel2_scene_corrobates_ims_but_not_viirs_residual_gate():
    import json

    evidence = (
        ROOT
        / "data/readiness/project_closure_2026_11/sentinel2_ims_snow_crosscheck_20250207_20261206/sentinel2_ims_snow_crosscheck_20250207.json"
    )
    audit = json.loads(evidence.read_text(encoding="utf-8"))
    assert audit["ims"]["snow_cells_inside_syria"] == 152
    assert audit["sentinel2_scene"]["ims_snow_cells_in_footprint"] == 101
    assert audit["sentinel2_scene"]["scl_snow_ice_pixels"] == 1871639
    assert audit["sentinel2_scene"]["scl11_and_ndsi_ge_0_4_pixels"] == 1478433
    assert (
        audit["gates"]["viirs_snow_residual_validation"]
        == "OPEN_NOT_DIRECTLY_VALIDATED"
    )
    assert audit["preservation"]["production_outputs_modified"] is False
