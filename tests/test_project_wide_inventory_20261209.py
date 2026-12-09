import json
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data/raw/new_study_2026").is_dir()
    or not (Path(__file__).resolve().parents[1] / "outputs/new_study_2026").is_dir(),
    reason="Private October 2026 evidence is excluded from public source clones.",
)


ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"


def test_project_wide_inventory_covers_all_major_project_roots():
    data = json.loads(
        (CLOSURE / "project_wide_inventory_2026_12_09_v9.json").read_text(
            encoding="utf-8"
        )
    )
    assert set(data["root_stats"]) == {
        "data",
        "outputs",
        "scratch",
        "docs",
        "scripts",
        "tests",
    }
    assert data["total_files_scanned"] == 12686
    assert data["raster_format_file_count"] == 3215
    assert data["new_study_2026"]["file_count"] == 206
    assert data["new_study_2026"]["hdf5_netcdf_file_count"] == 140
    assert data["release_status"] == "PARTIALLY_COMPLETE"
    assert (
        data["data_quality_findings"]["inventory_scope_note"][
            "bounded_data_roots_raster_count"
        ]
        == 3168
    )
    assert (
        data["data_quality_findings"]["inventory_scope_note"][
            "project_wide_raster_count"
        ]
        == 3215
    )


def test_new_study_hdf5_integrity_register_is_complete_and_readable():
    data = json.loads(
        (CLOSURE / "new_study_2026_hdf5_integrity_2026_12_09_v9.json").read_text(
            encoding="utf-8"
        )
    )
    assert data["file_count"] == 140
    assert data["hdf5_open_successes"] == 140
    assert data["hdf5_open_failures"] == 0
    assert len(data["files"]) == 140
    assert all(len(item["sha256"]) == 64 for item in data["files"])
    assert all(item["hdf5_open"] for item in data["files"])
    assert data["partial_downloads_remaining"] == 0
    assert data["resumed_partial_downloads_completed"] == 3


def test_aeronet_reprocessed_summary_masks_all_fill_values():
    path = (
        ROOT
        / "data/interim/aeronet_sda20_eastern_med_2023_2025_v2/aeronet_sda20_regional_summary_2023_2025.json"
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["missing_sentinel_counts"]["coarse_mode_aod_500nm"] == 6
    assert (
        data["negative_value_counts_after_sentinel_mask"]["coarse_mode_aod_500nm"] == 0
    )
    for site in data["site_inventory"]:
        assert (
            site["mean_coarse_mode_aod_all_nonmissing"] is None
            or site["mean_coarse_mode_aod_all_nonmissing"] >= 0
        )


def test_historical_manifest_v451_remains_integrity_valid():
    import hashlib

    manifest_path = CLOSURE / "closure_artifacts_manifest_2026_12_09_v451.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sidecar = (
        Path(str(manifest_path) + ".sha256").read_text(encoding="ascii").split()[0]
    )
    assert manifest["version"] == 451
    assert (
        manifest["entries"] == manifest["file_count"] == len(manifest["files"]) == 5131
    )
    assert hashlib.sha256(manifest_path.read_bytes()).hexdigest() == sidecar
    paths = [item["path"] for item in manifest["files"]]
    assert len(paths) == len(set(paths))
    assert all(not Path(item).is_absolute() for item in paths)
    assert all((ROOT / item["path"]).is_file() for item in manifest["files"])


def test_project_study_register_covers_multiple_study_streams():
    register = (ROOT / "docs/PROJECT_STUDY_REGISTER_2026_12_09.md").read_text(
        encoding="utf-8"
    )
    new_study_readme = (ROOT / "outputs/new_study_2026/README.md").read_text(
        encoding="utf-8"
    )
    assert "99 directories" in register
    assert "29-month" in register
    assert "October 2026" in register
    assert "17 selected full-resolution geolocation swaths" in register
    assert "2,603,262" in register
    assert "EarthCARE" in register
    assert "Snow / cryosphere" in register
    assert "Aerosol / dust" in register
    assert "PARTIALLY_COMPLETE" in register
    assert "157 HDF5/NetCDF files" in new_study_readme
    assert "MOD-resolution geolocation" in new_study_readme
    assert "LICENSE_REQUIRED" in new_study_readme
    assert "No platform correction factor is justified." in new_study_readme
    assert "L1B-to-A1 source-grid diagnostic" in new_study_readme


def test_october_l1b_source_swath_acquisition_is_complete():
    manifest = json.loads(
        (
            ROOT
            / "data/raw/new_study_2026/upstream_l1b_dnb_swaths/UPSTREAM_L1B_DNB_SWATH_ACQUISITION_MANIFEST_OCT17_20.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest["status"] == "COMPLETE_VERIFIED"
    assert manifest["verified_files"] == manifest["expected_files"] == 39
    assert manifest["verified_bytes"] == 1_620_232_721
    assert manifest["free_bytes_now"] >= manifest["safety_floor_bytes"]
    assert not list(
        (ROOT / "data/raw/new_study_2026/upstream_l1b_dnb_swaths").rglob("*.part")
    )
