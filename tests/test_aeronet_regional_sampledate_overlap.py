import importlib.util
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts/audit_aeronet_regional_maiac_sampledate_overlap_2026_12_06.py"
)
SPEC = importlib.util.spec_from_file_location(
    "aeronet_regional_sampledate_overlap", SCRIPT
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_daily_overlap_counts_are_separated_from_overpass_collocation():
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        MODULE.OUTPUT = Path(directory) / "not_created_by_build"
        audit, rows = MODULE.build_audit()
    assert audit["aeronet_format"]["AVG_parameter"] == 20
    assert audit["aeronet_daily_overlap"]["site_date_pairs"] == 46
    assert audit["aeronet_daily_overlap"]["sites_with_exact_date_overlap"] == 6
    assert audit["maiac_pixel_screen"]["valid_pixel_orbit_rows"] == 52
    assert audit["maiac_pixel_screen"]["unique_site_date_pairs_with_valid_pixel"] == 33
    assert audit["maiac_pixel_screen"]["best_clear_land_orbit_rows"] == 39
    assert audit["maiac_pixel_screen"]["dust_model_best_orbit_rows"] == 0
    assert audit["spatial_independence"]["sites_inside_syria"] == 0
    assert (
        audit["spatial_independence"]["sites_with_exact_date_overlap_within_500km"] == 5
    )
    assert (
        audit["strict_overpass_collocation"]
        == "NOT_TESTABLE_FROM_AVG20_DAILY_EXPORT; AVG10_ALL_POINTS_REQUIRED"
    )
    assert len(rows) == 52


def test_existing_output_directory_blocks_before_source_read(monkeypatch, tmp_path):
    monkeypatch.setattr(MODULE, "OUTPUT", tmp_path / "existing")
    MODULE.OUTPUT.mkdir()
    monkeypatch.setattr(MODULE, "AERONET_FILE", tmp_path / "missing.txt")
    try:
        MODULE.build_audit()
    except FileExistsError:
        pass
    else:
        raise AssertionError(
            "existing evidence directory must block before source access"
        )
