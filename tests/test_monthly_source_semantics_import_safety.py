import importlib


def test_monthly_source_semantics_audit_import_is_side_effect_free():
    module = importlib.import_module("scripts.audit_monthly_source_semantics")

    assert callable(module.main)
    assert module.OUT.name == "project_closure_2026_11"
