import csv
import json
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data/raw/new_study_2026").is_dir()
    or not (Path(__file__).resolve().parents[1] / "outputs/new_study_2026").is_dir(),
    reason="Private October 2026 evidence is excluded from public source clones.",
)


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/new_study_2026"
RAW = ROOT / "data/raw/new_study_2026/public_cldmsk_l2_oct17_20"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def test_public_cldmsk_acquisition_is_complete_and_hash_verified():
    manifest = json.loads(
        (RAW / "PUBLIC_CLDMSK_ACQUISITION_MANIFEST_OCT17_20_V1.json").read_text(
            encoding="utf-8"
        )
    )
    assert manifest["status"] == "COMPLETE_VERIFIED"
    assert manifest["expected_files"] == 13
    assert manifest["verified_files"] == 13
    assert manifest["verified_bytes"] == 673_317_282
    assert all(
        item["status"] == "VERIFIED" and item["hdf5_open_ok"]
        for item in manifest["files"]
    )
    assert all(len(item["sha256"]) == 64 for item in manifest["files"])


def test_geometry_matched_case_control_sample_is_balanced_and_exact():
    rows = read_csv(OUT / "A1_L1B_CASE_CONTROL_GEOMETRY_MATCHES_OCT17_20_V1.csv")
    cases = [row for row in rows if row["case_control"] == "case"]
    controls = [row for row in rows if row["case_control"] == "control"]
    assert len(rows) == 904
    assert len(cases) == len(controls) == 452
    assert all(row["geometry_match_unique"] == "True" for row in rows)
    assert all(
        float(row["geometry_selected_zero_floored_abs_error_nw"]) <= 1e-4
        for row in rows
    )


def test_public_cldmsk_pixel_collocation_and_snow_flags_reconcile():
    result = json.loads(
        (OUT / "A1_PUBLIC_CLDMSK_CASE_CONTROL_ANALYSIS_OCT17_20_V1.json").read_text(
            encoding="utf-8"
        )
    )
    assert result["sample_rows"] == 904
    assert result["detail_pixel_rows"] == 1808
    assert result["within_1km_geolocation_matches"] == 1808
    assert result["integer_cloud_mask_bit_decode_mismatches"] == 0
    sensitivity = json.loads(
        (OUT / "A1_PUBLIC_CLDMSK_CASE_CONTROL_SENSITIVITY_OCT17_20_V1.json").read_text(
            encoding="utf-8"
        )
    )
    assert sensitivity["snow_flag_positive_counts"] == {
        "geometry_selected_snow_ice_yes": 0,
        "geometry_selected_ancillary_snow_yes": 0,
        "nearest_center_snow_ice_yes": 0,
        "nearest_center_ancillary_snow_yes": 0,
    }


def test_case_control_sensitivity_is_reproducible_and_caveated():
    result = json.loads(
        (OUT / "A1_PUBLIC_CLDMSK_CASE_CONTROL_SENSITIVITY_OCT17_20_V1.json").read_text(
            encoding="utf-8"
        )
    )
    assert result["cases"] == result["controls"] == 452
    assert result["same_surface_sensitivity"]["same_surface_pairs"] == 309
    assert result["strict_750m_sensitivity"]["matched_case_control_pairs"] == 446
    assert (
        abs(
            result["conditional_logit_surface_adjusted"]["clear"]["coefficients"][
                "selected_clear"
            ]["odds_ratio"]
            - 1.7916
        )
        < 0.001
    )
    assert (
        abs(
            result["conditional_logit_surface_adjusted"]["adjacency"]["coefficients"][
                "selected_cloud_adjacency_yes"
            ]["odds_ratio"]
            - 0.6115
        )
        < 0.001
    )
    assert (
        result["within_sample_selected_vs_nearest_center"]["case"]["selected_clear"][
            "p_exact_two_sided"
        ]
        > 0.5
    )
    assert (
        result["platform_and_day_stratification"]["platform"]["NOAA20"]["clear"][
            "p_exact_two_sided"
        ]
        > 0.05
    )
    report = (
        OUT / "A1_PUBLIC_CLDMSK_CASE_CONTROL_INTERPRETATION_OCT17_20_V1.md"
    ).read_text(encoding="utf-8")
    assert (
        "not evidence that cloud screening caused the L2G source-pixel choice" in report
    )
    assert "Dust is therefore not resolved" in report
