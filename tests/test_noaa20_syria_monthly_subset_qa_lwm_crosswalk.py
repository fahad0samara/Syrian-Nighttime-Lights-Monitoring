import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)


def test_qa_lwm_crosswalk_covers_all_58_tile_month_pairs():
    audit = json.loads(
        (EVIDENCE / "noaa20_syria_monthly_subset_independent_audit.json").read_text(
            encoding="utf-8"
        )
    )
    crosswalk = json.loads(
        (EVIDENCE / "noaa20_syria_monthly_subset_qa_lwm_crosswalk.json").read_text(
            encoding="utf-8"
        )
    )
    assert audit["coverage"]["verified_subset_files"] == 58
    assert crosswalk["scope"].startswith("All 58 monthly")
    assert sum(crosswalk["quality_flag_transition_counts"].values()) == 66_816_000
    assert sum(crosswalk["land_water_transition_counts"].values()) == 66_816_000


def test_qa_transition_counts_reconcile_to_independent_audit():
    audit = json.loads(
        (EVIDENCE / "noaa20_syria_monthly_subset_independent_audit.json").read_text(
            encoding="utf-8"
        )
    )
    crosswalk = json.loads(
        (EVIDENCE / "noaa20_syria_monthly_subset_qa_lwm_crosswalk.json").read_text(
            encoding="utf-8"
        )
    )
    assert (
        crosswalk["quality_transition_mismatch_total"]
        == audit["quality_flag_mismatch_pixels"]
    )
    assert (
        crosswalk["land_water_transition_mismatch_total"]
        == audit["land_water_class_mismatch_pixels"]
    )


def test_lwm_coastal_is_kept_as_separate_class():
    crosswalk = json.loads(
        (EVIDENCE / "noaa20_syria_monthly_subset_qa_lwm_crosswalk.json").read_text(
            encoding="utf-8"
        )
    )
    transitions = crosswalk["land_water_transition_counts"]
    assert "5>5" in transitions
    assert "5>1" in transitions
    assert crosswalk["radiance_by_same_quality_and_noaa20_lwm"]["lwm5_qa0"]["n"] > 0


def test_gap_filled_and_poor_quality_are_not_merged_with_qa0():
    crosswalk = json.loads(
        (EVIDENCE / "noaa20_syria_monthly_subset_qa_lwm_crosswalk.json").read_text(
            encoding="utf-8"
        )
    )
    strata = crosswalk["radiance_by_same_quality_and_noaa20_lwm"]
    assert strata["lwm1_qa0"]["n"] > 0
    assert strata["lwm1_qa1"]["n"] > 0
    assert strata["lwm1_qa2"]["n"] > 0
    assert (
        crosswalk["platform_gate"]
        == "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION"
    )


def test_audit_did_not_change_production_outputs():
    audit = json.loads(
        (EVIDENCE / "noaa20_syria_monthly_subset_independent_audit.json").read_text(
            encoding="utf-8"
        )
    )
    crosswalk = json.loads(
        (EVIDENCE / "noaa20_syria_monthly_subset_qa_lwm_crosswalk.json").read_text(
            encoding="utf-8"
        )
    )
    assert audit["production_outputs_modified"] is False
    assert crosswalk["production_outputs_modified"] is False
