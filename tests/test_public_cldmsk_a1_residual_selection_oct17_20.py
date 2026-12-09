import runpy
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data/raw/new_study_2026").is_dir()
    or not (Path(__file__).resolve().parents[1] / "outputs/new_study_2026").is_dir(),
    reason="Private October 2026 evidence is excluded from public source clones.",
)


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/acquire_public_cldmsk_for_a1_residual_sample_oct17_20_v1.py"


def test_public_cldmsk_selection_covers_all_geometry_residual_swaths():
    namespace = runpy.run_path(str(SCRIPT))
    selected = namespace["build_selection"]()
    assert len(selected) == 13
    assert sum(item["residual_sample_rows"] for item in selected) == 452
    assert sum(item["bytes_expected"] for item in selected) == 673_317_282
    assert len({item["file"] for item in selected}) == 13


def test_public_cldmsk_selection_keeps_platform_mapping_explicit():
    namespace = runpy.run_path(str(SCRIPT))
    selected = namespace["build_selection"]()
    platforms = {item["product"] for item in selected}
    assert platforms == {
        "CLDMSK_L2_VIIRS_SNPP",
        "CLDMSK_L2_VIIRS_NOAA20",
    }
    assert all(
        item["url"].startswith(
            "https://ladsweb.modaps.eosdis.nasa.gov/api/v2/content/archives/allData/5200/"
        )
        for item in selected
    )
