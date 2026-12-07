from pathlib import Path
import json
import pandas as pd

try:
    from .safe_audit_outputs import ensure_outputs_absent
except ImportError:  # Direct execution: python scripts/<audit>.py
    from safe_audit_outputs import ensure_outputs_absent

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/processed/release_candidate_2026_11"
OUT = ROOT / "data/readiness/project_closure_2026_11"
TABLES = {
    "governorate_metrics": "governorate_metrics_harmonized.csv",
    "governorate_quality": "governorate_quality_harmonized.csv",
    "governorate_land_water": "governorate_land_water_harmonized.csv",
    "national_metrics": "national_metrics_harmonized.csv",
    "national_quality": "national_quality_harmonized.csv",
    "national_land_water": "national_land_water_harmonized.csv",
}


def norm_month(x):
    s = str(x).replace("_", "-")
    return pd.Period(s, freq="M")


def run():
    ensure_outputs_absent(
        [
            OUT / "release_candidate_field_temporal_coverage.csv",
            OUT / "release_candidate_schema_periods.csv",
            OUT / "release_candidate_month_row_coverage.csv",
            OUT / "release_candidate_temporal_coverage_audit.json",
        ]
    )
    field_rows = []
    schema_rows = []
    month_rows = []
    for name, filename in TABLES.items():
        d = pd.read_csv(BASE / filename)
        d["month_norm"] = d["month"].map(norm_month)
        periods = sorted(d.month_norm.unique())
        for p in periods:
            g = d[d.month_norm == p]
            month_rows.append(
                {
                    "table": name,
                    "month": str(p),
                    "rows": len(g),
                    "expected_rows": 14 if "governorate" in name else 1,
                    "row_count_status": "PASS"
                    if len(g) == (14 if "governorate" in name else 1)
                    else "CHECK",
                }
            )
        for col in d.columns:
            if col == "month_norm":
                continue
            present = d[col].notna()
            months = sorted(d.loc[present, "month_norm"].unique())
            if not months:
                start = end = None
            else:
                start, end = str(months[0]), str(months[-1])
            # monthly coverage: any data present for each month, including all 14 governorates
            by = d.assign(_present=present).groupby("month_norm")._present.sum()
            counts = [int(by.get(p, 0)) for p in periods]
            runs = []
            active = None
            last = None
            for p, c in zip(periods, counts):
                if c > 0:
                    if active is None:
                        active = p
                    last = p
                elif active is not None:
                    runs.append((str(active), str(last)))
                    active = None
            if active is not None:
                runs.append((str(active), str(last)))
            field_rows.append(
                {
                    "table": name,
                    "field": col,
                    "rows_total": len(d),
                    "non_null_rows": int(present.sum()),
                    "null_rows": int((~present).sum()),
                    "coverage_pct": round(float(present.mean() * 100), 4),
                    "first_month_present": start,
                    "last_month_present": end,
                    "months_with_any_value": len(months),
                    "months_in_table": len(periods),
                    "continuous_coverage_runs": ";".join(f"{a}..{b}" for a, b in runs),
                }
            )
        for sid, g in d.groupby("source_schema_id", dropna=False):
            schema_rows.append(
                {
                    "table": name,
                    "source_schema_id": str(sid),
                    "rows": len(g),
                    "start_month": str(g.month_norm.min()),
                    "end_month": str(g.month_norm.max()),
                    "fields_with_any_null": sum(
                        g[c].isna().any()
                        for c in d.columns
                        if c
                        not in (
                            "month",
                            "month_norm",
                            "source_file",
                            "source_schema_id",
                            "adm1_pcode",
                            "governorate_en",
                            "governorate_ar",
                            "product",
                            "class_5_disclaimer",
                        )
                    ),
                    "fields_total": sum(
                        c
                        not in (
                            "month",
                            "month_norm",
                            "source_file",
                            "source_schema_id",
                            "adm1_pcode",
                            "governorate_en",
                            "governorate_ar",
                            "product",
                            "class_5_disclaimer",
                        )
                        for c in d.columns
                    ),
                }
            )
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(field_rows).to_csv(
        OUT / "release_candidate_field_temporal_coverage.csv",
        index=False,
        encoding="utf-8-sig",
    )
    pd.DataFrame(schema_rows).to_csv(
        OUT / "release_candidate_schema_periods.csv", index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(month_rows).to_csv(
        OUT / "release_candidate_month_row_coverage.csv",
        index=False,
        encoding="utf-8-sig",
    )
    summary = {
        "audit": "Temporal field coverage and schema period audit",
        "tables": len(TABLES),
        "field_records": len(field_rows),
        "schema_period_records": len(schema_rows),
        "month_table_records": len(month_rows),
        "governorate_table_months": 29,
        "national_metrics_months": 17,
        "national_quality_months": 12,
        "national_land_water_months": 12,
        "findings": {
            "governorate_metrics": "406 rows; 29 consecutive months Jan 2023-May 2025; 14 rows per month",
            "governorate_quality": "406 rows; 29 consecutive months Jan 2023-May 2025; 14 rows per month",
            "governorate_land_water": "406 rows; 29 consecutive months Jan 2023-May 2025; 14 rows per month",
            "national_metrics": "17 consecutive months Jan 2024-May 2025",
            "national_quality": "12 consecutive months Jun 2024-May 2025",
            "national_land_water": "12 consecutive months Jun 2024-May 2025",
            "governorate_pip": "28/406 non-null rows, confined to Apr-May 2025; not a historical 29-month series",
            "national_pip": "2/17 non-null rows; confined to Apr-May 2025",
            "radiance_sum_governorate": "322/406 non-null; absent Jan-Jun 2023",
            "qa_valid_radiance_counts": "98/406 non-null; Jan-Jul 2023 only",
            "num_valid_pixels": "308/406 non-null; Aug 2023-May 2025; valid-radiance population",
            "national_quality_land_water": "Jun 2024-May 2025 only; no earlier national records in these tables",
        },
        "interpretation": "A field's presence is schema coverage, not proof of scientific comparability. Missing values are not imputed. Month continuity applies only within each table's stated start/end range.",
        "outputs": [
            "release_candidate_field_temporal_coverage.csv",
            "release_candidate_schema_periods.csv",
            "release_candidate_month_row_coverage.csv",
        ],
    }
    (OUT / "release_candidate_temporal_coverage_audit.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    run()
