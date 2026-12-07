import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_independent_validation_tabular_headers_20261203.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "independent_validation_tabular_headers", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_tabular_header_screen_is_import_safe_and_fail_closed():
    load_module()
    assert (
        "Refusing to overwrite independent-validation tabular header evidence"
        in SCRIPT.read_text(encoding="utf-8")
    )


def test_processed_csv_headers_do_not_identify_independent_reference_observations():
    data = load_module().build_screen()
    assert data["csv_files_scanned"] == 388
    assert data["candidate_header_file_count"] == 4
    assert data["independent_reference_term_file_count"] == 0
    assert data["snow_schema_file_count"] == 4
    assert data["read_errors"] == []
    assert data["independent_station_or_aerosol_reference_identified"] is False
    assert all(
        item["path"].startswith("data/processed/")
        for item in data["candidate_header_files"]
    )


def test_tabular_header_screen_main_refuses_existing_outputs(tmp_path):
    module = load_module()
    module.JSON_OUT = tmp_path / "existing.json"
    module.MD_OUT = tmp_path / "existing.md"
    module.MD_OUT.write_text("keep", encoding="utf-8")
    with pytest.raises(
        FileExistsError,
        match="Refusing to overwrite independent-validation tabular header evidence",
    ):
        module.main()
    assert module.MD_OUT.read_text(encoding="utf-8") == "keep"


def test_tabular_header_screen_staged_writer_publishes_complete_pair(tmp_path):
    module = load_module()
    module.CLOSURE = tmp_path
    module.JSON_OUT = tmp_path / "screen.json"
    module.MD_OUT = tmp_path / "screen.md"
    data = {
        "csv_files_scanned": 2,
        "candidate_header_files": [],
        "candidate_header_file_count": 0,
        "independent_reference_term_file_count": 0,
        "snow_schema_file_count": 0,
        "read_errors": [],
    }
    assert module.write_outputs(data) == "PUBLISHED"
    assert module.JSON_OUT.is_file()
    assert module.MD_OUT.read_text(encoding="utf-8").startswith(
        "# Local tabular-header"
    )


def test_tabular_header_screen_staged_writer_rolls_back_on_markdown_failure(
    tmp_path, monkeypatch
):
    module = load_module()
    module.CLOSURE = tmp_path
    module.JSON_OUT = tmp_path / "screen.json"
    module.MD_OUT = tmp_path / "screen.md"
    original = Path.write_text

    def fail_markdown(path, data, *args, **kwargs):
        if path.name == "screen.md" and path.parent.name.endswith(".building"):
            raise OSError("simulated Markdown write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_markdown)
    with pytest.raises(OSError, match="simulated Markdown write failure"):
        module.write_outputs(
            {
                "csv_files_scanned": 2,
                "candidate_header_files": [],
                "candidate_header_file_count": 0,
                "independent_reference_term_file_count": 0,
                "snow_schema_file_count": 0,
                "read_errors": [],
            }
        )
    assert not module.JSON_OUT.exists()
    assert not module.MD_OUT.exists()
