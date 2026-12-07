import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def test_mod10cm_raw_reconciliation_and_qa_audit():
    audit = json.loads(
        (
            BASE / "mod10cm_29_month_raw_reconciliation_qa_audit_2026_12_03.json"
        ).read_text(encoding="utf-8")
    )
    assert audit["raw_granules"] == 29
    assert audit["raw_recalculated_governorate_month_rows"] == 406
    assert audit["raw_recalculated_monthly_rows"] == 29
    assert audit["persisted_field_mismatch_count"] == 0
    assert audit["cross_level_reconciliation_mismatch_count"] == 0
    assert audit["unique_grid_cells_per_month"] == 7428
    assert audit["duplicate_cells_across_governorate_masks"] == 0
    assert audit["qa_code_counts_across_29_months"] == {"0": 215033, "1": 2, "254": 377}
    assert len(audit["qa1_records"]) == 2
    assert all(
        x["snow_code"] == 250 and x["adm1_pcode"] == "SY08"
        for x in audit["qa1_records"]
    )
    assert audit["safeguards"]["raw_hdf_modified"] is False
    assert audit["safeguards"]["production_snow_indicator_modified"] is False
