import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)


def load():
    return json.loads(
        (EVIDENCE / "noaa20_spatial_offset_temporal_stability.json").read_text(
            encoding="utf-8"
        )
    )


def test_temporal_stability_audit_covers_both_groups_and_all_scales():
    result = load()
    assert len(result["site_summaries"]) == 75
    assert len(result["monthly_summaries"]) == 174
    assert result["group_summaries"]["hotspots_7x7"]["usable_site_months"] == 145
    assert result["group_summaries"]["controls_7x7"]["usable_site_months"] == 571
    assert result["group_summaries"]["controls_7x7"]["site_month_rows"] == 580


def test_nonzero_offsets_are_not_the_dominant_monthly_result_at_7x7():
    result = load()
    hotspots = result["group_summaries"]["hotspots_7x7"]
    controls = result["group_summaries"]["controls_7x7"]
    assert hotspots["zero_best_share"] > 0.70
    assert controls["zero_best_share"] > 0.70
    assert hotspots["sites_with_majority_zero_best"] == 5
    assert controls["sites_with_majority_zero_best"] == 18


def test_adjacent_month_exact_offset_persistence_is_reported_with_denominators():
    result = load()
    hotspots = result["group_summaries"]["hotspots_7x7"]
    controls = result["group_summaries"]["controls_7x7"]
    assert (
        hotspots["adjacent_nonzero_month_pairs"],
        hotspots["adjacent_same_nonzero_offset_pairs"],
    ) == (12, 8)
    assert (
        controls["adjacent_nonzero_month_pairs"],
        controls["adjacent_same_nonzero_offset_pairs"],
    ) == (54, 32)
    assert hotspots["same_offset_share_of_adjacent_nonzero_pairs"] == 8 / 12
    assert controls["same_offset_share_of_adjacent_nonzero_pairs"] == 32 / 54


def test_h22_control_with_reduced_valid_months_is_not_dropped_or_imputed():
    result = load()
    row = next(
        item
        for item in result["site_summaries"]
        if item["window_size"] == 7 and item["site_id"] == "h22v05_control_01"
    )
    assert row["total_months"] == 29
    assert row["usable_months"] == 20
    assert row["nonzero_best_months"] == 14
    assert result["interpretation"]["correlation_argmax_is_selection_biased"] is True
    assert result["interpretation"]["no_correction_applied"] is True
    assert result["interpretation"]["raw_inputs_modified"] is False
    assert result["interpretation"]["production_outputs_modified"] is False


def test_nonzero_best_offsets_have_smaller_runner_up_margins_than_zero_best():
    result = load()
    for group in ("hotspots", "controls"):
        summary = result["group_summaries"][f"{group}_7x7"]
        nonzero = summary["runner_up_margin_nonzero_best"]
        zero = summary["runner_up_margin_zero_best"]
        assert nonzero["count"] == summary["nonzero_best_site_months"]
        assert (
            zero["count"]
            == summary["usable_site_months"] - summary["nonzero_best_site_months"]
        )
        assert nonzero["median"] < zero["median"]
        assert 0 <= nonzero["share_below_0_01"] <= 1
        assert 0 <= nonzero["share_below_0_05"] <= 1
