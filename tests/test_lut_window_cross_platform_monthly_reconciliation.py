import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "lut_window_cross_platform_monthly_reconciliation_2026_12_05_v2"
    / "lut_window_cross_platform_monthly_reconciliation.json"
)


def load():
    return json.loads(EVIDENCE.read_text(encoding="utf-8"))


def test_july_august_snow_free_shift_is_reconciled_with_qa_and_observation_count():
    data = load()
    july, august = data["monthly_reconciliation"][:2]
    assert july["month"] == "2024-07"
    assert august["month"] == "2024-08"
    change = next(
        x
        for x in data["temporal_changes"]
        if x["from_month"] == "2024-07" and x["to_month"] == "2024-08"
    )
    assert abs(change["snow_free_mean_pct_change"] - 67.54319510236044) < 1e-10
    assert abs(change["observation_count_mean_pct_change"] - 70.52466165537894) < 1e-10
    assert august["snpp_snow_free_qa0_pct_of_total"] > 99.98


def test_snow_covered_composite_is_not_accepted_as_independent_snow_evidence():
    data = load()
    august, september, october = data["monthly_reconciliation"][1:4]
    assert august["snpp_snow_covered_qa2_gapfill_pct_of_total"] > 99.2
    assert september["snpp_snow_covered_qa2_gapfill_pct_of_total"] > 98.7
    assert october["snpp_snow_covered_qa2_gapfill_pct_of_total"] > 99.9
    assert august["paired_snow_free_snow_covered_common_qa0_land_pixels"] == 1
    assert september["paired_snow_free_snow_covered_common_qa0_land_pixels"] == 954
    assert october["paired_snow_free_snow_covered_common_qa0_land_pixels"] == 72


def test_lut_window_input_exposure_and_geolocation_windows_remain_separate():
    data = load()
    windows = data["event_windows"]
    assert windows["NASA_LDOPE_871_VNP46A1"] == {
        "start": "2024-08-13",
        "end": "2024-09-28",
    }
    assert windows["NASA_LDOPE_871_VNP46A2"] == {
        "start": "2024-08-13",
        "end": "2024-10-05",
    }
    assert windows["NASA_LDOPE_24269_GEOLOCATION_DEGRADED"]["start"] == "2024-09-24"
    assert windows["NASA_LDOPE_24269_GEOLOCATION_FINAL_OUTAGE"]["start"] == "2024-09-26"
    august, september, october = data["monthly_reconciliation"][1:4]
    assert august["a1_issue_window_dates_per_tile"] == [19, 19]
    assert august["a2_issue_window_dates_per_tile"] == [19, 19]
    assert september["a1_issue_window_dates_per_tile"] == [27, 27]
    assert september["a2_issue_window_dates_per_tile"] == [28, 28]
    assert october["a1_issue_window_dates_per_tile"] == [0, 0]
    assert october["a2_issue_window_dates_per_tile"] == [5, 5]


def test_cross_platform_bias_is_descriptive_and_both_scientific_gates_stay_open():
    data = load()
    july, august, september, october = data["monthly_reconciliation"][:4]
    assert abs(july["noaa20_minus_snpp_bias"] - (-0.014882259592965935)) < 1e-12
    assert abs(august["noaa20_minus_snpp_bias"] - (-0.23774880749788813)) < 1e-12
    assert abs(september["noaa20_minus_snpp_bias"] - (-0.16574557499538406)) < 1e-12
    assert abs(october["noaa20_minus_snpp_bias"] - (-0.12440828246631463)) < 1e-12
    assert (
        data["gate_disposition"] == "OPEN_LUT_REPROCESSING_AND_PIXEL_IMPACT_UNCONFIRMED"
    )
    assert data["cross_platform_gate"] == (
        "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION"
    )
    assert data["raw_inputs_modified"] is False
    assert data["production_outputs_modified"] is False
    assert data["downloads"] is False
    assert data["license_terms_accepted"] is False
