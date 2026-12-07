import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)
RESULT = EVIDENCE / "noaa20_syria_monthly_subset_independent_audit.json"


def load_result():
    return json.loads(RESULT.read_text(encoding="utf-8"))


def test_full_syria_footprint_has_58_verified_subsets_and_66_816m_pixel_months():
    result = load_result()
    coverage = result["coverage"]
    assert coverage["verified_subset_files"] == coverage["expected_subset_files"] == 58
    assert coverage["months"] == 29
    assert coverage["tile_month_pairs"] == 58
    assert coverage["total_pixel_months"] == 66_816_000
    assert coverage["valid_radiance_pairs"] == 66_786_526


def test_pooled_full_series_radiance_statistics_are_pixel_weighted():
    result = load_result()["pooled_all_valid_radiance"]
    assert result["n"] == 66_786_526
    assert 0.88 < result["pearson_r"] < 0.90
    assert -0.15 < result["bias_noaa20_minus_snpp"] < -0.12
    assert 0.23 < result["mae"] < 0.26
    assert result["noaa20_mean"] < result["snpp_mean"]


def test_qa0_metrics_are_separate_and_retain_systematic_platform_bias():
    result = load_result()
    qa0 = result["pooled_qa0_radiance"]
    assert qa0["n"] == 66_542_007
    assert 0.89 < qa0["pearson_r"] < 0.90
    assert qa0["bias_noaa20_minus_snpp"] < -0.13
    assert result["pooled_spearman_r_systematic_sample"]["sample_n"] > 1_000_000


def test_platform_codes_and_all_58_npz_hashes_are_verified():
    result = load_result()
    assert result["all_58_subset_hashes_verified"] is True
    assert result["platform_codes_valid"] is True
    assert result["platform_code_counts"]["noaa20"] == {"1": 66_816_000}
    assert result["platform_code_counts"]["snpp"] == {"0": 66_816_000}


def test_land_water_classes_remain_separate_including_coastal_class_five():
    result = load_result()
    classes = result["by_noaa20_land_water_class"]
    assert set(classes) == {"0", "1", "2", "3", "5"}
    assert classes["5"]["n"] == 600_615
    assert classes["5"]["mae"] > classes["1"]["mae"]
    assert (
        result["scientific_gate"]
        == "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION"
    )


def test_monthly_tile_table_contains_all_58_month_tile_rows():
    path = EVIDENCE / "noaa20_snpp_29_month_tile_comparison.csv"
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 58
    assert len({(row["month"], row["tile"]) for row in rows}) == 58


def test_monthly_bias_is_not_a_constant_scale_offset():
    months = load_result()["by_month_pooled"]
    assert months["2024-06"]["bias_noaa20_minus_snpp"] > 0
    assert months["2023-11"]["bias_noaa20_minus_snpp"] < -0.40
    assert months["2024-06"]["pearson_r"] < 0.90
