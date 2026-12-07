import importlib


def test_mask_rounding_audit_import_is_side_effect_free():
    module = importlib.import_module("scripts.audit_mask_rounding_semantics")

    assert callable(module.main)
    assert module.CSV_OUT.name == "mask_rounding_semantics_audit.csv"
    assert module.JSON_OUT.name == "mask_rounding_semantics_audit.json"
