from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_national_governorate_reconciliation.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "national_governorate_reconciliation_audit", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_import_is_side_effect_free(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Import attempted source scanning or output creation")

    monkeypatch.setattr(Path, "iterdir", forbidden)
    monkeypatch.setattr(Path, "mkdir", forbidden)
    monkeypatch.setattr(Path, "open", forbidden)
    monkeypatch.setattr(Path, "write_text", forbidden)
    module = load_module()
    assert callable(module.main)
    assert module.OUT.name == "project_closure_2026_11"


def test_existing_output_blocks_source_scan_and_writes(tmp_path, monkeypatch):
    module = load_module()
    protected = tmp_path / "national_governorate_reconciliation_audit.csv"
    protected.write_text("preserve", encoding="utf-8")

    def forbidden(*args, **kwargs):
        raise AssertionError("Source scan or write occurred before output preflight")

    monkeypatch.setattr(module, "OUT", tmp_path)
    monkeypatch.setattr(module, "SRC", tmp_path / "source")
    monkeypatch.setattr(Path, "iterdir", forbidden)
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
    assert protected.read_text(encoding="utf-8") == "preserve"
