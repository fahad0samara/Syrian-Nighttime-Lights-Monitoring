import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from scripts.audit_noaa20_sdr_lut_source_crosswalk_20261206 import (
    parse_lut_filename,
    parse_lut_names,
    parse_string_attribute,
)

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_sdr_lut_source_crosswalk_2026_12_06"
)


def test_source_parser_detects_underscore_wrapped_lut_names():
    das = """Attributes {
      String source "VJ101.A2024226.0054.021.2024226060942.nc,VIIRS_J1_CAL_STATIC_LUT_v3.1.1.9_20240523_vcst.nc,VIIRS_J1_GEO_LUT_v3.1.0.3_20240503_vcst.nc";
      String history "PGE502.test.pcf";
    }"""
    source = parse_string_attribute(das, "source")
    names = parse_lut_names(source)
    assert len(names) == 2
    assert parse_lut_filename(names[0]) == ("CAL_STATIC", "v3.1.1.9_20240523")
    assert parse_lut_filename(names[1]) == ("GEO", "v3.1.0.3_20240503")


def test_crosswalk_covers_sixteen_selected_sdr_snapshots():
    with (EVIDENCE / "sdr_lut_crosswalk.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 16
    assert Counter(row["sdr_product"] for row in rows) == {"VJ102DNB": 8, "VJ103DNB": 8}
    assert all(row["source_lut_count"] for row in rows)
    assert all(row["history_pcf"].endswith(".pcf") for row in rows)


def test_all_snapshot_hashes_match_original_sdr_crosswalk():
    with (EVIDENCE / "sdr_lut_crosswalk.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        path = ROOT / row["snapshot_path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["snapshot_sha256"]


def test_noaa20_radiance_sdr_lut_transition_is_directly_observed():
    with (EVIDENCE / "sdr_lut_crosswalk.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = [
            row for row in csv.DictReader(stream) if row["sdr_product"] == "VJ102DNB"
        ]
    by_date = {row["date"]: set(row["source_lut_versions"].split(";")) for row in rows}
    assert by_date["2024-08-13"] == {"v3.1.1.9_20240523"}
    assert all(
        by_date[d] == {"v3.1.1.10_20240814"}
        for d in [
            "2024-08-31",
            "2024-09-15",
            "2024-09-18",
            "2024-09-19",
            "2024-09-20",
            "2024-09-28",
            "2024-10-11",
        ]
    )


def test_geolocation_sdr_common_and_geo_luts_are_separately_identified():
    with (EVIDENCE / "sdr_lut_files.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = [
            row for row in csv.DictReader(stream) if row["sdr_product"] == "VJ103DNB"
        ]
    common = [row for row in rows if row["lut_family"] == "CMN"]
    geo = [row for row in rows if row["lut_family"] == "GEO"]
    assert len(common) == 8 and len(geo) == 8
    assert Counter(row["lut_version"] for row in common) == {
        "v3.1.1.9_20240523": 1,
        "v3.1.1.10_20240814": 7,
    }
    assert {row["lut_version"] for row in geo} == {"v3.1.0.3_20240503"}


def test_prior_zero_lut_counter_is_documented_as_parser_false_negative():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert summary["source_attribute_parse"]["prior_counter_value"] == 0
    assert summary["source_attribute_parse"]["records_with_source_attribute"] == 16
    assert (
        "parser false negative"
        in summary["source_attribute_parse"]["prior_counter_interpretation"]
    )


def test_monthly_pge556_build_suffix_remains_unconfirmed():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert "unconfirmed" in summary["pge556_build_suffix"].lower()
    assert any(
        "do not identify the monthly PGE556" in x for x in summary["interpretation"]
    )


def test_no_raw_or_production_data_were_changed():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert summary["preservation"] == {
        "network_requests": 0,
        "raw_granules_downloaded": 0,
        "raw_DAS_snapshots_modified": False,
        "production_outputs_modified": False,
        "existing_evidence_overwritten": False,
    }
