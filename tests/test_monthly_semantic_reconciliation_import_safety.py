import importlib

import pytest


def test_monthly_semantic_reconciliation_import_is_safe():
    module = importlib.import_module("scripts.audit_monthly_semantic_reconciliation")
    assert callable(module.main)


def test_monthly_semantic_reconciliation_refuses_existing_output(tmp_path, monkeypatch):
    module = importlib.import_module("scripts.audit_monthly_semantic_reconciliation")
    monkeypatch.setattr(module, "OUT", tmp_path, raising=False)
    monkeypatch.setattr(module, "out", tmp_path, raising=False)
    existing = tmp_path / "monthly_semantic_reconciliation.csv"
    existing.write_text("preserve-me", encoding="utf-8")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
    assert existing.read_text(encoding="utf-8") == "preserve-me"
