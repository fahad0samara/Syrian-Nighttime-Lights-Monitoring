from scripts.audit_merra2_hourly_syria_subset_pilot_20261206 import validate


def test_merra2_hourly_syria_subset_has_three_expected_variables():
    result = validate()
    assert result["status"] == "PASS"
    assert set(result["values_per_variable"]) == {"DUEXTTAU", "DUCMASS", "DUSMASS"}


def test_merra2_hourly_syria_subset_has_12168_scalar_values():
    result = validate()
    assert result["total_scalar_values"] == 12168


def test_merra2_hourly_syria_subset_has_4056_values_per_variable():
    result = validate()
    assert set(result["values_per_variable"].values()) == {4056}
