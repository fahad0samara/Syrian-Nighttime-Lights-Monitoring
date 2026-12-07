import importlib.util
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "audit_aeronet_migal_maiac_collocation_20261205.py"
)
SPEC = importlib.util.spec_from_file_location("aeronet_migal_maiac_audit", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def test_mcd19a2_qa_decoder_identifies_best_clear_land_background():
    decoded = MODULE.decode_mcd19a2_qa(1)
    assert decoded["cloud_mask"] == 1
    assert decoded["land_water_snow_mask"] == 0
    assert decoded["aod_quality"] == 0
    assert decoded["aerosol_model"] == 0
    assert decoded["best_clear_land"] is True


def test_mcd19a2_qa_decoder_does_not_accept_cloudy_or_non_best_pixels():
    cloudy = MODULE.decode_mcd19a2_qa(3)
    non_best = MODULE.decode_mcd19a2_qa(1 | (1 << 8))
    assert cloudy["best_clear_land"] is False
    assert non_best["best_clear_land"] is False


def test_angstrom_adjustment_converts_500nm_to_550nm():
    actual = MODULE.angstrom_adjust_aod(0.2, 1.0)
    assert abs(actual - (0.2 * (550 / 500) ** -1.0)) < 1e-12


def test_angstrom_adjustment_rejects_invalid_values():
    import pytest

    with pytest.raises(ValueError):
        MODULE.angstrom_adjust_aod(-0.1, 1.0)
    with pytest.raises(ValueError):
        MODULE.angstrom_adjust_aod(0.1, float("nan"))


def test_metadata_time_parser_reads_utc_orbit_intervals():
    metadata = (
        "GRANULEBEGINNINGDATETIME\n"
        'VALUE = ("2023-01-07T08:00:00.000000Z")\n'
        "END_OBJECT\n"
    )
    result = MODULE.extract_metadata_times(metadata, "GRANULEBEGINNINGDATETIME")
    assert result == [MODULE.dt.datetime(2023, 1, 7, 8, 0, 0)]


def test_coarse_mode_comparison_reports_correlations_only():
    result = MODULE._correlation_only([0.1, 0.2, 0.3], [0.05, 0.1, 0.2])
    assert result["n"] == 3
    assert result["spearman_rho"] == 1.0
    assert "rmse" not in result
    assert "bias_maiac_minus_aeronet" not in result


def test_coarse_mode_comparison_rejects_mismatched_vectors():
    import pytest

    with pytest.raises(ValueError):
        MODULE._correlation_only([0.1, 0.2], [0.1])
