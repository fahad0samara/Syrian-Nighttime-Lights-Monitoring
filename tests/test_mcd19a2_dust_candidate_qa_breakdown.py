import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def test_maiac_dust_candidate_qa_strata_reconcile():
    audit = json.loads(
        (BASE / "mcd19a2_dust_candidate_qa_breakdown_2024_08_13_v2.json").read_text(
            encoding="utf-8"
        )
    )
    assert audit["candidate_records"] == 60
    assert audit["strict_clear_land_best_quality_records"] == 6
    assert audit["excluded_from_strict"] == 54
    strata = {row["qa_word"]: row["records"] for row in audit["qa_strata"]}
    assert strata == {16385: 6, 22537: 13, 22569: 28, 22633: 13}
    excluded = [row for row in audit["qa_strata"] if row["qa_word"] != 16385]
    assert all(row["surface_bits_3_4"] == 1 for row in excluded)
    assert all(row["aod_quality_bits_8_11"] == 8 for row in excluded)
    assert all(row["glint_bit_12"] == 1 for row in excluded)
    assert (
        audit["conclusion"]
        == "QA_STRATA_RECONCILED; ONLY_SIX_STRICT_RECORDS; INDEPENDENT_DUST_VALIDATION_STILL_OPEN"
    )
    assert audit["safeguards"]["production_outputs_modified"] is False
