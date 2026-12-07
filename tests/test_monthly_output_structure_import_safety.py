import importlib

import pytest


def test_monthly_output_structure_import_is_safe():
    module = importlib.import_module("scripts.audit_monthly_output_structure")
    assert callable(module.main)


def test_monthly_output_structure_refuses_existing_output(tmp_path, monkeypatch):
    module = importlib.import_module("scripts.audit_monthly_output_structure")
    monkeypatch.setattr(module, "OUT", tmp_path, raising=False)
    monkeypatch.setattr(module, "out", tmp_path, raising=False)
    existing = tmp_path / "monthly_csv_structural_audit.csv"
    existing.write_text("preserve-me", encoding="utf-8")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
    assert existing.read_text(encoding="utf-8") == "preserve-me"
