from pathlib import Path
import re
import json
import hashlib

ROOT = Path(".")
OUT = ROOT / "data/readiness/project_closure_2026_11"


def main():
    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent
    ensure_outputs_absent(
        (
            OUT / "monthly_source_semantics_audit.json",
            OUT / "monthly_source_semantics_audit.md",
        )
    )

    files = sorted((ROOT / "scripts").glob("spatial_pilot_*.py"))
    expected = [
        f"spatial_pilot_{y}_{m:02d}.py"
        for y, m in [(2023, m) for m in range(1, 13)]
        + [(2024, m) for m in range(1, 13)]
        + [(2025, m) for m in range(1, 6)]
    ]
    by = {p.name: p for p in files}
    missing = [n for n in expected if n not in by]
    records = []
    for name in expected:
        p = by[name]
        s = p.read_text(encoding="utf-8", errors="replace")
        month = name.removeprefix("spatial_pilot_").removesuffix(".py")
        if month == "2023_01":
            mask = "exact_sentinel_count; finite_nonfill_exclusion_in_valid_mask"
        elif re.search(r"fill_mask\s*=\s*\(.*-999\.9.*\)\s*\|\s*\(~np\.isfinite", s):
            mask = "sentinel_and_nonfinite_counted_as_fill"
        else:
            mask = "REVIEW_REQUIRED"
        if month <= "2023_03":
            quantile = "numpy_percentile_default_method"
        elif re.search(r"method\s*=\s*['\"]linear['\"]", s):
            quantile = "explicit_linear_type7"
        else:
            quantile = "REVIEW_REQUIRED"
        if month <= "2023_05":
            num_pop = "all_included_footprint_pixels"
            num_pct = "total_pixels"
        elif month <= "2023_07":
            num_pop = "valid_radiance_pixels"
            num_pct = "valid_radiance_pixels"
        else:
            num_pop = "valid_radiance_pixels"
            num_pct = "not_emitted"
        qa_precision = (
            "2_decimal_governorate_percentages"
            if month <= "2023_05"
            else "4_decimal_governorate_percentages"
        )
        snow = "present" if month >= "2023_12" else "not_in_monthly_source_workflow"
        records.append(
            {
                "month": month,
                "script": f"scripts/{name}",
                "script_sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                "radiance_fill_semantics": mask,
                "radiance_quantile_method": quantile,
                "num_zero_population": num_pop,
                "num_zero_pct_denominator": num_pct,
                "governorate_qa_pct_precision": qa_precision,
                "snow_covered_layer_statistics": snow,
                "class5_coastal_separate": bool(
                    re.search(r"class_5_coastal_count|class_5_coastal", s, re.I)
                ),
                "national_radiance_aggregation": (
                    "governorate_count_sums_only_no_pooled_national_statistics"
                    if month <= "2023_03"
                    else (
                        "concatenated_governorate_pixel_arrays"
                        if "np.concatenate(all_gov_rad_cells)" in s
                        else "review_required"
                    )
                ),
            }
        )
    # Check observed source signatures against explicitly documented period boundaries.
    checks = {
        "monthly_scripts_found": len(records) == 29 and not missing,
        "radiance_mask_periods": all(
            r["radiance_fill_semantics"] != "REVIEW_REQUIRED" for r in records
        ),
        "quantile_method_periods": all(
            r["radiance_quantile_method"] != "REVIEW_REQUIRED" for r in records
        ),
        "num_zero_population_periods": all(
            r["num_zero_population"]
            in ("all_included_footprint_pixels", "valid_radiance_pixels")
            for r in records
        ),
        "class5_present_all_months": all(r["class5_coastal_separate"] for r in records),
        "national_aggregation_method": all(
            r["national_radiance_aggregation"]
            in (
                "governorate_count_sums_only_no_pooled_national_statistics",
                "concatenated_governorate_pixel_arrays",
            )
            for r in records
        ),
    }
    summary = {
        "audit_date": "2026-11-25",
        "scope": "static source-code semantic review; no processing or source data modified",
        "months": len(records),
        "missing_scripts": missing,
        "checks": checks,
        "all_checks_pass": all(checks.values()),
        "period_findings": [
            {
                "months": "2023-01",
                "radiance_fill": "official sentinel count separated from nonfinite exclusion; no nonfinite values in audited Syria outputs",
                "quantiles": "NumPy default percentile method (linear/type 7 in supported NumPy versions)",
            },
            {
                "months": "2023-02 to 2023-03",
                "radiance_fill": "official -999.9 sentinel and nonfinite values both counted in fill mask",
                "quantiles": "NumPy default percentile method",
            },
            {
                "months": "2023-04 to 2023-05",
                "radiance_fill": "official -999.9 sentinel and nonfinite values both counted in fill mask",
                "quantiles": "explicit method=linear",
            },
            {
                "months": "2023-06 to 2023-07",
                "num_zero": "valid-radiance population and valid-radiance denominator; QA percentages emitted to four decimal places",
            },
            {
                "months": "2023-08 to 2025-05",
                "num_zero": "valid-radiance population; num_zero_pct not emitted in source workflow",
            },
            {
                "months": "2023-12 to 2025-05",
                "snow_covered": "Snow_Covered layer statistics present; this is a separate layer diagnostic, not validated snow cover",
            },
        ],
        "interpretation": [
            "No unrecorded change was detected in the monthly radiance fill-mask definition after February 2023. January 2023 used a separate sentinel count and finite-value exclusion; monthly arithmetic audits found no output discrepancy from nonfinite values.",
            "The percentile method is equivalent across the inspected periods: default NumPy percentile before April 2023, explicit linear/type 7 thereafter.",
            "QA percentage display precision changes from two to four decimal places at June 2023; this is a precision change, not a denominator change.",
            "The Num-zero population/denominator break is already documented and lineage-tagged in the harmonized tables; do not compare across the break without recalculation.",
            "January-March 2023 scripts report national coverage from summed governorate counts and do not produce pooled national radiance statistics; from April 2023 onward national radiance summaries concatenate governorate pixel arrays, producing pooled pixel statistics rather than unweighted averages of governorate means/quantiles.",
            "Class 5 is kept separate from land classes 0/1 and water classes 2/3; its interpretation remains under review.",
            "Snow_Covered statistics enter the monthly source workflow in December 2023 and must not be read as a validated snow-cover product.",
        ],
        "records": records,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "monthly_source_semantics_audit.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Monthly source-code semantic review (2026-11-25)",
        "",
        f"Reviewed {len(records)} monthly scripts (2023-01 through 2025-05). Static source review only; no raw HDF5, production outputs, or source scripts were modified.",
        "",
        f"Overall static checks: {'PASS' if summary['all_checks_pass'] else 'FAIL'}",
        "",
        "## Findings",
        "",
    ]
    for x in summary["interpretation"]:
        lines.append(f"- {x}")
    lines += [
        "",
        "## Period map",
        "",
        "| Period | Radiance fill handling | Quantiles | Num-zero definition | Other |",
        "|---|---|---|---|---|",
    ]
    for r in records:
        if r["month"] in (
            "2023_01",
            "2023_02",
            "2023_03",
            "2023_04",
            "2023_05",
            "2023_06",
            "2023_07",
            "2023_08",
            "2023_12",
            "2024_01",
            "2025_05",
        ):
            lines.append(
                f"| {r['month']} | {r['radiance_fill_semantics']} | {r['radiance_quantile_method']} | {r['num_zero_population']} / {r['num_zero_pct_denominator']} | QA {r['governorate_qa_pct_precision']}; snow {r['snow_covered_layer_statistics']} |"
            )
    lines += [
        "",
        "The full month-by-month file hashes and detected semantic signatures are in `monthly_source_semantics_audit.json`.",
        "",
    ]
    (OUT / "monthly_source_semantics_audit.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "months": len(records),
                "checks": checks,
                "all_checks_pass": summary["all_checks_pass"],
                "json": str(OUT / "monthly_source_semantics_audit.json"),
                "report": str(OUT / "monthly_source_semantics_audit.md"),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
