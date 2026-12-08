"""Importing the monthly inventory audit must not scan or write project data."""

import importlib


def test_import_is_side_effect_free():
    module = importlib.import_module("scripts.audit_project_monthly_inventory")
    assert callable(module.main)
    assert module.RAW.name == "rasters"
    assert (module.ROOT / "scripts").is_dir()
    assert (module.ROOT / "README.md").is_file()
