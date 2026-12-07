import importlib
from pathlib import Path

import pytest


def test_all_months_raw_raster_recalculation_import_is_side_effect_free():
    module = importlib.import_module(
        "scripts.audit_all_months_raw_raster_recalculation"
    )
    assert callable(module.main)
    assert module.ROOT == Path(__file__).resolve().parents[1]
    assert module.OUT == module.ROOT / "data/readiness/project_closure_2026_11"


def test_all_months_raw_raster_recalculation_refuses_existing_output(
    tmp_path, monkeypatch
):
    module = importlib.import_module(
        "scripts.audit_all_months_raw_raster_recalculation"
    )
    monkeypatch.setattr(module, "OUT", tmp_path)
    existing = tmp_path / "monthly_raw_raster_recalculation_summary_v2.csv"
    existing.write_text("preserve-me", encoding="utf-8")

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()

    assert existing.read_text(encoding="utf-8") == "preserve-me"
