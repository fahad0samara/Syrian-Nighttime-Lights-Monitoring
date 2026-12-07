import importlib.util
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts/audit_aeronet_allpoints_maiac_overpass_collocation_2026_12_06.py"
)
SPEC = importlib.util.spec_from_file_location(
    "aeronet_allpoints_maiac_overpass_collocation", SCRIPT
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_strict_overpass_collocation_counts_and_metrics():
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        MODULE.OUTPUT = Path(directory) / "not_created_by_build"
        audit, rows = MODULE.build_audit()
    assert audit["valid_station_pixel_orbit_candidates"] == 51
    assert audit["strict_time_matches_within_30_minutes"] == 47
    assert audit["best_clear_land_time_matches_within_30_minutes"] == 36
    assert audit["unique_best_clear_site_day_pairs"] == 24
    metrics = audit["aeronet_vs_maiac_total_aod550_unique_site_day_metrics"]
    assert metrics["n"] == 24
    assert abs(metrics["spearman_rho"] - 0.86758) < 0.005
    assert abs(metrics["mae"] - 0.06687) < 0.005
    assert audit["dust_model_best_matches"] == 0
    assert audit["spatial_independence"]["sites_inside_syria"] == 0
    assert audit["spatial_independence"]["sites_within_500km"] == 4
    assert audit["spatial_independence"]["site_days_within_500km"] == 18
    assert audit["time_threshold_sensitivity"]["15"]["time_matches"] == 44
    assert (
        audit["time_threshold_sensitivity"]["30"]["unique_best_clear_site_day_pairs"]
        == 24
    )
    assert audit["time_threshold_sensitivity"]["60"]["time_matches"] == 49
    assert len(rows) == 51


def test_existing_output_directory_blocks_before_source_read(monkeypatch, tmp_path):
    monkeypatch.setattr(MODULE, "OUTPUT", tmp_path / "existing")
    MODULE.OUTPUT.mkdir()
    monkeypatch.setattr(MODULE, "AERONET_CSV", tmp_path / "missing.csv")
    try:
        MODULE.build_audit()
    except FileExistsError:
        pass
    else:
        raise AssertionError(
            "existing evidence directory must block before source access"
        )


def test_mcd19a2_aod_qa_model_bits_distinguish_background_and_dust():
    background = MODULE.decode_qa(1 | (0 << 3) | (0 << 8) | (0 << 13))
    dust = MODULE.decode_qa(1 | (0 << 3) | (0 << 8) | (2 << 13))
    assert background["model"] == 0
    assert dust["model"] == 2
    assert background["best_clear_land"] is True
    assert dust["best_clear_land"] is True


def test_best_clear_land_rejects_nonclear_or_nonbest_quality():
    cloudy = MODULE.decode_qa(2 | (0 << 3) | (0 << 8) | (0 << 13))
    research_quality = MODULE.decode_qa(1 | (0 << 3) | (11 << 8) | (0 << 13))
    assert cloudy["best_clear_land"] is False
    assert research_quality["best_clear_land"] is False
