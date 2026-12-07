import importlib
import sys


def test_viirs_spatial_pilot_parity_import_does_not_scan_months(monkeypatch):
    from pathlib import Path

    calls = []
    original = Path.iterdir

    def tracked_iterdir(self):
        calls.append(self)
        return original(self)

    monkeypatch.setattr(Path, "iterdir", tracked_iterdir)
    sys.modules.pop("scripts.audit_viirs_spatial_pilot_parity", None)

    module = importlib.import_module("scripts.audit_viirs_spatial_pilot_parity")

    assert callable(module.main)
    assert calls == []
