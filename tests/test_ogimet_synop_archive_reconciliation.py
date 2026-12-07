import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = (
    ROOT
    / "data/readiness/project_closure_2026_11/ogimet_synop_archive_reconciliation_2026_12_05"
    / "ogimet_synop_archive_reconciliation_2026_12_05.json"
)


def test_raw_synop_reports_and_section_positions_are_preserved():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    hama, hama_repeat, damascus = data["records"]
    assert hama["raw_group_4Esss"] == "40039"
    assert hama["group_position"].startswith("Section 3")
    assert hama_repeat["date_utc"] == "2023-11-19T00:00:00"
    assert hama_repeat["raw_group_4Esss"] == "40039"
    assert hama_repeat["GSOD_SNDP_inches"] is None
    assert damascus["raw_group_4Esss"] == "40087"
    assert damascus["section1_group_4Esss"] == "4////"
    assert damascus["group_position"].startswith("Section 3")


def test_ogimet_is_not_misrepresented_as_independent():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert data["status"] == "RAW_SYNOPS_CONFIRMED_ARCHIVE_REPOST_NOT_INDEPENDENT"
    assert data["retrieval"]["source_is_independent"] is False
    assert (
        "not a second station measurement" in data["retrieval"]["why_not_independent"]
    )


def test_ice_state_and_aj1_trace_conflict_keep_gate_open():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert all(r["E_prime"] == 0 for r in data["records"])
    assert [r["sss_cm"] for r in data["records"]] == [39, 39, 87]
    assert "Trace" in data["interpretation"]["AJ1"]
    assert "as opposed to snow" in data["interpretation"]["4Esss"]
    assert data["release_status"] == "PARTIALLY_COMPLETE"
