import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def test_mod10cm_full_local_metadata_reaudit_preserves_qa_caveats():
    audit = json.loads(
        (BASE / "mod10cm_full_local_metadata_reaudit_2026_12_03.json").read_text(
            encoding="utf-8"
        )
    )
    assert audit["granules"] == 29
    assert audit["sidecar_size_matches"] == 29
    assert audit["sidecar_sha256_matches"] == 29
    assert audit["science_quality_flags"] == {"Not Investigated": 29}
    assert audit["automatic_quality_flags"] == {"Passed": 29}
    assert audit["reprocessing_actual"] == {"reprocessed": 29}
    assert audit["reprocessing_planned"] == {"further update is anticipated": 29}
    assert "No metadata field identifies the LUT version" in audit["interpretation"]
    assert audit["safeguards"]["raw_hdf_modified"] is False
    assert audit["safeguards"]["production_snow_indicators_modified"] is False
    assert len(audit["files"]) == 29
    assert all(item["sidecar_download_sha256_matches"] for item in audit["files"])
