import importlib


def test_snow_covered_layer_audit_import_is_side_effect_free():
    module = importlib.import_module("scripts.audit_snow_covered_layer_29_months")

    assert callable(module.main)
    assert (module.ROOT / "scripts").is_dir()
    assert (module.ROOT / "README.md").is_file()
    assert len(module.OUTPUTS) == 2
    assert all(
        path.name.startswith("snow_covered_layer_29_month_audit")
        for path in module.OUTPUTS
    )
