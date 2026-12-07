import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from scripts.audit_noaa20_opendap_spatial_subset_pilot import parse_ascii_array

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_opendap_spatial_subset_pilot_2026_12_05"
)
JSON_PATH = EVIDENCE / "noaa20_opendap_spatial_subset_pilot_2026_12_05.json"
INVENTORY_PATH = EVIDENCE / "noaa20_cmr_syria_tile_inventory_2023_01_2025_05.csv"
PATCH_PATH = EVIDENCE / "noaa20_snpp_city_patch_comparison_2023_01.csv"


def load_evidence():
    return json.loads(JSON_PATH.read_text(encoding="utf-8"))


def test_spatial_inventory_has_29_complete_months_on_syria_tiles():
    data = load_evidence()
    inventory = data["syria_tile_inventory"]
    assert inventory["granules"] == 58
    assert inventory["months"] == 29
    assert inventory["tiles"] == ["h21v05", "h22v05"]
    assert inventory["granules_per_tile"] == {"h21v05": 29, "h22v05": 29}
    assert inventory["missing_or_duplicate_month_tiles"] == []


def test_corrected_tile_pair_supersedes_previous_inventory():
    correction = load_evidence()["supersedes_previous_tile_inventory"]
    assert correction["previous_recorded_tiles"] == ["h20v05", "h21v05"]
    assert correction["corrected_syria_tiles"] == ["h21v05", "h22v05"]
    assert (
        correction["corrected_size_gb_decimal"]
        > correction["previous_recorded_size_gb_decimal"]
    )


def test_city_patch_csv_has_15000_paired_pixels_and_six_sites():
    with PATCH_PATH.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 15_000
    sites = Counter(row["site"] for row in rows)
    assert set(sites) == {
        "Damascus",
        "Aleppo",
        "Homs",
        "Raqqa",
        "Latakia",
        "Deir_ez_Zor",
    }
    assert set(sites.values()) == {2_500}


def test_noaa20_and_snpp_platform_codes_are_not_conflated():
    with PATCH_PATH.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert {int(float(row["noaa20_platform"])) for row in rows} == {1}
    assert {int(float(row["snpp_platform"])) for row in rows} == {0}


def test_patch_summaries_are_exploratory_and_platform_gate_stays_open():
    data = load_evidence()
    assert data["scientific_gate"] == "OPEN_NO_FULL_PLATFORM_COMPARABILITY_VALIDATION"
    assert data["noaa20_full_granules_downloaded"] == 0
    assert data["production_outputs_modified"] is False
    assert len(data["patch_summaries"]) == 6
    correlations = [
        item["all_valid_radiance"]["pearson_r"] for item in data["patch_summaries"]
    ]
    assert all(value is not None and 0.8 <= value <= 1.0 for value in correlations)
    assert all(
        item["all_valid_radiance"]["noaa20_median"]
        <= item["all_valid_radiance"]["snpp_median"]
        for item in data["patch_summaries"]
    )


def test_ascii_parser_reconstructs_two_dimensional_rows():
    sample = (
        "Dataset: sample.h5\n"
        "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/DNB_Platform[0], 1, 1\n"
        "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/DNB_Platform[1], 0, 1\n"
    )
    array = parse_ascii_array(sample, "DNB_Platform", (2, 2))
    np.testing.assert_array_equal(array, np.array([[1, 1], [0, 1]], dtype=float))


def test_ascii_parser_rejects_incomplete_subset():
    sample = "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/DNB_Platform[0], 1, 1\n"
    with pytest.raises(ValueError, match="Unexpected OPeNDAP shape"):
        parse_ascii_array(sample, "DNB_Platform", (2, 2))
