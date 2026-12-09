import hashlib
import json
import pandas as pd
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data/raw/new_study_2026").is_dir()
    or not (Path(__file__).resolve().parents[1] / "outputs/new_study_2026").is_dir(),
    reason="Private October 2026 evidence is excluded from public source clones.",
)


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/readiness/project_closure_2026_11"
META = BASE / "noaa20_vnp46a3_monthly_opendap_metadata_crosswalk_2026_12_07"
PIP = BASE / "pip_threshold_release_decision_2026_12_07"


def test_noaa20_monthly_metadata_crosswalk_58_of_58():
    summary = json.loads((META / "summary.json").read_text(encoding="utf-8"))
    rows = pd.read_csv(META / "monthly_pge_metadata_crosswalk.csv")
    assert (
        summary["status"]
        == "PASS_58_OF_58_MONTHLY_NOAA20_METADATA_RETRIEVED_AND_PAIRED"
    )
    assert summary["scope"]["records"] == 58
    assert summary["scope"]["DAS_requests"] == 58
    assert summary["scope"]["full_HDF5_downloads"] == 0
    assert summary["noaa20_attribute_counts"]["PGE_Name"] == {"PGE556": 58}
    assert summary["noaa20_attribute_counts"]["PGEVersion"] == {"2.0.5": 58}
    assert summary["noaa20_attribute_counts"]["AlgorithmVersion"] == {
        "NPP_PR46A3 2.0.0": 58
    }
    assert summary["noaa20_attribute_counts"]["ProcessVersion"] == {"002": 58}
    assert summary["paired_snpp"]["matched_records"] == 58
    assert rows["noaa20_snpp_pge_match"].astype(str).str.lower().eq("true").all()
    assert rows["build_suffix_mentions"].fillna("").eq("[]").all()
    assert len(rows[["month", "tile"]].drop_duplicates()) == 58
    for row in rows.itertuples():
        das = META / (row.granule_id + ".das")
        assert das.is_file()
        assert hashlib.sha256(das.read_bytes()).hexdigest() == row.das_sha256


def test_pip_threshold_release_policy_is_explicit_and_non_destructive():
    decision = json.loads((PIP / "decision.json").read_text(encoding="utf-8"))
    assert (
        decision["status"] == "RESOLVED_RELEASE_POLICY_NO_SINGLE_THRESHOLD_DESIGNATED"
    )
    assert decision["thresholds_nw_cm2_sr"] == [
        0.1,
        0.25,
        0.5,
        1.0,
        1.5,
        2.0,
        3.0,
        5.0,
        10.0,
    ]
    assert decision["preservation"]["original_outputs_modified"] is False
    assert decision["preservation"]["single_threshold_selected"] is False
    assert decision["coverage"]["smallest_governorate_pixels"] == 652
