import importlib
import sys


def test_reconcile_snow_summaries_import_has_no_file_io(monkeypatch):
    import pathlib

    calls = []
    original = pathlib.Path.open

    def tracked_open(self, *args, **kwargs):
        calls.append(self)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "open", tracked_open)
    sys.modules.pop("scripts.reconcile_snow_covered_summaries", None)

    module = importlib.import_module("scripts.reconcile_snow_covered_summaries")

    assert callable(module.main)
    assert calls == []
