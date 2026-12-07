import csv
import hashlib
import json
from pathlib import Path


from scripts.audit_noaa20_snpp_daily_pge554_crosswalk_20261206 import parse_das

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_snpp_daily_pge554_crosswalk_2026_12_06"
)


def test_parser_reads_dnb_scale_factor_and_pge():
    das = """Attributes { String PGE_Name "PGE554"; String PGEVersion "2.0.14"; /Data%20Fields/DNB_At_Sensor_Radiance { Float32 scale_factor 1.; } }"""
    parsed = parse_das(das)
    assert parsed["pge_name"] == "PGE554"
    assert parsed["pge_version"] == "2.0.14"
    assert parsed["DNB_At_Sensor_Radiance_scale_factor"] == "1."


def test_both_platforms_share_the_same_pge_transition():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert summary["records"] == 4
    assert summary["pge_versions_by_date"] == {
        "2024-11-18": ["2.0.13"],
        "2024-11-19": ["2.0.14"],
    }
    assert summary["same_pge_version_across_platforms_both_dates"] is True


def test_dnb_scale_factor_change_is_synchronized():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert summary["pre_change_scale_factor_absent_both_platforms"] is True
    assert summary["post_change_scale_factor_one_both_platforms"] is True


def test_no_raw_or_production_data_was_changed():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert summary["raw_granules_downloaded"] == 0
    assert summary["raw_inputs_modified"] is False
    assert summary["production_outputs_modified"] is False


def test_snapshot_hashes_match_crosswalk():
    with (EVIDENCE / "daily_pge554_crosswalk.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 4
    for row in rows:
        assert (
            hashlib.sha256((ROOT / row["snapshot_path"]).read_bytes()).hexdigest()
            == row["das_sha256"]
        )
