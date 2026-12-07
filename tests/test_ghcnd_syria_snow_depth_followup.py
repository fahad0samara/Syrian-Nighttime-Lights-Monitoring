import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
AUDIT = (
    ROOT
    / "data/readiness/project_closure_2026_11/ghcnd_syria_snow_depth_followup_2026_12_05"
    / "ghcnd_syria_snow_depth_followup_audit_2026_12_05.json"
)


def test_inventory_reconciliation_and_record_count():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    inventory = data["inventory"]
    assert inventory["syrian_country_code_station_rows_with_SNWD"] == 7
    assert inventory["recent_nonmissing_SNWD_records"] == 2
    assert len(inventory["station_ids"]) == 7
    assert sum(x["recent_records_2023_2025"] for x in inventory["station_ids"]) == 2


def test_gsod_source_and_unit_reconciliation():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    rows = data["records"]
    assert len(rows) == 2
    assert {x["ghcnd_source_flag"] for x in rows} == {"S"}
    assert [x["ghcnd_SNWD_value_mm"] for x in rows] == [391, 871]
    assert abs(rows[0]["converted_depth_mm"] - rows[0]["ghcnd_SNWD_value_mm"]) < 1
    assert abs(rows[1]["converted_depth_mm"] - rows[1]["ghcnd_SNWD_value_mm"]) < 1
    assert all(x["GSOD_valid_SNDP_days_in_2023"] == 1 for x in rows)


def test_modis_point_neighbourhood_and_open_gate_disposition():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    for row in data["records"]:
        assert row["MOD10A1F_3x3_direct_NDSI_all_zero"] is True
        assert row["MOD10A1F_3x3_CGF_NDSI_all_zero"] is True
        assert row["MOD10A1F_3x3_cloud_persistence_all_zero"] is True
        assert row["MOD10A1F_3x3_Basic_QA_all_zero"] is True
    assert "Do not use them as ground-truth" in data["interpretation"]["decision"]
    assert data["release_status"] == "PARTIALLY_COMPLETE"
