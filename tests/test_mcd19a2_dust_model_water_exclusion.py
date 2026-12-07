import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/readiness/project_closure_2026_11"


def test_single_best_quality_dust_record_is_excluded_as_water():
    missing = [
        str(path.relative_to(ROOT))
        for path in (
            BASE / "mcd19a2_dust_model_water_exclusion_reconciliation_2026_12_05.json",
        )
        if not path.is_file()
    ]
    if missing:
        pytest.skip("private/local evidence is not published: " + ", ".join(missing))
    report = json.loads(
        (
            BASE / "mcd19a2_dust_model_water_exclusion_reconciliation_2026_12_05.json"
        ).read_text(encoding="utf-8")
    )
    record = report["isolated_record"]
    difference = report["difference"]
    assert report["status"] == "PASS"
    assert difference == {
        "dust_model_best_quality_records": 18284,
        "strict_clear_land_dust_model_records": 18283,
        "difference_records": 1,
    }
    assert record["date"] == "2025-04-07"
    assert record["governorate"] == "Homs"
    assert record["tile"] == "h21v05"
    assert record["surface_mask_code"] == 1
    assert record["surface_mask_interpretation"] == "Water"
    assert record["aod_qa_code"] == 0
    assert record["aerosol_model_code"] == 2
    assert record["best_quality_aerosol_model_record"] is True
    assert record["strict_clear_land_record"] is False


def test_dust_count_reconciliation_does_not_close_scientific_validation_gate():
    missing = [
        str(path.relative_to(ROOT))
        for path in (BASE / "closure_status.json",)
        if not path.is_file()
    ]
    if missing:
        pytest.skip("private/local evidence is not published: " + ", ".join(missing))
    status = json.loads((BASE / "closure_status.json").read_text(encoding="utf-8"))
    gate = status["scientific_release_gate_reconciliation_2026_12_05"]["gates"][
        "dust_residual"
    ]
    assert gate["status"] == "OPEN_NOT_INDEPENDENTLY_VALIDATED"
