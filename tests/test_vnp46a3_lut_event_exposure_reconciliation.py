import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/"
    / "vnp46a3_lut_event_exposure_reconciliation_2026_12_05_v2/"
)


def test_lut_event_exposure_reconciles_all_monthly_input_references():
    data = json.loads(
        (EVIDENCE / "vnp46a3_lut_event_exposure_reconciliation.json").read_text(
            encoding="utf-8"
        )
    )
    assert data["input_rows"] == 1368
    assert data["monthly_tile_rows"] == 24
    assert data["aggregate_exposure"]["VNP46A1"]["tile_date_references"] == 92
    assert data["aggregate_exposure"]["VNP46A2"]["tile_date_references"] == 104
    assert data["aggregate_exposure"]["VNP46A1"]["distinct_dates"] == 46
    assert data["aggregate_exposure"]["VNP46A2"]["distinct_dates"] == 52


def test_august_lut_sample_is_not_overgeneralized():
    data = json.loads(
        (EVIDENCE / "vnp46a3_lut_event_exposure_reconciliation.json").read_text(
            encoding="utf-8"
        )
    )
    samples = data["direct_l1b_lut_samples"]
    aug = [x for x in samples if x["date"] == "2024-08-13"]
    assert len(aug) == 1
    assert aug[0]["contains_issue_35"] is True
    assert "v3.1.0.35_20240809" in aug[0]["lut_versions"]
    assert data["direct_lut_sample_limitations"]["sampled_l1b_granules"] == 5
    assert (
        data["direct_lut_sample_limitations"]["daily_vnp46a1_a2_event_input_refs"]
        == 196
    )


def test_geolocation_window_is_separate_and_gate_stays_open():
    data = json.loads(
        (EVIDENCE / "vnp46a3_lut_event_exposure_reconciliation.json").read_text(
            encoding="utf-8"
        )
    )
    assert "2024-09-24 22:44Z" in data["geolocation_overlap_interpretation"]
    geo = data["geolocation_event_exposure"]
    assert geo["VNP46A1"]["degraded_window_tile_date_refs"] == 6
    assert geo["VNP46A1"]["final_outage_tile_date_refs"] == 2
    assert geo["VNP46A2"]["degraded_window_tile_date_refs"] == 4
    assert geo["VNP46A2"]["final_outage_tile_date_refs"] == 0
    assert (
        data["gate_disposition"] == "OPEN_LUT_REPROCESSING_AND_PIXEL_IMPACT_UNCONFIRMED"
    )
    assert data["release_status"] == "PARTIALLY_COMPLETE"
    assert data["preservation"]["raw_files_modified"] is False
    assert data["preservation"]["production_outputs_modified"] is False
