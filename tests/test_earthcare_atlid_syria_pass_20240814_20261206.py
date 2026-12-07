import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT / "data/readiness/project_closure_2026_11/"
    "earthcare_atlid_syria_pilot_2026_12_06"
)
AUDIT = EVIDENCE / "earthcare_atlid_syria_pass_20240814_audit_20261206.json"


def test_earthcare_pass_integrity_and_spatial_counts():
    report = json.loads(AUDIT.read_text(encoding="utf-8"))

    assert report["integrity"]["status"] == "PASS"
    assert report["integrity"]["products_verified"] == 3
    assert report["products"]["feature_mask"]["profiles_inside_syria"] == 1165
    assert report["products"]["feature_mask"]["profiles_inside_by_governorate"] == {
        "Al-Hasakeh": 589,
        "Deir-ez-Zor": 576,
    }
    assert report["products"]["aerosol"]["profiles_inside_syria"] == 320
    assert report["products"]["top_cloud"]["profiles_inside_syria"] == 320


def test_earthcare_dust_classification_and_qa_are_explicit():
    report = json.loads(AUDIT.read_text(encoding="utf-8"))

    aerosol = report["atl_aerosol_dust"]
    assert aerosol["class_code"] == 1
    assert aerosol["profiles_with_dust"] == 53
    assert aerosol["dust_bins"] == 366
    assert aerosol["quality_status_counts"] == {"0": 366}
    assert aerosol["extended_data_quality_status_counts"] == {"0": 366}

    top_cloud = report["atl_top_cloud"]
    assert top_cloud["class_code"] == 10
    assert top_cloud["dust_bins"] == 254
    assert top_cloud["aer_tc_same_grid_dust_bin_overlap"] == 2


def test_earthcare_pilot_does_not_claim_viirs_causality_or_release_completion():
    report = json.loads(AUDIT.read_text(encoding="utf-8"))

    assert report["interpretation"]["release_gate"] == "PARTIALLY_COMPLETE"
    limitations = report["interpretation"]["limitations"]
    assert any("No same-pixel, same-time VIIRS" in item for item in limitations)
    assert any("does not establish that dust caused" in item for item in limitations)
    assert report["interpretation"]["maiac_status"] == (
        "NO_BEST_QUALITY_DUST_CLASS_IN_NEAREST_12_05_UTC_PASS"
    )
