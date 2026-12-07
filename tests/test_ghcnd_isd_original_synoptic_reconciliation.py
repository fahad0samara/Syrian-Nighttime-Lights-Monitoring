import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = (
    ROOT
    / "data/readiness/project_closure_2026_11/ghcnd_syria_isd_original_synoptic_reconciliation_2026_12_05"
    / "ghcnd_isd_original_synoptic_reconciliation_2026_12_05.json"
)


def test_original_isd_records_reconcile_to_gsod():
    data = json.loads(AUDIT.read_text(encoding="utf-8-sig"))
    rows = data["records"]
    assert len(rows) == 3
    assert [r["AJ1_decoded"]["snow_depth_cm"] for r in rows] == [39, 39, 87]
    assert rows[0]["GSOD_SNDP_inches"] == 15.4
    assert rows[2]["GSOD_SNDP_inches"] == 34.3
    assert rows[1]["GSOD_SNDP_inches"] is None
    assert rows[0]["GSOD_converted_mm"] == 391.16
    assert rows[2]["GSOD_converted_mm"] == 871.22


def test_source_coding_conflict_is_retained_and_not_overinterpreted():
    data = json.loads(AUDIT.read_text(encoding="utf-8-sig"))
    for row in data["records"]:
        assert row["AJ1_decoded"]["condition_code"] == "3"
        assert row["AJ1_decoded"]["snow_depth_quality_code"] == "1"
        assert row["SYNOP_E_prime"] == 0
    assert "scientifically unresolved" in data["decision"].lower()
    assert "not validated snow ground truth" in data["decision"].lower()
    assert data["preservation"]["production_outputs_modified"] is False


def test_release_gate_remains_open():
    data = json.loads(AUDIT.read_text(encoding="utf-8-sig"))
    assert data["release_status"] == "PARTIALLY_COMPLETE"
    assert "OPEN" in data["decision"]
