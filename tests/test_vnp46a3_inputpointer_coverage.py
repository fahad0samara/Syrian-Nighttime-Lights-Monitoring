import importlib.util
import json
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_vnp46a3_inputpointer_coverage_20261203.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "vnp46a3_inputpointer_coverage", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_daily_pointer_parser_and_month_dates():
    module = load_module()
    assert module.parse_pointer(b"A,B,, C ") == ["A", "B", "C"]
    assert len(module.expected_dates("2024-02")) == 29
    assert len(module.expected_dates("2023-02")) == 28
    assert len(module.expected_dates("2024-12")) == 31


def test_all_monthly_pointer_lists_reconcile_to_daily_calendar():
    _, summary = load_module().build_audit()
    assert summary["monthly_granules"] == 58
    assert summary["monthly_granule_product_rows"] == 116
    assert summary["input_reference_counts_by_product"] == {
        "VNP46A1": 1722,
        "VNP46A2": 1704,
    }
    assert summary["expected_input_reference_count_by_product"] == {
        "VNP46A1": 1764,
        "VNP46A2": 1764,
    }
    assert summary["missing_daily_reference_count_by_product"] == {
        "VNP46A1": 42,
        "VNP46A2": 60,
    }
    assert summary["coverage_exception_count"] == 28
    assert summary["invalid_or_misaligned_granule_count"] == 0
    assert summary["duplicate_input_ids_across_monthly_granules"] == 0
    assert summary["all_monthly_product_rows_complete"] is False
    assert len(summary["granule_errors"]) == 0


def test_inputpointer_staged_writer_publishes_complete_set(tmp_path):
    module = load_module()
    module.CLOSURE = tmp_path
    module.CSV_OUT = tmp_path / "coverage.csv"
    module.JSON_OUT = tmp_path / "coverage.json"
    module.MD_OUT = tmp_path / "coverage.md"
    rows = [{"month": "2024-01", "product": "VNP46A1", "status": "PASS"}]
    summary = {"monthly_granules": 58}
    assert module.write_outputs(rows, summary, "report") == "PUBLISHED"
    assert module.CSV_OUT.is_file()
    assert json.loads(module.JSON_OUT.read_text(encoding="utf-8")) == summary
    assert module.MD_OUT.read_text(encoding="utf-8") == "report"


def test_inputpointer_staged_writer_discards_set_on_second_write_failure(
    tmp_path, monkeypatch
):
    module = load_module()
    module.CLOSURE = tmp_path
    module.CSV_OUT = tmp_path / "coverage.csv"
    module.JSON_OUT = tmp_path / "coverage.json"
    module.MD_OUT = tmp_path / "coverage.md"
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if path.name == "coverage.json" and path.parent.name.endswith(".building"):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        module.write_outputs(
            [{"month": "2024-01", "product": "VNP46A1"}],
            {"monthly_granules": 58},
            "report",
        )
    assert not module.CSV_OUT.exists()
    assert not module.JSON_OUT.exists()
    assert not module.MD_OUT.exists()
