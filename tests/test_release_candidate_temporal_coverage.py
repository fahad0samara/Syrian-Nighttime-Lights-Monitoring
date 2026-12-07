import json
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/readiness/project_closure_2026_11"


def test_temporal_coverage_audit_expected_table_periods_and_counts():
    s = json.loads(
        (OUT / "release_candidate_temporal_coverage_audit.json").read_text(
            encoding="utf-8"
        )
    )
    assert s["tables"] == 6 and s["field_records"] == 174
    assert s["schema_period_records"] == 12 and s["month_table_records"] == 128
    assert s["governorate_table_months"] == 29
    assert s["national_metrics_months"] == 17
    assert s["national_quality_months"] == 12
    assert s["national_land_water_months"] == 12


def test_governorate_month_row_coverage_is_complete():
    d = pd.read_csv(OUT / "release_candidate_month_row_coverage.csv")
    g = d[d["table"].str.startswith("governorate_")]
    assert len(g) == 87
    assert (g["rows"] == 14).all()
    assert (g["row_count_status"] == "PASS").all()
    assert g.groupby("table")["month"].nunique().eq(29).all()


def test_national_table_month_coverage_is_complete_within_each_period():
    d = pd.read_csv(OUT / "release_candidate_month_row_coverage.csv")
    n = d[d["table"].str.startswith("national_")]
    expected = {
        "national_metrics": 17,
        "national_quality": 12,
        "national_land_water": 12,
    }
    assert n.groupby("table")["month"].nunique().to_dict() == expected
    assert (n["rows"] == 1).all() and (n["row_count_status"] == "PASS").all()


def test_pip_and_schema_dependent_fields_are_not_claimed_as_full_series():
    s = json.loads(
        (OUT / "release_candidate_temporal_coverage_audit.json").read_text(
            encoding="utf-8"
        )
    )
    assert s["findings"]["governorate_pip"].startswith("28/406")
    assert s["findings"]["national_pip"].startswith("2/17")
    assert s["findings"]["radiance_sum_governorate"].startswith("322/406")
    assert s["findings"]["qa_valid_radiance_counts"].startswith("98/406")
    assert "not proof of scientific comparability" in s["interpretation"]
