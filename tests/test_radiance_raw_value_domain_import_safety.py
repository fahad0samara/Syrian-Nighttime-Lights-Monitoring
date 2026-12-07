import importlib

import pytest


def test_radiance_raw_value_domain_import_is_safe():
    module = importlib.import_module("scripts.audit_radiance_raw_value_domain")
    assert callable(module.main)


def test_radiance_raw_value_domain_refuses_existing_output(tmp_path, monkeypatch):
    module = importlib.import_module("scripts.audit_radiance_raw_value_domain")
    monkeypatch.setattr(module, "OUT", tmp_path, raising=False)
    monkeypatch.setattr(module, "out", tmp_path, raising=False)
    existing = tmp_path / "radiance_raw_value_domain_audit.csv"
    existing.write_text("preserve-me", encoding="utf-8")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
    assert existing.read_text(encoding="utf-8") == "preserve-me"
