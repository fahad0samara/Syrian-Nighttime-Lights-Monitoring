import json
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data/raw/new_study_2026").is_dir()
    or not (Path(__file__).resolve().parents[1] / "outputs/new_study_2026").is_dir(),
    reason="Private October 2026 evidence is excluded from public source clones.",
)


ROOT = Path(__file__).resolve().parents[1]
OUT = (
    ROOT
    / "outputs/new_study_2026/A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V7.json"
)
GEO_MANIFEST = (
    ROOT
    / "data/raw/new_study_2026/upstream_geolocation_swaths/UPSTREAM_DNB_GEOLOCATION_ACQUISITION_MANIFEST_OCT17_20.json"
)
L1B_MANIFEST = (
    ROOT
    / "data/raw/new_study_2026/upstream_l1b_dnb_swaths/UPSTREAM_L1B_DNB_SWATH_ACQUISITION_MANIFEST_OCT17_20.json"
)


def test_full_resolution_geolocation_and_l1b_acquisition_are_verified():
    geo = json.loads(GEO_MANIFEST.read_text(encoding="utf-8"))
    l1b = json.loads(L1B_MANIFEST.read_text(encoding="utf-8"))
    assert geo["status"] == "COMPLETE_VERIFIED"
    assert geo["expected_files"] == geo["verified_files"] == 17
    assert l1b["status"] == "COMPLETE_VERIFIED"
    assert l1b["expected_files"] == l1b["verified_files"] == 39
    assert not list((ROOT / "data/raw/new_study_2026").rglob("*.part"))


def test_a1_l1b_source_collocation_uses_edge_based_grid_registration():
    data = json.loads(OUT.read_text(encoding="utf-8"))
    assert data["status"] == "COMPLETED_DIAGNOSTIC"
    assert data["a1_granule_count"] == 16
    assert data["unique_selected_geolocation_swaths"] == 17
    assert data["a1_swath_use_count"] == 31
    assert data["candidate_raw_pixels_after_syria_and_granule_filter"] == 2_625_283
    assert data["unique_a1_grid_cells_compared"] == 2_603_262
    assert "upper/left grid-edge coordinates" in data["mapping"]
    assert "upper-left-edge binning" in data["mapping"]
    metrics = data["overall_nearest_pixel_metrics"]
    assert metrics["n"] == 2_603_262
    assert metrics["share_abs_error_le_1e_4"] > 0.994
    assert metrics["share_abs_error_le_1"] > 0.999
    assert metrics["abs_error_max"] > 300
    assert metrics["abs_error_p999"] > 0.4
    assert (
        "no correction" in data["interpretation_limit"].lower()
        or "correction" not in data["interpretation_limit"].lower()
    )
