import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from scripts.audit_noaa20_sdr_lut_full_inputpointer_crosswalk_20261206 import (
    parse_lut_filename,
    parse_lut_names,
    parse_string_attribute,
)

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_sdr_lut_full_inputpointer_crosswalk_2026_12_06"
)


def test_source_parser_extracts_j1_lut_filenames_from_das_source_attribute():
    das = """Attributes {
      String source "VJ101.A2024226.0054.021.2024226060942.nc,VIIRS_J1_CAL_STATIC_LUT_v3.1.1.9_20240523_vcst.nc,VIIRS_J1_GEO_LUT_v3.1.0.3_20240503_vcst.nc";
      String history "PGE502.test.pcf";
    }"""
    names = parse_lut_names(parse_string_attribute(das, "source"))
    assert len(names) == 2
    assert parse_lut_filename(names[0]) == ("CAL_STATIC", "v3.1.1.9_20240523")
    assert parse_lut_filename(names[1]) == ("GEO", "v3.1.0.3_20240503")


def test_all_52_unique_daily_inputpointer_sdr_references_are_reconciled():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    with (EVIDENCE / "sdr_lut_crosswalk.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert summary["unique_DNB_SDR_references"] == 52
    assert len(rows) == 52
    assert len({row["granule_id"] for row in rows}) == 52
    assert Counter(row["sdr_product"] for row in rows) == {
        "VJ102DNB": 26,
        "VJ103DNB": 26,
    }
    assert summary["all_52_inputpointer_ids_reconciled"] is True


def test_all_metadata_requests_succeeded_and_existing_snapshots_were_reused():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert summary["previously_inspected_snapshots_reused"] == 16
    assert summary["new_DAS_metadata_requests"] == 36
    assert summary["new_DAS_metadata_requests_succeeded"] == 36
    with (EVIDENCE / "sdr_lut_crosswalk.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert Counter(row["http_status"] for row in rows) == {"200": 52}


def test_all_52_das_snapshot_hashes_verify():
    with (EVIDENCE / "sdr_lut_crosswalk.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        snapshot = ROOT / row["snapshot_path"]
        assert (
            hashlib.sha256(snapshot.read_bytes()).hexdigest() == row["snapshot_sha256"]
        )


def test_all_vj102dnb_sdrs_name_five_j1_calibration_lut_families():
    with (EVIDENCE / "sdr_lut_crosswalk.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = [
            row for row in csv.DictReader(stream) if row["sdr_product"] == "VJ102DNB"
        ]
    assert len(rows) == 26
    assert {row["pge_name"] for row in rows} == {"PGE502"}
    assert {row["pge_version"] for row in rows} == {"3.0.30"}
    assert {int(row["source_lut_count"]) for row in rows} == {5}
    assert all("CAL_STATIC" in row["source_lut_families"] for row in rows)
    assert all("CAL_DNB_DYNAMIC" in row["source_lut_families"] for row in rows)


def test_vj102dnb_lut_transition_is_consistent_across_all_references():
    with (EVIDENCE / "sdr_lut_files.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = [
            row for row in csv.DictReader(stream) if row["sdr_product"] == "VJ102DNB"
        ]
    for family in [
        "CAL_STATIC",
        "CAL_RSB_DYNAMIC",
        "CAL_DNB_DYNAMIC",
        "CAL_STRAYLIGHT_DYNAMIC",
        "CMN",
    ]:
        versions = Counter(
            row["lut_version"] for row in rows if row["lut_family"] == family
        )
        assert versions == {"v3.1.1.9_20240523": 3, "v3.1.1.10_20240814": 23}


def test_vj103dnb_common_and_geolocation_lut_lineages_are_separate():
    with (EVIDENCE / "sdr_lut_files.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = [
            row for row in csv.DictReader(stream) if row["sdr_product"] == "VJ103DNB"
        ]
    common = [row for row in rows if row["lut_family"] == "CMN"]
    geo = [row for row in rows if row["lut_family"] == "GEO"]
    assert Counter(row["lut_version"] for row in common) == {
        "v3.1.1.9_20240523": 3,
        "v3.1.1.10_20240814": 23,
    }
    assert len(geo) == 26
    assert {row["lut_version"] for row in geo} == {"v3.1.0.3_20240503"}


def test_all_sdr_rows_have_source_luts_and_processing_history():
    with (EVIDENCE / "sdr_lut_crosswalk.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert all(int(row["source_lut_count"]) > 0 for row in rows)
    assert all(row["history_pcf"].endswith(".pcf") for row in rows)
    assert all(row["snapshot_sha256"] for row in rows)


def test_monthly_pge556_build_suffix_and_science_release_gate_remain_open():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert summary["release_status"] == "PARTIALLY_COMPLETE"
    assert any(
        "monthly PGE556" in x and "unconfirmed" in x.lower()
        for x in summary["scientific_boundary"]
    )


def test_no_full_granules_or_production_data_were_changed():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    preservation = summary["preservation"]
    assert preservation["full_SDR_granules_downloaded"] == 0
    assert preservation["raw_SDR_payloads_modified"] is False
    assert preservation["monthly_production_outputs_modified"] is False
    assert preservation["terms_accepted"] is False
    assert preservation["existing_evidence_overwritten"] is False
