import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)


def audit():
    return json.loads(
        (
            EVIDENCE / "noaa20_strict_qa0_common_lwm_interior_radiance_audit.json"
        ).read_text(encoding="utf-8")
    )


def test_strict_audit_covers_all_58_tile_month_subsets():
    result = audit()
    assert result["source_integrity"]["verified_noaa20_subset_records"] == 58
    assert result["scope"]["tile_month_pairs"] == 58
    assert result["counts"]["pixel_months"] == 66_816_000


def test_strict_population_is_nested_in_qa0_same_lwm_baseline():
    result = audit()
    counts = result["counts"]
    assert (
        counts["strict_interior_pairs"] + counts["edge_excluded_from_qa0_same_lwm"]
        == counts["qa0_same_lwm"]
    )
    assert counts["strict_interior_pairs"] < counts["qa0_same_lwm"]
    assert counts["qa0_same_lwm"] <= counts["qa0_both"]


def test_strict_population_requires_same_valid_mask_and_qa0():
    result = audit()
    assert result["filters"]["quality"] == "QA flag exactly 0 on both platforms"
    assert "exactly equal" in result["filters"]["land_water"]
    assert result["scope"]["coastal_class_5_separate"] is True
    assert set(result["by_common_land_water_class"]) == {"0", "1", "2", "3", "5"}


def test_boundary_exclusion_reduces_but_does_not_remove_negative_radiance_bias():
    result = audit()
    baseline = result["baseline_qa0_same_lwm"]["bias_noaa20_minus_snpp"]
    strict = result["strict_interior_qa0_same_lwm"]["bias_noaa20_minus_snpp"]
    assert baseline < 0
    assert strict < 0
    assert abs(strict) < abs(baseline)
    assert result["production_outputs_modified"] is False
    assert result["raw_inputs_modified"] is False
    assert (
        result["platform_gate"]
        == "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION"
    )


def test_class_5_is_retained_as_a_separate_strict_stratum():
    result = audit()
    coastal = result["by_common_land_water_class"]["5"]["qa0_same_lwm_interior_only"]
    assert coastal["n"] > 0
    assert coastal["bias_noaa20_minus_snpp"] < 0
