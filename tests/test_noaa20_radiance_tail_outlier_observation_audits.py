import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)


def load(name):
    return json.loads((E / name).read_text(encoding="utf-8"))


def read_csv(name):
    with (E / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_tail_audit_reuses_full_strict_population_and_deterministic_sample():
    x = load("noaa20_strict_radiance_tail_sensitivity.json")
    assert x["population"]["strict_pairs"] == 55_833_873
    assert x["sample"]["sample_pairs"] > 500_000
    assert x["sample"]["seed"] == 20261205
    assert x["source_integrity"]["records"]
    assert len(x["source_integrity"]["records"]) == 58


def test_rmse_is_dominated_by_upper_absolute_difference_tail():
    x = load("noaa20_strict_radiance_tail_sensitivity.json")
    t = x["tail_contributions_exact_full_population"]
    assert t["abs_diff_p99"]["share_of_total_squared_error"] > 0.98
    assert t["abs_diff_p999"]["share_of_total_squared_error"] > 0.95
    assert t["abs_diff_p999"]["share_of_pairs"] < 0.002
    assert x["sample_based_trimmed_metrics"]["0.99"]["sample_rmse"] < 0.5
    assert x["population"]["exact_pooled_metrics"]["bias"] < 0


def test_monthly_anomalies_are_present_and_not_silently_removed():
    x = load("noaa20_strict_radiance_tail_sensitivity.json")
    assert x["by_month"]["2023-11"]["bias"] < -0.4
    assert x["by_month"]["2024-06"]["bias"] > 0
    assert x["interpretation"]["no_correction_applied"] is True
    assert x["interpretation"]["production_outputs_modified"] is False


def test_outlier_localization_contains_top_1000_valid_paired_pixels():
    x = load("noaa20_radiance_outlier_localization.json")
    assert x["strict_population_pairs"] == 55_833_873
    assert x["top_k"] == 1000
    assert len(read_csv("noaa20_top_1000_abs_pair_differences.csv")) == 1000
    assert len(read_csv("noaa20_top_1000_pair_radiance_maxima.csv")) == 1000
    for name in ("top_abs_difference", "top_radiance_maxima"):
        assert len(x[name]) == 20
        assert all(r["noaa20_qa"] == 0 and r["snpp_qa"] == 0 for r in x[name])
        assert all(r["lwm_class"] in (0, 1, 2, 3, 5) for r in x[name])


def test_top_outlier_coordinate_is_grounded_in_geographic_tile_metadata():
    x = load("noaa20_radiance_outlier_localization.json")
    r = next(
        r
        for r in x["top_abs_difference"]
        if r["tile"] == "h22v05" and r["row_in_hdf5"] == 733 and r["col_in_hdf5"] == 511
    )
    # HDF-EOS geographic tile h22v05: UL (40E,40N), 10 degrees / 2400 pixels.
    lon = 40 + (r["col_in_hdf5"] + 0.5) * 10 / 2400
    lat = 40 - (r["row_in_hdf5"] + 0.5) * 10 / 2400
    assert round(lat, 5) == 36.94375
    assert round(lon, 5) == 42.13125
    assert r["abs_difference"] > 4000


def test_observation_count_does_not_explain_pooled_radiance_difference():
    x = load("noaa20_observation_count_sensitivity.json")
    p = x["pooled"]
    assert x["strict_pairs"] == 55_833_873
    assert abs(p["corr_radiance_difference_vs_num_difference"]) < 0.01
    assert p["noaa20_num_mean"] > p["snpp_num_mean"]
    assert all(
        v["noaa20_num_mean"] > 0 and v["snpp_num_mean"] > 0
        for v in x["by_minimum_platform_observation_count"].values()
    )


def test_observation_count_strata_partition_full_strict_population():
    x = load("noaa20_observation_count_sensitivity.json")
    a = x["by_minimum_platform_observation_count"]
    b = x["by_platform_observation_count_difference"]
    assert sum(v["n"] for v in a.values()) == x["strict_pairs"]
    assert sum(v["n"] for v in b.values()) == x["strict_pairs"]
    assert x["interpretation"]["raw_inputs_modified"] is False
    assert (
        x["interpretation"]["platform_gate"]
        == "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION"
    )


def test_outlier_observation_counts_are_not_zero():
    x = load("noaa20_radiance_outlier_localization.json")
    for key in (
        "all",
        "either_gt100",
        "either_gt500",
        "either_gt1000",
        "either_gt3000",
    ):
        v = x["observation_count_diagnostics"][key]
        assert v["noaa20_num_zero"] == 0
        assert v["snpp_num_zero"] == 0


def test_persistent_outlier_site_timeseries_covers_five_hotspots_across_29_months():
    x = load("noaa20_persistent_outlier_site_timeseries.json")
    assert x["selected_sites"] == 16
    assert x["timeseries_rows"] == 464
    assert len(x["site_summaries"]) >= 5
    assert all(v["strict_months"] >= 28 for v in x["site_summaries"][:5])
    assert x["interpretation"]["raw_inputs_modified"] is False


def test_local_neighborhood_aggregation_reduces_selected_hotspot_discrepancy():
    x = load("noaa20_hotspot_neighborhood_conservation.json")
    pooled = x["pooled_neighborhood_comparison"]
    assert x["timeseries_rows"] == 435
    assert pooled["1"]["site_month_windows"] == 145
    assert pooled["3"]["site_month_windows"] == 145
    assert pooled["5"]["site_month_windows"] == 145
    assert (
        pooled["5"]["pooled_relative_sum_bias"]
        < pooled["3"]["pooled_relative_sum_bias"]
        < pooled["1"]["pooled_relative_sum_bias"]
    )
    assert pooled["5"]["pooled_relative_sum_bias"] < 0.10
    assert x["interpretation"]["no_correction_applied"] is True
    assert (
        x["interpretation"]["platform_gate"]
        == "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION"
    )


def test_hotspot_neighborhood_series_keeps_center_and_aggregated_scales_separate():
    x = load("noaa20_hotspot_neighborhood_conservation.json")
    for site in x["site_summaries"]:
        assert site["1x1"]["months_with_valid_pairs"] == 29
        assert site["5x5"]["months_with_valid_pairs"] == 29
        assert site["5x5"]["mean_relative_sum_bias"] is not None


def test_hotspot_centroid_audit_covers_all_five_sites_and_29_months():
    x = load("noaa20_hotspot_radiance_centroid_shift.json")
    assert x["timeseries_rows"] == 580
    assert x["source_integrity"]["verified_tile_month_records"] == 58
    assert len(x["selected_sites"]) == 5
    assert x["overall_centroid_shift"]["5x5_raw"]["n_site_months"] == 145
    assert (
        x["overall_centroid_shift"]["5x5_background_subtracted"]["n_site_months"] == 145
    )


def test_hotspot_centroids_show_a_recurrent_eastward_subpixel_tendency():
    x = load("noaa20_hotspot_radiance_centroid_shift.json")
    raw = x["overall_centroid_shift"]["5x5_raw"]
    excess = x["overall_centroid_shift"]["5x5_background_subtracted"]
    assert raw["median_col_shift_pixels"] > 0.2
    assert raw["positive_col_shift_share"] > 0.75
    assert excess["median_col_shift_pixels"] > 0.2
    assert excess["positive_col_shift_share"] > 0.75
    assert x["interpretation"]["selected_sites_not_representative"] is True
    assert x["interpretation"]["no_correction_applied"] is True


def test_centroid_shift_is_not_uniform_across_selected_sites():
    x = load("noaa20_hotspot_radiance_centroid_shift.json")
    sites = x["by_site"]
    assert sites["west_euphrates_cluster"]["5x5_raw"]["median_col_shift_pixels"] > 0.2
    assert sites["southeast_cluster"]["5x5_raw"]["median_col_shift_pixels"] > 0.2
    assert sites["northeast_cluster_b"]["5x5_raw"]["median_col_shift_pixels"] < 0.1
    assert (
        x["interpretation"]["platform_gate"]
        == "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION"
    )
