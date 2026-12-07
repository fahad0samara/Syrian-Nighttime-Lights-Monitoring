import json

import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "synop_snow_ice_code_semantics_reconciliation_2026_12_05_v2"
    / "synop_snow_ice_code_semantics_reconciliation.json"
)


def load():
    if not EVIDENCE.is_file():
        pytest.skip("local SYNOP evidence is not published in the source clone")
    return json.loads(EVIDENCE.read_text(encoding="utf-8-sig"))


def test_wmo_synop_eprime_ice_semantics_are_explicit():
    data = load()
    assert data["record_count"] == 3
    assert data["reconciliation"]["synop_eprime_zero_records"] == 3
    assert data["official_code_semantics"]["wmo_eprime_table"].startswith(
        "Code Table 0975; E-prime 0 means ground predominantly covered by ice"
    )
    assert data["official_code_semantics"]["wmo_sss"] == (
        "Snow depth or thickness of ice cover, in centimetres."
    )


def test_isd_aj1_trace_condition_conflicts_with_positive_depth():
    data = load()
    assert (
        data["reconciliation"]["aj1_trace_condition_records_with_positive_depth"] == 3
    )
    assert data["reconciliation"]["aj1_depth_matches_synop_sss"] is True
    assert data["reconciliation"]["numeric_depths_cm"] == [39, 39, 87]
    assert all(
        r["aj1_condition_code"] == "3"
        and r["aj1_depth_cm"] > 0
        and r["aj1_quality_code"] == "1"
        for r in data["records"]
    )


def test_source_traceable_records_are_not_promoted_to_snow_ground_truth():
    data = load()
    assert data["decision"] == "RETAIN_AS_SOURCE_TRACEABLE_BUT_NOT_SNOW_GROUND_TRUTH"
    assert data["independent_snow_validation"] == "OPEN_NOT_INDEPENDENTLY_VALIDATED"
    assert data["raw_inputs_modified"] is False
    assert data["production_outputs_modified"] is False
    assert data["downloads"] is False
    assert data["license_terms_accepted"] is False
    assert len(data["sources"]) == 2
