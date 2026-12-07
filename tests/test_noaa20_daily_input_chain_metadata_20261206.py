import csv
import json
import hashlib
from pathlib import Path


from scripts.audit_noaa20_daily_input_chain_metadata_20261206 import parse_attrs

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_daily_input_chain_metadata_2026_12_06"
)


def test_parse_attrs_reads_sensor_zenith_valid_range():
    das = """Attributes {
      /Data%20Fields/Sensor_Zenith {
        Int32 valid_min -9000;
        Int32 valid_max 9000;
      }
      String PGE_Name "PGE554";
      String PGEVersion "2.0.12";
      String AlgorithmVersion "NPP_PRDNBdaily 1.0.2";
    }"""
    parsed = parse_attrs(das)
    assert parsed["sensor_zenith_valid_min_raw"] == "-9000"
    assert parsed["sensor_zenith_valid_max_raw"] == "9000"
    assert parsed["pge_version"] == ["2.0.12"]


def test_a1_pge_transition_matches_nasa_metadata_change():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    transition = summary["a1_transition"]
    assert transition["2024-09-18"] == "2.0.12"
    assert transition["2024-09-19"] == "2.0.13"
    assert transition["sensor_zenith_valid_min_raw_2024_09_18"] == -9000
    assert transition["sensor_zenith_valid_min_raw_2024_09_19"] == 0
    assert transition["sensor_zenith_scale_factor"] == 0.01


def test_a2_sampled_version_is_stable():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert summary["a2_sampled_versions"] == ["2.0.4"]


def test_historical_lut_counter_is_superseded_and_data_are_unchanged():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert (
        summary["sdr_records_with_lut_mentions"] == 0
    )  # historical false-negative counter
    snapshot = (
        ROOT
        / "data/readiness/project_closure_2026_11/noaa20_daily_input_chain_metadata_2026_12_06/sdr_das_snapshots/VJ102DNB.A2024226.0054.021.2024226064852.nc.das"
    )
    parsed = parse_attrs(snapshot.read_text(encoding="utf-8"))
    assert any("_LUT_" in item for item in parsed["lut_mentions"])
    assert summary["raw_granules_downloaded"] == 0
    assert summary["raw_inputs_modified"] is False
    assert summary["production_outputs_modified"] is False


def test_snapshot_hashes_match_crosswalks():
    for filename in ["daily_input_metadata.csv", "sdr_input_metadata.csv"]:
        with (EVIDENCE / filename).open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        assert rows
        for row in rows:
            snapshot = ROOT / row["snapshot_path"]
            assert (
                hashlib.sha256(snapshot.read_bytes()).hexdigest() == row["das_sha256"]
            )
