from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_calibration_reprocessing_lineage.py"


def load_module():
    spec = importlib.util.spec_from_file_location("calibration_lineage_audit", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_vnp46a1_anomaly_window_inputs_postdate_notice():
    result = load_module().build_audit()
    audit = result["VNP46A1_affected_window"]
    assert audit["daily_input_records"] == 92
    assert audit["unique_acquisition_dates"] == 46
    assert audit["produced_before_notice_count"] == 0
    assert audit["all_listed_inputs_postdate_notice"] is True


def test_vnp46a2_anomaly_window_inputs_postdate_notice():
    result = load_module().build_audit()
    audit = result["VNP46A2_affected_window"]
    assert audit["daily_input_records"] == 104
    assert audit["unique_acquisition_dates"] == 52
    assert audit["produced_before_notice_count"] == 0
    assert audit["all_listed_inputs_postdate_notice"] is True


def test_a1_inputs_after_its_issue_window_are_not_mislabeled():
    result = load_module().build_audit()
    audit = result["A1_inputs_inside_A2_window_but_outside_A1_issue_window"]
    assert audit["daily_input_records"] == 14
    assert audit["produced_before_notice_count"] == 12
    assert audit["acquisition_dates"] == [
        "2024-09-29",
        "2024-09-30",
        "2024-10-01",
        "2024-10-02",
        "2024-10-03",
        "2024-10-04",
        "2024-10-05",
    ]


def test_cmr_metadata_matches_all_local_event_inputs_exactly():
    result = load_module().build_audit()
    for product, expected in (("VNP46A1", 92), ("VNP46A2", 104)):
        audit = result["cmr_reconciliation"][product]
        assert audit["local_ids_missing_from_cmr"] == 0
        assert audit["matched_records"] == expected
        assert audit["filename_timestamp_cmr_exact_matches"] == expected
        assert audit["filename_timestamp_cmr_mismatches"] == 0


def test_missing_event_references_overlap_gps_outage_dates():
    result = load_module().build_audit()
    assert result[
        "event_window_missing_input_references_vs_calendar_date_tile_grid"
    ] == {
        "VNP46A1": [
            {"input_date": "2024-09-26", "tile": "h21v05"},
            {"input_date": "2024-09-26", "tile": "h22v05"},
        ],
        "VNP46A2": [
            {"input_date": "2024-09-26", "tile": "h21v05"},
            {"input_date": "2024-09-26", "tile": "h22v05"},
            {"input_date": "2024-09-27", "tile": "h21v05"},
            {"input_date": "2024-09-27", "tile": "h22v05"},
        ],
    }
    assert result["gps_outage_temporal_overlap"][
        "missing_input_dates_intersecting_window"
    ] == ["2024-09-26", "2024-09-27"]


def test_corrected_lut_is_not_overclaimed():
    result = load_module().build_audit()
    assert result["cmr_exposes_calibration_lut_identifier"] is False
    assert result["cmr_exposes_corrected_lut_flag"] is False
    assert result["conclusion"] == "PARTIAL_LINEAGE_SUPPORT_ONLY"
    assert result["raw_hdf5_modified"] is False
    assert result["production_outputs_modified"] is False
