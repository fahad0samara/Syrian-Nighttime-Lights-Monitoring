import csv
import json
from pathlib import Path

import pytest

from scripts.audit_noaa20_opendap_global_metadata_provenance_20261206 import parse_das

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_opendap_global_metadata_provenance_2026_12_06"
)

DAS = """Attributes {
    String PGE_Name "PGE556";
    String PGEVersion "2.0.5";
    String PGENumber "556";
    String AlgorithmVersion "NPP_PR46A3 2.0.0";
    String PlatformShortName "JPSS-1";
    String ProductionTime "2025-05-27 18:08:35.000";
    String ProcessVersion "002";
    String ProcessingCenter "LandSIPS";
    String LocalGranuleID "VJ146A3.A2023001.h21v05.002.2025147180835.h5";
}"""


def test_parse_das_extracts_granule_level_provenance():
    parsed = parse_das(DAS)
    assert parsed["pge_name"] == ["PGE556"]
    assert parsed["pge_version"] == ["2.0.5"]
    assert parsed["pge_number"] == ["556"]
    assert parsed["algorithm_version"] == ["NPP_PR46A3 2.0.0"]
    assert parsed["platform_short_name"] == ["JPSS-1"]
    assert parsed["production_time"] == ["2025-05-27 18:08:35.000"]
    assert parsed["local_granule_id"] == [
        "VJ146A3.A2023001.h21v05.002.2025147180835.h5"
    ]


def test_parse_das_rejects_non_das_payload():
    with pytest.raises(ValueError, match="DAS"):
        parse_das("not a metadata response")


def test_all_58_noaa20_granules_have_verified_metadata():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert summary["inventory_records"] == summary["das_requests_successful"] == 58
    assert summary["das_requests_failed"] == 0
    assert summary["pge_version_counts"] == {"2.0.5": 58}
    assert summary["pge_name_counts"] == {"PGE556": 58}
    assert summary["production_time_matches_filename"] == 58
    assert summary["local_granule_id_exact_matches"] == 58


def test_noaa20_snpp_metadata_matches_for_all_58_pairs():
    summary = json.loads(
        (EVIDENCE / "noaa20_snpp_pge_pair_provenance.json").read_text(encoding="utf-8")
    )
    assert summary["paired_granules"] == 58
    assert all(value == 58 for value in summary["match_counts"].values())
    assert summary["both_platforms_pge_2_0_5_confirmed"] is True
    assert summary["exact_pge_build_suffix_confirmed"] is False
    assert summary["calibration_lut_identifier_confirmed"] is False


def test_snapshot_hashes_and_granule_identity_are_preserved():
    with (EVIDENCE / "noaa20_das_metadata_crosswalk.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 58
    for row in rows:
        snapshot = ROOT / row["snapshot_path"]
        payload = snapshot.read_bytes()
        import hashlib

        assert hashlib.sha256(payload).hexdigest() == row["das_sha256"]
        assert json.loads(row["local_granule_id"]) == [row["granule_id"]]
        assert row["production_time_matches_filename"] == "True"


def test_monthly_granules_postdate_pcr_25_001_but_build_suffix_remains_unconfirmed():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    paired = json.loads(
        (EVIDENCE / "noaa20_snpp_pge_pair_provenance.json").read_text(encoding="utf-8")
    )
    assert summary["pcr_25_001_implementation_date"] == "2025-03-20"
    assert summary["noaa20_records_produced_after_pcr_25_001_implementation"] == 58
    assert summary["noaa20_production_date_min"] == "2025-04-29"
    assert summary["noaa20_production_date_max"] == "2026-03-05"
    assert paired["snpp_records_produced_after_pcr_25_001_implementation"] == 58
    assert paired["both_platforms_all_granules_post_pcr_25_001_implementation"] is True
    assert (
        paired["pge_2_0_5_build_inference"]
        == "POST_IMPLEMENTATION_COMPATIBLE_UNCONFIRMED"
    )
    assert paired["exact_pge_build_suffix_confirmed"] is False
