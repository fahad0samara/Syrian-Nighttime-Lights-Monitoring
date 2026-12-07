import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def test_local_platform_and_lut_provenance_are_not_overclaimed():
    audit = json.loads(
        (BASE / "platform_lut_provenance_local_reaudit_2026_12_03.json").read_text(
            encoding="utf-8"
        )
    )
    assert audit["local_vnp46a3_granules"] == 58
    assert audit["month_tile_pair_check"]["all_29_months_have_both_tiles"] is True
    assert audit["root_attribute_distributions"]["PlatformShortName"] == {
        "SUOMI-NPP": 58
    }
    assert audit["local_pixel_platform_counts"]["noaa20"] == 0
    assert audit["local_pixel_platform_counts"]["noaa21"] == 0
    provenance = audit["reprocessing_provenance"]
    assert provenance["ReprocessingPlanned_present"] == 0
    assert provenance["ReprocessingActual_present"] == 0
    assert provenance["ScienceQualityFlag_present"] == 0
    assert provenance["LUT_or_calibration_attribute_found_in_any_HDF5_object"] is False
    assert audit["noaa20_local_pilot"]["vj146a3_granules_found"] == 0
    assert audit["conclusion"]["platform_comparability"] == "OPEN_NO_OVERLAP_DATA"
    assert audit["conclusion"]["corrected_lut_provenance"] == "OPEN_NOT_CONFIRMED"
