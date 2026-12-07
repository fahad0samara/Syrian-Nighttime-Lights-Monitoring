import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/pge_provenance_crosswalk_2026_12_05"
)


def load():
    return json.loads(
        (OUTPUT / "noaa20_pge_provenance_crosswalk.json").read_text(encoding="utf-8")
    )


def test_pge_crosswalk_covers_all_58_paired_granules():
    result = load()
    assert result["scope"]["tile_month_pairs"] == 58
    assert len(result["rows"]) == 58
    assert len({(row["month"], row["tile"]) for row in result["rows"]}) == 58
    assert all(
        row["noaa20_produced_after_pge_2_0_5_implementation"] for row in result["rows"]
    )
    assert all(
        row["snpp_produced_after_pge_2_0_5_implementation"] for row in result["rows"]
    )


def test_snpp_pge_2_0_5_is_confirmed_by_each_local_hdf_metadata_record():
    result = load()
    assert result["snpp_local_hdf_metadata"]["pge_version_counts"] == {"2.0.5": 58}
    assert result["snpp_local_hdf_metadata"]["pge_name_counts"] == {"PGE556": 58}
    assert result["interpretation"]["snpp_pge_2_0_5_confirmed_in_hdf_metadata"] is True
    assert (
        result["snpp_local_hdf_metadata"]["build_suffix_2_0_5_0_vs_2_0_5_1_exposed"]
        is False
    )


def test_noaa20_pge_and_lwm_fix_subbuild_are_not_overclaimed():
    result = load()
    assert result["noaa20_cmr_inventory"]["pge_version_exposed"] is False
    assert result["interpretation"]["noaa20_pge_2_0_5_confirmed_per_granule"] is False
    assert (
        result["interpretation"][
            "noaa20_pge_2_0_5_supported_by_reprocessing_timeline_only"
        ]
        is True
    )
    assert (
        result["interpretation"]["pge_2_0_5_subbuild_1_lwm_fix_confirmed_per_granule"]
        is False
    )
    assert (
        result["interpretation"]["calibration_lut_version_confirmed_per_granule"]
        is False
    )


def test_provenance_crosswalk_preserves_all_inputs_and_production_outputs():
    result = load()
    interpretation = result["interpretation"]
    assert interpretation["raw_inputs_modified"] is False
    assert interpretation["production_outputs_modified"] is False
    assert interpretation["granules_downloaded"] == 0
    assert interpretation["credentials_used"] is False
    assert (
        interpretation["platform_comparability_gate"]
        == "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION"
    )
