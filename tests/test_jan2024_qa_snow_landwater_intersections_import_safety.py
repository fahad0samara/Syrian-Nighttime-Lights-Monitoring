import importlib

import pytest


def test_jan2024_qa_snow_landwater_import_is_safe():
    module = importlib.import_module(
        "scripts.audit_jan2024_qa_snow_landwater_intersections"
    )
    assert callable(module.main)
    assert module.OUT.name == "project_closure_2026_11"


def test_jan2024_qa_snow_landwater_refuses_existing_output(tmp_path, monkeypatch):
    module = importlib.import_module(
        "scripts.audit_jan2024_qa_snow_landwater_intersections"
    )
    monkeypatch.setattr(module, "OUT", tmp_path)
    existing = tmp_path / "jan2024_qa_snow_landwater_intersections.csv"
    existing.write_text("preserve-me", encoding="utf-8")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
    assert existing.read_text(encoding="utf-8") == "preserve-me"
