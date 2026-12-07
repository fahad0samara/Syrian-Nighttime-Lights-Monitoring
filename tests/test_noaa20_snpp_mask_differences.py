import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)
RESULT = EVIDENCE / "noaa20_snpp_quality_landwater_confusion_audit.json"


def load_result():
    return json.loads(RESULT.read_text(encoding="utf-8"))


def test_quality_and_landwater_disagreements_are_quantified():
    result = load_result()
    assert result["total_pixel_months"] == 66_816_000
    assert result["land_water_mismatch_pixels"] == 497_012
    assert result["quality_flag_mismatch_pixels"] == 183_652
    assert 0.007 < result["land_water_mismatch_fraction"] < 0.008
    assert 0.002 < result["quality_flag_mismatch_fraction"] < 0.003


def test_radiance_bias_persists_when_landwater_classes_agree():
    result = load_result()["radiance_by_land_water_agreement"]
    same = result["same_lwm"]
    different = result["different_lwm"]
    assert same["n"] > 66_000_000
    assert same["bias_noaa20_minus_snpp"] < -0.13
    assert different["n"] > 400_000
    assert different["bias_noaa20_minus_snpp"] < -0.15


def test_qa0_pair_is_distinct_from_nonzero_or_disagreeing_qa_strata():
    result = load_result()["radiance_by_quality_agreement"]
    assert result["both_qa0"]["n"] == 66_542_007
    assert result["same_qa_nonzero"]["pearson_r"] < result["both_qa0"]["pearson_r"]
    assert result["different_qa"]["mae"] > result["both_qa0"]["mae"]


def test_no_production_correction_was_applied():
    assert load_result()["production_outputs_modified"] is False
