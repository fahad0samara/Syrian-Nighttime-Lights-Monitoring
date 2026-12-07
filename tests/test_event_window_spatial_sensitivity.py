import ast
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_event_window_spatial_sensitivity_20261203.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "event_window_spatial_sensitivity", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_spatial_sensitivity_audit_is_import_safe_and_fail_closed():
    source = SCRIPT.read_text(encoding="utf-8")
    tree = ast.parse(source)
    assert any(
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "__name__"
        for node in tree.body
    )
    assert "Refusing to overwrite existing evidence" in source
    assert 'OUTPUTS["csv"].write_text' not in source


def test_spatial_sensitivity_screen_has_112_governorate_month_rows_and_limited_pairs():
    module = load_module()
    table, metadata = module.build_screen()
    assert len(table) == 112
    assert table.groupby("month").adm1_pcode.nunique().eq(14).all()
    assert set(metadata["paired_references"]) == {
        "2024_08",
        "2024_09",
        "2024_10",
        "2024_11",
    }
    assert len(metadata["paired_comparisons"]) == 4
    assert all(
        item["governorates_compared"] == 14 for item in metadata["paired_comparisons"]
    )
    assert metadata["safeguards"]["raw_hdf5_modified"] is False
    assert any(
        "not calibration-event effects" in item.lower()
        for item in metadata["limitations"]
    )
    assert all(
        table.loc[table.month == month, "reference_month"].isna().all()
        for month in ("2024_01", "2024_05", "2024_06", "2024_07")
    )


def test_spatial_sensitivity_main_refuses_existing_output_before_reading_sources(
    tmp_path,
):
    module = load_module()
    existing = tmp_path / "already-there.json"
    existing.write_text("keep", encoding="utf-8")
    module.OUTPUTS = {"csv": existing}
    module.SOURCES = {"missing": tmp_path / "not-present.csv"}
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
    assert existing.read_text(encoding="utf-8") == "keep"
