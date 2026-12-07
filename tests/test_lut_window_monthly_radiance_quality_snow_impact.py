import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "lut_window_monthly_impact_2026_12_05_v3"
    / "lut_window_monthly_impact.json"
)


def load():
    return json.loads(EVIDENCE.read_text(encoding="utf-8-sig"))


def test_monthly_raster_recalculation_reconciles_to_production_summaries():
    data = load()
    assert data["national_footprint"] == {"h21v05": 837282, "h22v05": 233022}
    assert data["all_reconciliations_pass"] is True
    assert len(data["reconciliation_to_existing_aug_oct_snow_free_summaries"]) == 15
    assert all(
        x["pass"]
        for x in data["reconciliation_to_existing_aug_oct_snow_free_summaries"]
    )


def test_all_monthly_granules_have_explicit_pge_and_inputpointer_exposure():
    data = load()
    assert len(data["source_granules"]) == 10
    assert {x["pge_name"] for x in data["source_granules"]} == {"PGE556"}
    assert {x["pge_version"] for x in data["source_granules"]} == {"2.0.5"}
    assert {x["platform"] for x in data["source_granules"]} == {"SUOMI-NPP"}
    for tile in ("h21v05", "h22v05"):
        by_month = {x["month"]: x for x in data["source_granules"] if x["tile"] == tile}
        assert by_month["2024-08"]["inputpointer_issue_871_a1_dates"] == 19
        assert by_month["2024-08"]["inputpointer_issue_871_a2_dates"] == 19
        assert by_month["2024-09"]["inputpointer_issue_871_a1_dates"] == 27
        assert by_month["2024-09"]["inputpointer_issue_871_a2_dates"] == 28
        assert by_month["2024-10"]["inputpointer_issue_871_a1_dates"] == 0
        assert by_month["2024-10"]["inputpointer_issue_871_a2_dates"] == 5


def test_snow_free_quality_is_separate_from_gap_filled_snow_covered_quality():
    data = load()
    qa = data["qa_stratified_metrics"]
    for month in ("2024-08", "2024-09", "2024-10"):
        sf_q0 = next(
            x
            for x in qa
            if x["month"] == month and x["layer"] == "snow_free" and x["qa"] == 0
        )
        sc_q2 = next(
            x
            for x in qa
            if x["month"] == month and x["layer"] == "snow_covered" and x["qa"] == 2
        )
        assert sf_q0["valid_pct_total"] > 99.96
        assert sc_q2["valid_pct_total"] > 98.7
    pairs = {
        x["month"]: x["common_valid_qa0_land_pixels"]
        for x in data["paired_snow_regime_diagnostic"]
    }
    assert pairs["2024-08"] == 1
    assert pairs["2024-09"] == 954
    assert pairs["2024-10"] == 72
    assert all(
        "not interchangeable" in x["interpretation"]
        for x in data["paired_snow_regime_diagnostic"]
    )


def test_quality_landwater_crosstab_and_temporal_deltas_are_present():
    data = load()
    assert len(data["qa_lwm_cross_tab"]) == 240
    rows = data["temporal_change_summary"]
    assert len(rows) == 4
    aug = next(x for x in rows if x["to_month"] == "2024-08")
    assert round(aug["snow_free_mean_pct_change"], 1) == 67.5
    assert aug["snow_free_qa0_pct"] > 99.98
    assert "not a causal attribution" in aug["interpretation"]


def test_audit_did_not_change_raw_or_production_data():
    data = load()
    assert data["raw_inputs_modified"] is False
    assert data["production_outputs_modified"] is False
    assert data["downloads"] is False
    assert data["gate_disposition"] == "OPEN_LUT_PIXEL_IMPACT_NOT_CAUSALLY_IDENTIFIED"
    assert data["release_status"] == "PARTIALLY_COMPLETE"
