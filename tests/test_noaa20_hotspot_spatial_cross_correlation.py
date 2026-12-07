import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)


def load():
    return json.loads(
        (EVIDENCE / "noaa20_hotspot_spatial_cross_correlation.json").read_text(
            encoding="utf-8"
        )
    )


def test_cross_correlation_covers_five_sites_29_months_and_three_scales():
    result = load()
    assert result["timeseries_rows"] == 435
    assert len(result["selected_sites"]) == 5
    assert len({row["month"] for row in result["results"]}) == 29
    for size in ("3x3", "5x5", "7x7"):
        summary = result["summary_by_window"][size]
        assert summary["site_month_windows"] == 145
        assert summary["usable_windows"] == 145
        assert summary["zero_shift_usable_windows"] == 145


def test_cross_correlation_offsets_are_limited_to_one_pixel_and_not_worse_than_zero():
    result = load()
    allowed = {(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)}
    for row in result["results"]:
        assert (row["best_shift_dy"], row["best_shift_dx"]) in allowed
        assert row["best_shift_corr"] >= row["zero_shift_corr"] - 1e-12
        assert row["best_tie_count"] >= 1


def test_zero_offset_remains_most_common_and_westward_column_offset_dominates_nonzero_modes():
    result = load()
    for size, expected_zero, minimum_west in (
        ("3x3", 87, 30),
        ("5x5", 103, 25),
        ("7x7", 108, 20),
    ):
        counts = result["summary_by_window"][size]["best_offset_counts"]
        assert counts["dy0_dx0"] == expected_zero
        westward = counts["dy-1_dx-1"] + counts["dy0_dx-1"] + counts["dy1_dx-1"]
        eastward = counts["dy-1_dx1"] + counts["dy0_dx1"] + counts["dy1_dx1"]
        assert westward >= minimum_west
        assert westward > eastward


def test_cross_correlation_does_not_authorize_resampling_or_production_correction():
    result = load()
    assert result["source_integrity"]["verified_tile_month_records"] == 58
    assert result["interpretation"]["selected_sites_not_representative"] is True
    assert result["interpretation"]["no_correction_applied"] is True
    assert result["interpretation"]["raw_inputs_modified"] is False
    assert result["interpretation"]["production_outputs_modified"] is False
    assert (
        result["interpretation"]["platform_gate"]
        == "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION"
    )
    with (EVIDENCE / "noaa20_hotspot_spatial_cross_correlation.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        assert len(list(csv.DictReader(stream))) == 435


def test_all_nine_candidate_scores_and_runner_up_margin_are_retained():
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
            assert abs(row["runner_up_corr"] - usable[1]) < 1e-12
            assert (
                abs(row["best_minus_runner_up_corr"] - (usable[0] - usable[1])) < 1e-12
            )
        else:
            assert row["runner_up_corr"] is None
            assert row["best_minus_runner_up_corr"] is None
