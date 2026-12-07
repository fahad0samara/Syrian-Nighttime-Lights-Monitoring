import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_snpp_lut_event_directionality_reconciliation_2026_12_06"
)


def test_monthly_directionality_table_covers_all_29_months():
    with (EVIDENCE / "monthly_directionality.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 29
    assert len({row["month"] for row in rows}) == 29


def test_all_three_snpp_issue_window_months_remain_negative_all_valid():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    stats = summary["directionality"]["all_valid"]
    assert stats["all_event_months_negative"] is True
    assert stats["event_month_values"] == {
        "2024-08": -0.23774880749788813,
        "2024-09": -0.16574557499538406,
        "2024-10": -0.12440828246631463,
    }


def test_strict_qa0_same_lwm_interior_bias_is_also_negative_in_event_months():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    stats = summary["directionality"]["strict_interior_qa0_same_lwm"]
    assert stats["all_event_months_negative"] is True
    assert all(value < 0 for value in stats["event_month_values"].values())


def test_event_window_median_is_more_negative_than_non_event_median():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    for stats in summary["directionality"].values():
        assert stats["event_month_median"] < stats["non_event_month_median"]
        assert stats["all_event_months_more_negative_than_non_event_median"] is True


def test_daily_issue_exposure_distinguishes_full_and_partial_months():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    exposure = summary["event_window_scope"]
    assert exposure["2024-08"]["VNP46A1_issue_dates_per_tile"] == "19|19"
    assert exposure["2024-09"]["VNP46A2_issue_dates_per_tile"] == "28|28"
    assert exposure["2024-10"]["VNP46A1_issue_dates_per_tile"] == "0|0"
    assert exposure["2024-10"]["VNP46A2_issue_dates_per_tile"] == "5|5"


def test_all_event_tile_months_are_negative_and_no_sign_reversal_occurs():
    with (EVIDENCE / "monthly_directionality.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = [
            row for row in csv.DictReader(stream) if row["event_window_month"] == "True"
        ]
    assert len(rows) == 3
    assert all(row["all_tile_biases_negative"] == "True" for row in rows)
    assert all(float(row["tile_bias_max"]) < 0 for row in rows)


def test_summary_does_not_claim_causal_attribution_or_a_correction():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert summary["release_status"] == "PARTIALLY_COMPLETE"
    assert any(
        "does not show the positive-direction shift" in item
        for item in summary["interpretation"]
    )
    assert any("No causal attribution" in item for item in summary["interpretation"])


def test_source_hashes_and_preservation_guards_verify():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    assert len(summary["source_hashes"]) == 3
    for rel, expected in summary["source_hashes"].items():
        assert hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == expected
    assert summary["preservation"] == {
        "network_requests": 0,
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
        "values_removed_or_corrected": False,
    }
