import importlib

import pytest


def test_jan2024_qa1_spatial_concentration_import_is_side_effect_free():
    module = importlib.import_module("scripts.audit_jan2024_qa1_spatial_concentration")
    assert callable(module.main)
    assert module.TARGETS == {"SY05", "SY06", "SY10"}


def test_jan2024_qa1_spatial_concentration_refuses_existing_output(
    tmp_path, monkeypatch
):
    module = importlib.import_module("scripts.audit_jan2024_qa1_spatial_concentration")
    monkeypatch.setattr(module, "OUT", tmp_path)
    existing = tmp_path / "jan2024_qa1_spatial_summary.json"
    existing.write_text("preserve-me", encoding="utf-8")

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()

    assert existing.read_text(encoding="utf-8") == "preserve-me"
