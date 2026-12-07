import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = (
    ROOT
    / "data/readiness/project_closure_2026_11/vnp46_lut_cmr_provenance_reconciliation_2026_12_05"
    / "vnp46_lut_cmr_provenance_reconciliation_2026_12_05.json"
)


def test_all_event_window_daily_granules_reconcile_to_cmr():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert data["total_matched_input_granules"] == 196
    assert data["total_filename_timestamp_exact_matches"] == 196
    assert data["total_filename_timestamp_mismatches"] == 0
    assert data["products"]["VNP46A1"]["matched_records"] == 92
    assert data["products"]["VNP46A2"]["matched_records"] == 104


def test_cmr_pge_versions_are_not_misrepresented_as_lut_ids():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    a1, a2 = data["products"]["VNP46A1"], data["products"]["VNP46A2"]
    assert a1["pge_version_distribution"] == {"2.0.14": 92}
    assert a2["pge_version_distribution"] == {"2.0.5": 104}
    assert a1["cmr_lut_metadata_present"] is False
    assert a2["cmr_lut_metadata_present"] is False


def test_l1b_samples_remain_limited_and_lut_gate_open():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    sample = data["l1b_sample_followup"]
    assert sample["sampled_l1b_files"] == 5
    assert "v3.1.0.35_20240809" in sample["lut_versions_by_sample"][0]["lut_versions"]
    assert data["gate_disposition"] == "OPEN_NOT_CONFIRMED"


def test_audit_is_read_only_and_does_not_change_release_state():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert data["no_network_access"] is True
    assert data["no_downloads"] is True
    assert data["raw_or_production_files_modified"] is False
    assert data["license_terms_accepted"] is False
    assert data["release_status"] == "PARTIALLY_COMPLETE"
