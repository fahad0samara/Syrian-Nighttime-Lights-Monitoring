import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def test_independent_dust_snow_assessment_is_conservative_and_source_backed():
    snow = json.loads(
        (
            BASE / "mod10cm_vnp46a3_snow_crossproduct_2023_01_2025_05_summary.json"
        ).read_text(encoding="utf-8")
    )
    dust = json.loads(
        (BASE / "mcd19a2_pilot_2024_08_13_syria_summary.json").read_text(
            encoding="utf-8"
        )
    )
    platform = json.loads(
        (BASE / "snow_qa_num_platform_29_months_summary.json").read_text(
            encoding="utf-8"
        )
    )
    report = (
        BASE / "independent_dust_snow_validation_gap_assessment_2026_12_03.md"
    ).read_text(encoding="utf-8")
    assert snow["joined_rows"] == 406
    assert snow["primary_pair"]["pooled_spearman"]["n"] == 406
    assert dust["syria_dust_model_best_records"] == 6
    assert dust["syria_smoke_model_best_records"] == 0
    assert platform["platform_pixel_counts"]["noaa20"] == 0
    assert platform["platform_pixel_counts"]["noaa21"] == 0
    assert "NOT_INDEPENDENTLY_VALIDATED" in report
    assert "does not validate residual snow contamination" in report
    assert "not independently validated" in report
    assert "no terms were accepted" in report
