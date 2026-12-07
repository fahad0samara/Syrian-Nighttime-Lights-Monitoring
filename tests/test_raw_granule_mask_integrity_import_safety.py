"""Importing the raw-granule audit must not touch source data or outputs."""

import importlib


def test_import_is_side_effect_free():
    module = importlib.import_module("scripts.audit_raw_granule_mask_integrity")
    assert callable(module.main)
    assert module.RAW.name == "rasters"
    assert module.CSV_OUT.name == "raw_granule_mask_integrity_audit.csv"
    assert module.JSON_OUT.name == "raw_granule_mask_integrity_audit.json"
