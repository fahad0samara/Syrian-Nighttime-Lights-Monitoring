import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_high_tail_pixel_spatial_components_20261203.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "high_tail_spatial_components", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_spatial_component_audit_is_import_safe_and_fail_closed():
    load_module()
    assert (
        "Refusing to overwrite high-tail spatial component evidence"
        in SCRIPT.read_text(encoding="utf-8")
    )


def test_high_tail_pixels_form_two_disconnected_components():
    rows, summary = load_module().build_audit()
    assert summary["unique_pixels"] == 21
    assert summary["overall_component_count"] == 2
    assert [item["pixel_count"] for item in summary["overall_components"]] == [17, 4]
    assert [
        item["event_pixel_month_exceedances"] for item in summary["overall_components"]
    ] == [53, 9]
    assert summary["total_event_pixel_month_exceedances"] == 62
    assert [item["components_8_neighbor"] for item in summary["monthly"]] == [
        1,
        2,
        2,
        3,
        2,
        2,
        2,
        1,
    ]
    assert len(rows) == 15
    assert summary["raw_or_production_files_modified"] is False
    assert summary["network_access"] is False


def test_spatial_components_staged_writer_publishes_complete_set(tmp_path):
    module = load_module()
    module.CLOSURE = tmp_path
    module.CSV_OUT = tmp_path / "rows.csv"
    module.JSON_OUT = tmp_path / "summary.json"
    module.MD_OUT = tmp_path / "report.md"
    rows = [{"component_id": 1, "pixel_count": 2}]
    summary = {"overall_component_count": 1}
    assert module.write_outputs(rows, summary, "report") == "PUBLISHED"
    assert module.CSV_OUT.is_file()
    assert json.loads(module.JSON_OUT.read_text(encoding="utf-8")) == summary
    assert module.MD_OUT.read_text(encoding="utf-8") == "report"


def test_spatial_components_staged_writer_discards_set_on_second_write_failure(
    tmp_path, monkeypatch
):
    module = load_module()
    module.CLOSURE = tmp_path
    module.CSV_OUT = tmp_path / "rows.csv"
    module.JSON_OUT = tmp_path / "summary.json"
    module.MD_OUT = tmp_path / "report.md"
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if path.name == "summary.json" and path.parent.name.endswith(".building"):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        module.write_outputs(
            [{"component_id": 1}], {"overall_component_count": 1}, "report"
        )
    assert not module.CSV_OUT.exists()
    assert not module.JSON_OUT.exists()
    assert not module.MD_OUT.exists()
