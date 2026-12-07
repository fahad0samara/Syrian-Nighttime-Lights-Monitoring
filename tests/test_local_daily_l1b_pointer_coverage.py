import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "local_daily_l1b_pointer_coverage_2026_12_05_v2"
    / "local_daily_l1b_pointer_coverage.json"
)


def load():
    return json.loads(EVIDENCE.read_text(encoding="utf-8-sig"))


def test_local_daily_l1b_pointer_counts_reconcile():
    data = load()
    sample = data["daily_sample"]
    assert sample["total_daily_files"] == 12
    assert sample["vnp46a1_files"] == 10
    assert sample["vnp46a2_files"] == 2
    assert sample["vnp46a1_l1b_inputpointer_references"] == 28
    assert sample["vnp46a1_l1b_local_pointer_matches"] == 8
    assert sample["vnp46a1_l1b_unavailable_references"] == 20
    assert sample["unique_local_l1b_files"] == 5
    assert sample["local_pointer_match_pct_within_sample"] == 100 * 8 / 28


def test_sample_coverage_is_not_misrepresented_as_full_event_coverage():
    data = load()
    context = data["broader_event_window_context"]
    assert context["daily_vnp46a1_a2_event_input_references"] == 196
    assert context["unique_l1b_files_with_direct_local_metadata"] == 5
    assert (
        round(context["sampled_l1b_fraction_of_event_window_daily_refs_pct"], 2) == 2.55
    )
    assert "must not be presented as coverage" in data["interpretation"][2]


def test_daily_product_pge_and_preservation_boundaries_are_explicit():
    data = load()
    sample = data["daily_sample"]
    assert sample["vnp46a1_pge_version_counts"] == {"2.0.13": 4, "2.0.14": 6}
    assert sample["vnp46a2_pge_version_counts"] == {"2.0.5": 2}
    assert sample["l1b_pge_version_counts"] == {"3.0.30": 5}
    assert data["raw_inputs_modified"] is False
    assert data["production_outputs_modified"] is False
    assert data["downloads"] is False
    assert data["gate_disposition"] == "OPEN_L1B_LUT_PROVENANCE_COVERAGE_INCOMPLETE"
    assert data["release_status"] == "PARTIALLY_COMPLETE"
