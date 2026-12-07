import importlib
import pytest


def test_qa_num_metadata_distribution_29_months_import_is_safe():
    module = importlib.import_module(
        "scripts.audit_qa_num_metadata_distribution_29_months"
    )
    assert callable(module.main)


def test_qa_num_metadata_distribution_29_months_refuses_existing_output(
    tmp_path, monkeypatch
):
    module = importlib.import_module(
        "scripts.audit_qa_num_metadata_distribution_29_months"
    )
    monkeypatch.setattr(module, "OUT", tmp_path)
    existing = tmp_path / "qa_num_metadata_and_distribution_29_months.csv"
    existing.write_text("preserve-me", encoding="utf-8")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
    assert existing.read_text(encoding="utf-8") == "preserve-me"
