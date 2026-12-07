import importlib
import sys


def test_inspect_boundaries_import_does_not_read_boundary_files(monkeypatch):
    import geopandas as gpd

    calls = []
    monkeypatch.setattr(gpd, "read_file", lambda *args, **kwargs: calls.append(args))
    sys.modules.pop("scripts.inspect_boundaries", None)

    module = importlib.import_module("scripts.inspect_boundaries")

    assert callable(module.main)
    assert calls == []
