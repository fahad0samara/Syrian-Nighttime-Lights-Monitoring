from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_vnp46a3_inputpointer_event_overlap.py"


def load_module():
    spec = importlib.util.spec_from_file_location("vnp46a3_inputpointer_audit", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_import_is_side_effect_free(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Import attempted source scanning or directory creation")

    monkeypatch.setattr(Path, "glob", forbidden)
    monkeypatch.setattr(Path, "mkdir", forbidden)
    module = load_module()
    assert callable(module.main)
    assert module.OUT.name == "project_closure_2026_11"


def test_output_preflight_runs_before_source_scan(tmp_path, monkeypatch):
    module = load_module()
    (tmp_path / "vnp46a3_inputpointer_daily_inputs_v2.csv").write_text(
        "preserve", encoding="utf-8"
    )

    class NoSourceScan:
        def glob(self, *args, **kwargs):
            raise AssertionError("Source scan ran before output preflight")

    monkeypatch.setattr(module, "OUT", tmp_path)
    monkeypatch.setattr(module, "RAW", NoSourceScan())
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
