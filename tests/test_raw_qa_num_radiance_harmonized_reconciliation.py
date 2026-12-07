import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/readiness/project_closure_2026_11"


def test_raw_reconciliation_has_406_rows_and_no_mismatches():
    s = json.loads(
        (
            OUT / "raw_qa_num_radiance_harmonized_reconciliation_29_months.json"
        ).read_text(encoding="utf-8")
    )
    assert s["months"] == 29 and s["rows"] == s["expected_rows"] == 406
    assert (
        s["rows_all_available_fields_match"] == 406 and s["rows_with_any_mismatch"] == 0
    )
    assert s["raw_hdf5_modified"] is False and s["production_outputs_modified"] is False


def test_all_qa_all_footprint_counts_reconcile_across_schema_versions():
    s = json.loads(
        (
            OUT / "raw_qa_num_radiance_harmonized_reconciliation_29_months.json"
        ).read_text(encoding="utf-8")
    )
    for name in ("q0_all", "q1_all", "q2_all", "q255_all"):
        assert s["comparisons"][name] == {"pass": 406, "mismatch": 0, "unavailable": 0}
    assert s["comparisons"]["q0_validrad"] == {
        "pass": 98,
        "mismatch": 0,
        "unavailable": 308,
    }


def test_num_statistics_use_valid_radiance_population_and_match_all_months():
    s = json.loads(
        (
            OUT / "raw_qa_num_radiance_harmonized_reconciliation_29_months.json"
        ).read_text(encoding="utf-8")
    )
    for name in (
        "num_min_on_validrad",
        "num_median_on_validrad",
        "num_mean_on_validrad",
        "num_max_on_validrad",
    ):
        assert s["comparisons"][name] == {"pass": 406, "mismatch": 0, "unavailable": 0}
    assert s["comparisons"]["num_count_on_validrad"] == {
        "pass": 308,
        "mismatch": 0,
        "unavailable": 98,
    }
    assert s["comparisons"]["num_fill_all"] == {
        "pass": 406,
        "mismatch": 0,
        "unavailable": 0,
    }


def test_radiance_sum_missingness_is_reported_as_schema_coverage():
    s = json.loads(
        (
            OUT / "raw_qa_num_radiance_harmonized_reconciliation_29_months.json"
        ).read_text(encoding="utf-8")
    )
    assert s["comparisons"]["radiance_sum"] == {
        "pass": 322,
        "mismatch": 0,
        "unavailable": 84,
    }
    assert s["comparisons"]["radiance_mean"] == {
        "pass": 406,
        "mismatch": 0,
        "unavailable": 0,
    }
    with (OUT / "raw_qa_num_radiance_harmonized_reconciliation_29_months.csv").open(
        newline="", encoding="utf-8-sig"
    ) as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 406
    assert all(r["all_available_comparisons_match"] == "True" for r in rows)
