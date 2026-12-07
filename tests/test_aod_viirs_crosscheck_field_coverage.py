import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = (
    ROOT
    / "data/readiness/project_closure_2026_11/aod_viirs_crosscheck_field_coverage_2026_12_05"
    / "aod_viirs_crosscheck_field_coverage_2026_12_05.json"
)


def test_month_governorate_grid_is_complete_and_unique():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert data["row_count"] == data["expected_rows"] == 406
    assert data["unique_months"] == 29
    assert data["unique_governorates"] == 14
    assert data["duplicate_month_governorate_keys"] == 0
    assert data["grid_complete"] is True


def test_positive_radiance_share_has_six_month_systematic_gap():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    finding = data["key_findings"]["positive_radiance_share_and_count"]
    assert finding["missing_rows"] == 84
    assert "2023-01 through 2023-06" in finding["pattern"]
    assert "23 months" in finding["interpretation"]


def test_zero_radiance_q0_and_pip_windows_are_explicit():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    findings = data["key_findings"]
    assert findings["zero_radiance_pct"]["missing_rows"] == 98
    assert findings["q0_pct_valid_rad"]["missing_rows"] == 308
    assert findings["pip_lit_gt1_pct"]["missing_rows"] == 378


def test_audit_does_not_impute_or_change_production():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert data["correlations_recomputed"] is False
    assert data["raw_source_modified"] is False
    assert data["production_outputs_modified"] is False
    assert data["release_status"] == "PARTIALLY_COMPLETE"
