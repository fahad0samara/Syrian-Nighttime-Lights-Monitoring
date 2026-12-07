import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = (
    ROOT
    / "data/readiness/project_closure_2026_11/aeronet_migal_match_window_sensitivity_2026_12_05"
    / "aeronet_migal_match_window_sensitivity_2026_12_05.json"
)


def test_nested_match_windows_have_expected_monotone_pair_counts():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    rows = data["match_window_sensitivity"]
    assert [x["absolute_time_delta_limit_minutes"] for x in rows] == [
        5,
        10,
        15,
        20,
        30,
        60,
    ]
    counts = [x["matched_rows"] for x in rows]
    assert counts == sorted(counts)
    assert counts == [45, 48, 49, 50, 50, 50]


def test_aod_association_is_stable_but_is_not_dust_validation():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    rows = data["match_window_sensitivity"]
    assert all(0.77 < x["spearman_rho"] < 0.80 for x in rows)
    assert data["sample_characteristics"]["aerosol_model_distribution"] == {"0": 50}
    assert data["dust_gate_disposition"] == "OPEN_NOT_INDEPENDENTLY_VALIDATED"


def test_2025_sample_is_explicitly_small():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert data["year_stratified"]["2025"]["matched_rows"] == 4
    assert "four matched dates" in data["year_stratified"]["2025"]["caution"]


def test_sensitivity_audit_does_not_change_source_or_production():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert data["no_source_modified"] is True
    assert data["no_production_outputs_modified"] is True
    assert data["no_viirs_correction_applied"] is True
    assert data["release_status"] == "PARTIALLY_COMPLETE"
