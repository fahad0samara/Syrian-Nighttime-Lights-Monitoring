import ast
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_event_window_spatial_sensitivity_v2_20261203.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "event_window_spatial_sensitivity_v2", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_v2_audit_is_import_safe_and_fail_closed():
    source = SCRIPT.read_text(encoding="utf-8")
    tree = ast.parse(source)
    assert any(
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "__name__"
        for node in tree.body
    )
    assert "Refusing to overwrite existing v2 spatial sensitivity evidence" in source


def test_v2_screen_separates_snow_layers_and_compares_all_eight_same_month_pairs():
    module = load_module()
    table, metadata = module.build_screen()
    assert len(table) == 112
    assert table.groupby("month").adm1_pcode.nunique().eq(14).all()
    assert set(metadata["same_month_2023_references"]) == set(module.EVENT_MONTHS)
    assert len(metadata["comparisons"]) == 8
    assert all(item["governorates_compared"] == 14 for item in metadata["comparisons"])
    summaries = metadata["national_event_month_summaries"]
    assert all(
        item["qa_layer_composition"]["snow_free"]["qa0_share_pct"] > 99.5
        for item in summaries
    )
    assert all(
        item["qa_layer_composition"]["snow_covered"]["qa2_share_pct"] > 84
        for item in summaries
    )
    reductions = [
        item["pip_threshold_mask_effects"]["1_0"][
            "event_land_reduction_vs_all_valid_pct"
        ]
        for item in summaries
    ]
    assert min(reductions) > 1.2
    assert max(reductions) < 2.0
    assert metadata["safeguards"]["raw_hdf5_modified"] is False
    assert any(
        "No direct radiance-by-Land/Water-class aggregation" in item
        for item in metadata["limitations"]
    )


def test_v2_main_refuses_existing_outputs_before_reading_sources(tmp_path):
    module = load_module()
    existing = tmp_path / "existing.csv"
    existing.write_text("keep", encoding="utf-8")
    module.OUTPUTS = {"csv": existing}
    module.SOURCES = {"missing": tmp_path / "missing.csv"}
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
    assert existing.read_text(encoding="utf-8") == "keep"


def test_v2_spatial_staged_writer_publishes_complete_set(tmp_path):
    module = load_module()
    module.OUTPUTS = {
        "csv": tmp_path / "table.csv",
        "json": tmp_path / "metadata.json",
        "md": tmp_path / "report.md",
    }
    table = __import__("pandas").DataFrame([{"month": "2024_01", "adm1_pcode": "SY01"}])
    metadata = {"governorates_per_month": 14}
    assert module.write_outputs(table, metadata, "report") == "PUBLISHED"
    assert json.loads(module.OUTPUTS["json"].read_text(encoding="utf-8")) == metadata
    assert module.OUTPUTS["md"].read_text(encoding="utf-8") == "report"


def test_v2_spatial_staged_writer_discards_set_on_second_write_failure(
    tmp_path, monkeypatch
):
    module = load_module()
    module.OUTPUTS = {
        "csv": tmp_path / "table.csv",
        "json": tmp_path / "metadata.json",
        "md": tmp_path / "report.md",
    }
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if path.name == "metadata.json" and path.parent.name.endswith(".building"):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    table = __import__("pandas").DataFrame([{"month": "2024_01"}])
    with pytest.raises(OSError, match="simulated JSON write failure"):
        module.write_outputs(table, {"governorates_per_month": 14}, "report")
    assert not module.OUTPUTS["csv"].exists()
    assert not module.OUTPUTS["json"].exists()
    assert not module.OUTPUTS["md"].exists()
