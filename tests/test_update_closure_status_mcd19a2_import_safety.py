from __future__ import annotations
import importlib.util
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "update_closure_status_mcd19a2_range_discrepancy.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "update_mcd19a2_closure_status", SCRIPT
    )
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(m)
    return m


def test_import_does_not_read_or_write_closure_status(monkeypatch):
    def forbidden(*a, **k):
        pytest.fail("Import attempted closure status/evidence I/O")

    monkeypatch.setattr(Path, "read_text", forbidden)
    monkeypatch.setattr(Path, "write_text", forbidden)
    monkeypatch.setattr(Path, "is_file", forbidden)
    m = load_module()
    assert callable(m.main)


def test_existing_status_backup_blocks_before_any_mutation(tmp_path, monkeypatch):
    m = load_module()
    status = tmp_path / "closure_status.json"
    evidence = tmp_path / "evidence.json"
    backup = (
        tmp_path
        / "closure_status.json.20261203_pre_mcd19a2_range_discrepancy_update.bak"
    )
    status.write_text("original")
    evidence.write_text("{}")
    monkeypatch.setattr(m, "STATUS", status)
    monkeypatch.setattr(m, "EVIDENCE", evidence)
    backup.write_text("protected")
    with pytest.raises(
        FileExistsError, match="Refusing to overwrite closure-status backup"
    ):
        m.main()
    assert status.read_text() == "original" and backup.read_text() == "protected"
