import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_vnp46a3_missing_input_evidence_crosswalk_20261204.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "vnp46a3_missing_input_evidence_crosswalk", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_month_calendar_helper():
    module = load_module()
    assert len(module.month_dates("2024-02")) == 29
    assert len(module.month_dates("2023-02")) == 28
    assert len(module.month_dates("2024-11")) == 30


def test_local_evidence_crosswalk_does_not_overclaim_availability():
    rows, summary = load_module().build_crosswalk()
    assert len(rows) == 102
    assert summary["missing_input_reference_rows_by_product"] == {
        "VNP46A1": 42,
        "VNP46A2": 60,
    }
    assert summary["missing_dates_found_in_existing_lineage_detail"] == 0
    assert summary["missing_dates_not_covered_by_existing_lineage_detail"] == 102
    assert summary["cmr_event_unreferenced_granules_in_v3"] == 8
    assert summary["missing_dates_matched_to_cmr_event_unreferenced_granules"] == 0
    assert summary["daily_vnp46a1_a2_acquisition_manifest_rows"] == 0
    assert (
        summary["determination"]
        == "LOCAL_ARCHIVE_DOES_NOT_RESOLVE_UPSTREAM_AVAILABILITY"
    )
    assert summary["network_access"] is False
    assert summary["downloads"] is False
    assert summary["raw_hdf5_modified"] is False


def test_crosswalk_staged_writer_publishes_complete_three_file_set(tmp_path):
    module = load_module()
    module.CLOSURE = tmp_path
    module.CSV_OUT = tmp_path / "crosswalk.csv"
    module.JSON_OUT = tmp_path / "crosswalk.json"
    module.MD_OUT = tmp_path / "crosswalk.md"
    rows = [{"product": "VNP46A1", "input_date": "2024-01-01"}]
    summary = {"missing_input_reference_rows": 1}
    assert module.write_outputs(rows, summary, "report") == "PUBLISHED"
    assert module.CSV_OUT.is_file()
    assert json.loads(module.JSON_OUT.read_text(encoding="utf-8")) == summary
    assert module.MD_OUT.read_text(encoding="utf-8") == "report"


def test_crosswalk_staged_writer_discards_all_files_on_second_write_failure(
    tmp_path, monkeypatch
):
    module = load_module()
    module.CLOSURE = tmp_path
    module.CSV_OUT = tmp_path / "crosswalk.csv"
    module.JSON_OUT = tmp_path / "crosswalk.json"
    module.MD_OUT = tmp_path / "crosswalk.md"
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if path.name == "crosswalk.json" and path.parent.name.endswith(".building"):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        module.write_outputs(
            [{"product": "VNP46A1"}], {"missing_input_reference_rows": 1}, "report"
        )
    assert not module.CSV_OUT.exists()
    assert not module.JSON_OUT.exists()
    assert not module.MD_OUT.exists()
