import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)


def load():
    return json.loads(
        (EVIDENCE / "noaa20_control_site_spatial_cross_correlation.json").read_text(
            encoding="utf-8"
        )
    )


def test_control_cross_correlation_covers_twenty_sites_and_three_scales():
    result = load()
    assert result["timeseries_rows"] == 1740
    assert len(result["selected_sites"]) == 20
    assert len({row["month"] for row in result["results"]}) == 29
    assert sum(site["tile"] == "h21v05" for site in result["selected_sites"]) == 10
    assert sum(site["tile"] == "h22v05" for site in result["selected_sites"]) == 10
    assert all(
        site["baseline_month"] == "2023-01" and site["lwm_class"] == 1
        for site in result["selected_sites"]
    )
    for size in ("3x3", "5x5", "7x7"):
        assert result["summary_by_window"][size]["site_month_windows"] == 580


def test_control_sample_selection_and_source_integrity_are_explicit():
    result = load()
    assert "not a probability sample" in result["selection_basis"]
    assert "top-1000" in result["selection_basis"]
    assert result["source_integrity"]["verified_tile_month_records"] == 58
    assert result["interpretation"]["selected_sites_not_representative"] is True
    assert result["interpretation"]["no_correction_applied"] is True
    assert result["interpretation"]["raw_inputs_modified"] is False
    assert result["interpretation"]["production_outputs_modified"] is False


def test_seven_by_seven_control_offsets_reproduce_hotspot_directional_pattern():
    result = load()
    comparison = result["hotspot_comparison"]["7x7"]
    hotspots, controls = comparison["hotspots"], comparison["controls"]
    assert controls["nonzero_best_offset_windows"] == 144
    assert controls["dx_minus_one_among_nonzero"] == 107
    assert (
        abs(
            controls["nonzero_best_offset_share"]
            - hotspots["nonzero_best_offset_share"]
        )
        < 0.01
    )
    assert (
        abs(
            controls["dx_minus_one_share_among_nonzero"]
            - hotspots["dx_minus_one_share_among_nonzero"]
        )
        < 0.02
    )


def test_control_tile_heterogeneity_is_preserved_in_summary():
    result = load()
    h21 = result["summary_by_tile"]["7x7_h21v05"]
    h22 = result["summary_by_tile"]["7x7_h22v05"]
    assert h21["usable_windows"] == 290
    assert h21["nonzero_best_offset_windows"] == 48
    assert h22["usable_windows"] == 281
    assert h22["nonzero_best_offset_windows"] == 96
    assert h22["nonzero_best_offset_share"] > h21["nonzero_best_offset_share"]


def test_control_results_retain_all_candidate_scores_for_selection_bias_review():
    result = load()
    for row in result["results"]:
        assert len(row["offset_scores"]) == 9
        usable = sorted(
            (
                score["score"]
                for score in row["offset_scores"]
                if score["score"] is not None
            ),
            reverse=True,
        )
        assert len(usable) == row["valid_offsets"]
        if len(usable) >= 2:
            assert (
                abs(row["best_minus_runner_up_corr"] - (usable[0] - usable[1])) < 1e-12
            )
