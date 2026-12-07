from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

try:
    from .safe_audit_outputs import ensure_outputs_absent
except ImportError:  # Direct execution: python scripts/<audit>.py
    from safe_audit_outputs import ensure_outputs_absent

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/processed/release_candidate_2026_11"
OUT = ROOT / "data/readiness/project_closure_2026_11"


def write_outputs(result: pd.DataFrame, summary: dict, output_dir: Path) -> str:
    """Publish the temporal consistency CSV/JSON evidence pair transactionally."""
    csv_name = "national_temporal_metric_consistency_audit.csv"
    json_name = "national_temporal_metric_consistency_audit.json"

    def build(stage: Path) -> None:
        result.to_csv(stage / csv_name, index=False, encoding="utf-8-sig")
        (stage / json_name).write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\\n",
            encoding="utf-8",
        )

    return run_staged_output_set(
        output_dir,
        "national_temporal_metric_consistency_audit",
        [csv_name, json_name],
        build,
    )


def run_audit(output_dir: Path | None = None) -> dict:
    output_dir = Path(output_dir) if output_dir is not None else OUT
    ensure_outputs_absent(
        [
            output_dir / "national_temporal_metric_consistency_audit.csv",
            output_dir / "national_temporal_metric_consistency_audit.json",
        ]
    )
    raw = pd.read_csv(BASE / "national_raw_summary_29_months.csv")
    temporal = pd.read_csv(BASE / "national_temporal_diagnostics_29_months.csv")
    gov = pd.read_csv(BASE / "governorate_metrics_harmonized.csv")
    gov_temporal = pd.read_csv(BASE / "governorate_temporal_diagnostics_406_rows.csv")
    checks: list[dict] = []

    def add(
        scope: str, key: str, observed: float, expected: float, tol: float = 1e-8
    ) -> None:
        if pd.isna(observed) or pd.isna(expected):
            return
        diff = float(observed) - float(expected)
        checks.append(
            {
                "scope": scope,
                "key": key,
                "observed": float(observed),
                "expected": float(expected),
                "difference": diff,
                "tolerance": tol,
                "status": "PASS" if abs(diff) <= tol else "FAIL",
            }
        )

    for _, row in raw.iterrows():
        month = str(row.month)
        footprint = int(row.footprint_pixels)
        add(
            month,
            "valid_plus_fill_equals_footprint",
            row.valid_pixels + row.fill_pixels,
            footprint,
            0,
        )
        add(
            month,
            "zero_plus_positive_equals_valid",
            row.zero_radiance_count + row.positive_radiance_count,
            row.valid_pixels,
            0,
        )
        add(
            month,
            "radiance_sum_div_valid_equals_mean",
            row.mean_radiance,
            row.radiance_sum_float64 / row.valid_pixels,
            5.1e-8,
        )
        for pct, count, denominator in [
            ("valid_coverage_pct", "valid_pixels", "footprint_pixels"),
            ("zero_radiance_pct", "zero_radiance_count", "valid_pixels"),
            ("pip_lit_gt1_pct", "pip_lit_gt1_count", "valid_pixels"),
        ]:
            add(month, pct, row[pct], row[count] / row[denominator] * 100, 0.000051)
        add(
            month,
            "qa_partition_equals_footprint",
            sum(row[f"qa_q{k}_count"] for k in (0, 1, 2, 255))
            + row.qa_unrecognized_count,
            footprint,
            0,
        )
        add(
            month,
            "num_valid_plus_fill_equals_radiance_valid",
            row.num_valid_pixels + row.num_fill_count,
            row.valid_pixels,
            0,
        )
        lwm = [
            "lwm_class_0_land_desert_count",
            "lwm_class_1_land_no_desert_count",
            "lwm_class_2_inland_water_count",
            "lwm_class_3_sea_water_count",
            "lwm_class_5_coastal_count",
            "lwm_class_255_fill_count",
            "lwm_unrecognized_count",
        ]
        add(
            month,
            "lwm_partition_equals_footprint",
            sum(row[c] for c in lwm),
            footprint,
            0,
        )

    temporal = temporal.sort_values("month").reset_index(drop=True)
    for i, row in temporal.iterrows():
        if i:
            previous = temporal.iloc[i - 1]
            for metric, pct in [
                ("mean_radiance", "mean_radiance_mom_pct"),
                ("p95_radiance", "p95_radiance_mom_pct"),
                ("positive_radiance_count", "positive_count_mom_pct"),
            ]:
                if previous[metric] != 0:
                    add(
                        str(row.month),
                        pct,
                        row[pct],
                        (row[metric] / previous[metric] - 1) * 100,
                        0.000002,
                    )
            for metric, pp in [
                ("valid_coverage_pct", "valid_coverage_mom_pp"),
                ("zero_radiance_pct", "zero_pct_mom_pp"),
            ]:
                add(
                    str(row.month),
                    pp,
                    row[pp],
                    row[metric] - previous[metric],
                    0.000002,
                )
        prior_year = temporal[
            (temporal.month.str[:4] == str(int(str(row.month)[:4]) - 1))
            & (temporal.month.str[-2:] == str(row.month)[-2:])
        ]
        if not prior_year.empty:
            previous = prior_year.iloc[0]
            for metric, pct in [
                ("mean_radiance", "mean_radiance_yoy_pct"),
                ("p95_radiance", "p95_radiance_yoy_pct"),
            ]:
                if previous[metric] != 0:
                    add(
                        str(row.month),
                        pct,
                        row[pct],
                        (row[metric] / previous[metric] - 1) * 100,
                        0.000002,
                    )

    merged = gov_temporal.merge(
        gov,
        on=["month", "adm1_pcode"],
        suffixes=("_diag", "_src"),
        validate="one_to_one",
    )
    for _, row in merged.iterrows():
        for metric in ("mean_radiance", "p95_radiance"):
            add(
                f"{row.month}_{row.adm1_pcode}",
                f"{metric}_temporal_vs_harmonized",
                row[f"{metric}_diag"],
                row[f"{metric}_src"],
                0.000051,
            )

    # Recalculate governorate-level MoM and YoY percentage changes independently.
    gov_temporal = gov_temporal.sort_values(["adm1_pcode", "month"]).copy()
    for pcode, group in gov_temporal.groupby("adm1_pcode", sort=True):
        group = group.reset_index(drop=True)
        by_month = {str(row.month): row for _, row in group.iterrows()}
        for i, row in group.iterrows():
            month = str(row.month)
            if i:
                previous = group.iloc[i - 1]
                for metric, pct in [
                    ("mean_radiance", "mean_radiance_mom_pct"),
                    ("p95_radiance", "p95_radiance_mom_pct"),
                ]:
                    if previous[metric] != 0:
                        add(
                            f"{month}_{pcode}",
                            pct,
                            row[pct],
                            (row[metric] / previous[metric] - 1) * 100,
                            0.000002,
                        )
            year, month_number = month.split("_")
            prior_key = f"{int(year) - 1}_{month_number}"
            previous = by_month.get(prior_key)
            if previous is not None:
                for metric, pct in [
                    ("mean_radiance", "mean_radiance_yoy_pct"),
                    ("p95_radiance", "p95_radiance_yoy_pct"),
                ]:
                    if previous[metric] != 0:
                        add(
                            f"{month}_{pcode}",
                            pct,
                            row[pct],
                            (row[metric] / previous[metric] - 1) * 100,
                            0.000002,
                        )

    result = pd.DataFrame(checks)
    output_dir.mkdir(parents=True, exist_ok=True)
    coverage = {}
    for filename in [
        "national_raw_summary_29_months.csv",
        "national_temporal_diagnostics_29_months.csv",
        "national_metrics_harmonized.csv",
        "national_quality_harmonized.csv",
        "national_land_water_harmonized.csv",
    ]:
        table = pd.read_csv(BASE / filename)
        coverage[filename] = {
            "rows": len(table),
            "start": str(table.month.min()),
            "end": str(table.month.max()),
        }
    summary = {
        "audit": "national_temporal_metric_consistency",
        "national_raw_months": len(raw),
        "temporal_months": len(temporal),
        "governorate_temporal_rows_matched": len(merged),
        "checks": len(result),
        "passed": int((result.status == "PASS").sum()),
        "failed": int((result.status == "FAIL").sum()),
        "coverage": coverage,
        "scope": "Arithmetic and temporal formula consistency only; the 29-month national raw summary is derived from HDF5 and is not historical production output.",
    }
    summary["publication"] = write_outputs(result, summary, output_dir)
    return summary


if __name__ == "__main__":
    summary = run_audit()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if summary["failed"]:
        raise SystemExit(1)
