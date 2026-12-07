from __future__ import annotations
import importlib.util
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "apply_safe_source_corrections.py"


def load_module():
    spec = importlib.util.spec_from_file_location("safe_source_corrections", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(m)
    return m


def test_import_does_not_create_backup_or_scan_scripts(monkeypatch):
    def forbidden(*a, **k):
        pytest.fail("Import attempted backup creation or source scan")

    monkeypatch.setattr(Path, "mkdir", forbidden)
    monkeypatch.setattr(Path, "glob", forbidden)
    m = load_module()
    assert callable(m.main)


def test_existing_backup_directory_blocks_before_source_scan(tmp_path, monkeypatch):
    m = load_module()

    def forbidden(*a, **k):
        raise AssertionError("Source scan occurred before backup preflight")

    monkeypatch.setattr(m, "BACK", tmp_path)
    monkeypatch.setattr(m, "SCRIPTS", tmp_path)
    monkeypatch.setattr(Path, "glob", forbidden)
    with pytest.raises(
        FileExistsError, match="Refusing to reuse existing correction backup directory"
    ):
        m.main()
