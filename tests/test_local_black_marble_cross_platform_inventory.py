import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "black_marble_cross_platform_inventory_2026_12_05_v10"
)
JSON_PATH = EVIDENCE / "black_marble_cross_platform_inventory.json"
CSV_PATH = EVIDENCE / "snpp_vnp46a3_local_file_inventory.csv"


def load():
    return json.loads(JSON_PATH.read_text(encoding="utf-8"))


def test_local_snpp_monthly_archive_has_29_months_and_both_syria_tiles():
    data = load()
    snpp = data["snpp_vnp46a3"]
    assert snpp["files"] == 58
    assert snpp["months"] == 29
    assert (snpp["month_start"], snpp["month_end"]) == ("2023-01", "2025-05")
    assert snpp["all_months_have_both_syria_tiles"] is True
    assert snpp["collection_versions"] == {"002": 58}
    assert snpp["pge_versions"] == {"2.0.5": 58}
    assert snpp["platforms"] == {"SUOMI-NPP": 58}
    assert snpp["metadata_or_sds_errors"] == []
    assert snpp["tile_coverage_errors"] == []


def test_no_local_noaa20_products_are_present_and_gate_stays_open():
    data = load()
    assert data["local_noaa20_official_hdf5"] == {
        "VJ146A1": {"count": 0, "files": []},
        "VJ146A2": {"count": 0, "files": []},
        "VJ146A3": {"count": 0, "files": []},
    }
    npz = data["local_noaa20_syria_npz_subsets"]
    assert npz["files"] == 58
    assert npz["months"] == 29
    assert npz["all_58_npz_hashes_verified_by_prior_independent_audit"] is True
    assert npz["local_hash_and_shape_errors"] == []
    assert npz["total_pixel_months"] == 66_816_000
    assert npz["full_granule_downloads"] == 0
    assert data["cross_platform_empirical_comparison"] == (
        "EXISTS_ON_58_REGIONAL_NPZ_SUBSETS_NOT_HARMONIZED"
    )
    assert data["scientific_gate"] == (
        "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION"
    )


def test_inputpointer_a1_a2_date_differences_are_reported_not_misclassified():
    data = load()["snpp_vnp46a3"]
    assert data["monthly_files_with_a1_a2_input_date_differences"] == 12
    assert data["a1_pointer_only_date_references"] == 18
    assert data["a2_pointer_only_date_references"] == 0
    assert data["a1_pointer_only_unique_dates"] == [
        "2023207",
        "2023208",
        "2023306",
        "2024031",
        "2024198",
        "2024206",
        "2024211",
        "2024271",
        "2024311",
    ]
    assert (
        data[
            "numberofinputgranules_is_reported_but_not_assumed_equal_to_raw_inputpointer_token_count"
        ]
        is True
    )
    with CSV_PATH.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    mismatches = [row for row in rows if row["input_pointer_dates_match"] == "False"]
    assert len(rows) == 58
    assert len(mismatches) == 12
    assert all(row["vnp46a2_dates_not_in_a1"] == "" for row in mismatches)


def test_existing_paired_pixel_audit_reports_bias_without_claiming_harmonization():
    comparison = load()["existing_cross_platform_pixel_comparison"]
    pooled = comparison["pooled_all_valid_radiance"]
    qa0 = comparison["pooled_qa0_radiance"]
    assert pooled["n"] == 66_786_526
    assert pooled["pearson_r"] == 0.8901783164263976
    assert pooled["bias_noaa20_minus_snpp"] == -0.13756774774178496
    assert pooled["mae"] == 0.24371114232676508
    assert qa0["n"] == 66_542_007
    assert qa0["bias_noaa20_minus_snpp"] == -0.136794361033508
    assert comparison["scientific_gate"] == (
        "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION"
    )


def test_inventory_is_read_only_and_does_not_claim_harmonization():
    data = load()
    assert data["raw_inputs_modified"] is False
    assert data["production_outputs_modified"] is False
    assert data["downloads"] is False
    assert data["license_terms_accepted"] is False
    assert data["release_status"] == "PARTIALLY_COMPLETE"
