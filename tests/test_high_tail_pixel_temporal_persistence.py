import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_high_tail_pixel_temporal_persistence_20261203.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "high_tail_pixel_temporal_persistence", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_persistence_audit_is_import_safe_and_fail_closed():
    load_module()
    assert (
        "Refusing to overwrite high-tail pixel persistence evidence"
        in SCRIPT.read_text(encoding="utf-8")
    )


def test_exact_pixel_recurrence_uses_syria_common_land_support():
    _, summary = load_module().build_review()
    assert summary["cell_id"] == "+073_+084"
    assert summary["months_compared"] == 8
    assert summary["granules_compared"] == 16
    assert summary["common_valid_pixels_per_month_pair"] == [2288]
    assert summary["event_gt1000_pixel_months"] == 62
    assert summary["reference_gt1000_pixel_months"] == 0
    assert summary["unique_pixels_event_gt1000"] > 0
    assert summary["pixels_event_gt1000_in_2plus_months"] == 13
    assert summary["pixels_event_gt1000_in_4plus_months"] > 0
    assert summary["maximum_event_gt1000_month_persistence"] >= 4
    assert (
        summary["event_gt1000_qa0_pixels_total"]
        + summary["event_gt1000_non_qa0_pixels_total"]
        == 62
    )
    assert summary["event_gt1000_qa0_pixels_total"] > 0
    assert summary["event_gt1000_non_qa0_pixels_total"] > 0
    assert sum(summary["event_gt1000_qa_distribution_total"].values()) == 62
    assert summary["raw_or_production_files_modified"] is False
    assert summary["network_access"] is False


def test_main_refuses_to_overwrite_existing_evidence(tmp_path):
    module = load_module()
    module.CSV_OUT = tmp_path / "existing.csv"
    module.JSON_OUT = tmp_path / "existing.json"
    module.MD_OUT = tmp_path / "existing.md"
    module.MD_OUT.write_text("keep", encoding="utf-8")
    with pytest.raises(
        FileExistsError,
        match="Refusing to overwrite high-tail pixel persistence evidence",
    ):
        module.main()
    assert module.MD_OUT.read_text(encoding="utf-8") == "keep"


def test_temporal_persistence_staged_writer_publishes_complete_set(
    tmp_path, monkeypatch
):
    module = load_module()
    module.CLOSURE = tmp_path
    module.CSV_OUT = tmp_path / "rows.csv"
    module.JSON_OUT = tmp_path / "summary.json"
    module.MD_OUT = tmp_path / "report.md"
    monkeypatch.setattr(module, "render_markdown", lambda summary: "rendered report")
    rows = [{"row": 1, "column": 2}]
    summary = {"months_compared": 8}
    assert module.write_outputs(rows, summary) == "PUBLISHED"
    assert module.CSV_OUT.is_file()
    assert json.loads(module.JSON_OUT.read_text(encoding="utf-8")) == summary
    assert module.MD_OUT.read_text(encoding="utf-8") == "rendered report"


def test_temporal_persistence_staged_writer_discards_set_on_second_write_failure(
    tmp_path, monkeypatch
):
    module = load_module()
    module.CLOSURE = tmp_path
    module.CSV_OUT = tmp_path / "rows.csv"
    module.JSON_OUT = tmp_path / "summary.json"
    module.MD_OUT = tmp_path / "report.md"
    monkeypatch.setattr(module, "render_markdown", lambda summary: "rendered report")
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if path.name == "summary.json" and path.parent.name.endswith(".building"):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        module.write_outputs([{"row": 1}], {"months_compared": 8})
    assert not module.CSV_OUT.exists()
    assert not module.JSON_OUT.exists()
    assert not module.MD_OUT.exists()
