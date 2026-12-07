import csv
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_bias_dust_snow_monthly_screen_2026_12_06"
)


def test_monthly_screen_has_complete_29_month_join():
    with (EVIDENCE / "monthly_residual_screen.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert len(rows) == 29
    assert summary["sample"]["months_joined"] == 29
    assert summary["sample"]["mcd19a2_dates_per_month"] == [4]


def test_monthly_level_associations_are_weak_for_aod_dust_and_snow():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    for population in summary["correlations"].values():
        for metrics in population.values():
            result = metrics["monthly_levels"]
            assert abs(result["spearman_rho"]) < 0.26
            assert abs(result["pearson_r"]) < 0.26


def test_first_difference_associations_are_close_to_zero():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    for population in summary["correlations"].values():
        for metrics in population.values():
            result = metrics["first_differences"]
            assert abs(result["spearman_rho"]) < 0.18
            assert abs(result["pearson_r"]) < 0.06


def test_mcd19a2_dust_model_class_is_sparse_and_not_ground_truth():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    mcd = summary["MCD19A2"]
    assert mcd["granules"] == 232
    assert mcd["sample_dates"] == 116
    assert mcd["science_quality_flags"] == {"Not Investigated": 232}
    assert mcd["dust_model_best_records"] == 18283
    assert mcd["strict_clear_land_best_records"] == 32641832
    assert mcd["dust_model_best_share_of_strict_pct"] == pytest.approx(
        0.05601094938543891
    )
    assert mcd["integrity_validation"] == {
        "size_hash_matches": 232,
        "size_hash_mismatches": 0,
        "rollup_validation_errors": 0,
    }


def test_mod10a1f_snow_fraction_is_a_proxy_with_missingness():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    snow = summary["MOD10A1F"]
    assert snow["days"] == 882
    assert snow["governorates"] == 14
    assert len(snow["missing_tile_input_dates"]) == 4
    assert snow["days_with_zero_direct_valid_national"] == 4
    assert snow["days_with_zero_gapfilled_valid_national"] == 13
    assert snow["direct_snow_positive_fraction_min_max"][1] == pytest.approx(
        0.013139384489243167
    )
    assert snow["direct_strict_snow_fraction_min_max"][1] == pytest.approx(
        0.009556112792736883
    )


def test_noaa_ims_is_a_comparator_not_ground_validation():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    ims = summary["NOAA_IMS_snow_context"]
    assert ims["valid_dates"] == 120
    assert ims["governorate_date_rows"] == 1680
    assert ims["ground_validation"] is False
    assert ims["shared_input_dependency_cannot_be_excluded"] is True


def test_spatial_residual_validation_is_explicitly_blocked_by_missing_paired_arrays():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert "No paired SNPP monthly pixel arrays" in summary["spatial_limitation"]
    assert summary["release_status"] == "PARTIALLY_COMPLETE"


def test_source_hashes_verify_all_nine_input_files():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert len(summary["source_hashes"]) == 9
    for rel, expected in summary["source_hashes"].items():
        assert hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == expected


def test_screen_does_not_apply_corrections_or_modify_inputs():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert summary["preservation"] == {
        "network_requests": 0,
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
        "values_removed_or_corrected": False,
    }
