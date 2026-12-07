import csv
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_pixel_month_provenance_classification_2026_12_06"
)


@pytest.fixture(scope="module")
def summary():
    return json.loads(
        (EVIDENCE / "classification_summary.json").read_text(encoding="utf-8")
    )


def test_classification_summary_has_exact_strict_population(summary):
    assert summary["source_rows"] == 464
    assert summary["strict_interior_rows"] == 463
    assert summary["strict_sites"] == 16
    assert summary["strict_months"] == 29


def test_high_error_threshold_is_diagnostic_and_not_exclusion(summary):
    assert summary["high_error_threshold_abs_difference"] == 500
    assert summary["high_error_threshold_is_diagnostic_not_exclusion"] is True
    assert summary["strict_high_error_records"] == 135
    assert summary["strict_high_error_sites"] == 14


def test_lut_window_is_coincidence_not_causal_attribution(summary):
    assert summary["event_window_high_error_records"] == 14
    assert summary["event_window_only_sites"] == []
    assert summary["causal_attribution"] == "NOT_ESTABLISHED"


def test_exact_noaa20_provenance_remains_unknown(summary):
    assert summary["noaa20_pge_metadata_missing_rows"] == 464
    assert summary["provenance_unknown_records"] == 464
    assert summary["snpp_pge_version_counts"] == {"2.0.5": 464}


def test_row_level_output_preserves_all_rows_and_provenance_labels():
    with (EVIDENCE / "pixel_month_classification.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 464
    assert sum(row["strict_interior_pair"] == "True" for row in rows) == 463
    assert {row["provenance_class"] for row in rows} == {"PROVENANCE_UNKNOWN"}
    assert {row["causal_event_attribution"] for row in rows} == {"NOT_ESTABLISHED"}


def test_site_recurrence_summary_has_no_lut_window_only_site():
    sites = json.loads(
        (EVIDENCE / "site_recurrence_summary.json").read_text(encoding="utf-8")
    )
    assert len(sites) == 16
    assert sum(item["recurrence_class"] == "RECURRING" for item in sites.values()) == 14
    assert not any(item["event_window_only_coincidence"] for item in sites.values())
