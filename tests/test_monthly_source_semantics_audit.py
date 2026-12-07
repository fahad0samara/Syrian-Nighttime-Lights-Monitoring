import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
AUDIT = (
    ROOT / "data/readiness/project_closure_2026_11/monthly_source_semantics_audit.json"
)


def test_monthly_source_semantics_audit_passes_all_months():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert data["months"] == 29
    assert data["all_checks_pass"] is True
    assert all(data["checks"].values())
    assert data["missing_scripts"] == []


def test_monthly_num_zero_break_and_national_aggregation_are_explicit():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    rows = {row["month"]: row for row in data["records"]}
    assert rows["2023_05"]["num_zero_population"] == "all_included_footprint_pixels"
    assert rows["2023_06"]["num_zero_population"] == "valid_radiance_pixels"
    assert rows["2023_08"]["num_zero_pct_denominator"] == "not_emitted"
    assert rows["2023_02"]["national_radiance_aggregation"].startswith(
        "governorate_count_sums_only"
    )
    assert (
        rows["2023_04"]["national_radiance_aggregation"]
        == "concatenated_governorate_pixel_arrays"
    )
