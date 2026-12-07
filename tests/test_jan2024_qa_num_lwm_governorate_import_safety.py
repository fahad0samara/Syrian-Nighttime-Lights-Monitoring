import importlib
import pytest


def test_jan2024_qa_num_lwm_governorate_import_is_safe():
    module = importlib.import_module("scripts.audit_jan2024_qa_num_lwm_governorate")
    assert callable(module.main)


def test_jan2024_qa_num_lwm_governorate_refuses_existing_output(tmp_path, monkeypatch):
    module = importlib.import_module("scripts.audit_jan2024_qa_num_lwm_governorate")
    monkeypatch.setattr(module, "OUT", tmp_path)
    existing = tmp_path / "jan2024_qa_num_lwm_governorate.csv"
    existing.write_text("preserve-me", encoding="utf-8")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
    assert existing.read_text(encoding="utf-8") == "preserve-me"
