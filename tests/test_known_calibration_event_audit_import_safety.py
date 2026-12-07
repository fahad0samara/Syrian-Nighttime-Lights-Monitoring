from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_known_calibration_event_2024.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "known_calibration_event_audit", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_import_is_side_effect_free(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Import attempted filesystem scanning or writing")

    monkeypatch.setattr(Path, "glob", forbidden)
    monkeypatch.setattr(Path, "mkdir", forbidden)
    monkeypatch.setattr(Path, "write_text", forbidden)
    module = load_module()
    assert callable(module.main)
    assert module.OUT.name == "project_closure_2026_11"


def test_main_refuses_existing_output_before_scanning_sources(tmp_path, monkeypatch):
    module = load_module()
    (tmp_path / "known_calibration_event_2024_vnp46a3_audit.json").write_text(
        "preserve", encoding="utf-8"
    )

    class NoSourceScan:
        def glob(self, *args, **kwargs):
            raise AssertionError("Source scan must not run when output already exists")

    monkeypatch.setattr(module, "OUT", tmp_path)
    monkeypatch.setattr(module, "RAW", NoSourceScan())
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
