from __future__ import annotations

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def _rows(name: str) -> list[dict[str, str]]:
    with (CLOSURE / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def test_snow_covered_29_month_radiance_population_and_statistics_reconcile():
    rows = _rows("snow_covered_layer_29_month_audit.csv")
    assert len(rows) == 29
    assert len({row["month"] for row in rows}) == 29
    for row in rows:
        footprint = int(row["footprint_pixels"])
        valid = int(row["valid_pixels"])
        assert footprint == valid + int(row["fill_pixels"])
        assert valid == (
            int(row["valid_zero_pixels"])
            + int(row["positive_pixels"])
            + int(row["negative_nonfill_pixels"])
        )
        assert math.isclose(
            float(row["mean_radiance_float64"]),
            float(row["radiance_sum_float64"]) / valid,
            rel_tol=1e-10,
            abs_tol=1e-12,
        )
        quantiles = [
            float(row[key])
            for key in (
                "min_radiance",
                "p25_float32",
                "median_radiance_float32",
                "p75_float32",
                "p95_float32",
                "p99_float32",
                "max_radiance",
            )
        ]
        assert quantiles == sorted(quantiles)


def test_snow_qa_and_crossproduct_have_complete_unique_governorate_month_grain():
    qa = _rows("snow_qa_num_platform_29_months.csv")
    cross = _rows("mod10cm_vnp46a3_snow_crossproduct_2023_01_2025_05.csv")
    assert len(qa) == len(cross) == 406
    assert len({(r["month"], r["adm1_pcode"]) for r in qa}) == 406
    assert len({(r["month"], r["adm1_pcode"]) for r in cross}) == 406
    for row in qa:
        assert int(row["footprint_pixels"]) == sum(
            int(row[key])
            for key in (
                "platform_class0_suomi_npp",
                "platform_class1_noaa20",
                "platform_class2_noaa21",
                "platform_class3_noaa20_noaa21_combined",
                "platform_class255_fill",
                "platform_other_codes",
            )
        )
        for layer in ("snow_free", "snow_covered"):
            assert int(row[f"{layer}_valid_radiance"]) == sum(
                int(row[f"{layer}_qa{qa}_valid_radiance"]) for qa in (0, 1, 2)
            )


def test_snow_summary_reconciliation_and_class5_aggregated_grain():
    reconciliation = _rows("snow_covered_summary_reconciliation.csv")
    assert len(reconciliation) == 116
    assert all(row["status"] == "PASS" for row in reconciliation)
    class5 = _rows("landwater_class5_by_governorate_29_months.csv")
    assert len(class5) == 14
    assert {row["months"] for row in class5} == {"29"}
    assert sum(int(row["coastal5_all_pixels"]) for row in class5) == 258654
    assert sum(int(row["footprint_pixels"]) for row in class5) == 31038816
    assert math.isclose(100 * 258654 / 31038816, 0.833324312370678, rel_tol=1e-12)
    semantics = json.loads(
        (CLOSURE / "landwater_class5_semantics_validation.json").read_text(
            encoding="utf-8-sig"
        )
    )
    assert (
        semantics["partition_checks"]["governorate_month_surface_partition_errors"] == 0
    )
    assert semantics["partition_checks"]["governorate_month_qa0_partition_errors"] == 0
    assert semantics["passed"] is True
