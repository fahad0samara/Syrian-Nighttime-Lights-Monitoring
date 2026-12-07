from pathlib import Path
import csv
import collections

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution: python scripts/<builder>.py
    from staged_output_set import run_staged_output_set
import math
import json

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed/release_candidate_2026_11"


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def n(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError, OverflowError):
        return None


def pct(a, b):
    return None if a is None or b in (None, 0) else (a / b - 1) * 100


def schema_comparison(current_schema_id, reference_schema_id):
    """Return structural header-layout match; this is not scientific equivalence."""
    if not current_schema_id or not reference_schema_id:
        return None, "Source schema ID unavailable; comparability not assessed."
    if current_schema_id == reference_schema_id:
        return True, (
            "Same source header layout; this structural match does not prove "
            "scientific or methodological equivalence."
        )
    return False, (
        "Source header layout differs from reference; schema IDs describe column "
        "layouts, not validated methodology. A mismatch alone does not prove a "
        "measurement break; assess method comparability separately."
    )


def _build_into(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    months = [r["month"] for r in read(OUT / "national_raw_summary_29_months.csv")]
    nat = read(OUT / "national_raw_summary_29_months.csv")
    natmap = {r["month"]: r for r in nat}
    nrows = []
    for i, m in enumerate(months):
        r = natmap[m]
        prev = natmap.get(months[i - 1]) if i > 0 else None
        yoy = natmap.get(months[i - 12]) if i >= 12 else None
        row = {
            "month": m,
            "mean_radiance": r["mean_radiance"],
            "p95_radiance": r["p95_radiance"],
            "positive_radiance_count": r["positive_radiance_count"],
            "valid_coverage_pct": r["valid_coverage_pct"],
            "zero_radiance_pct": r["zero_radiance_pct"],
            "pip_lit_gt1_pct": r["pip_lit_gt1_pct"],
            "mean_radiance_mom_pct": pct(
                n(r["mean_radiance"]), n(prev["mean_radiance"])
            )
            if prev
            else None,
            "p95_radiance_mom_pct": pct(n(r["p95_radiance"]), n(prev["p95_radiance"]))
            if prev
            else None,
            "positive_count_mom_pct": pct(
                n(r["positive_radiance_count"]), n(prev["positive_radiance_count"])
            )
            if prev
            else None,
            "valid_coverage_mom_pp": n(r["valid_coverage_pct"])
            - n(prev["valid_coverage_pct"])
            if prev
            else None,
            "zero_pct_mom_pp": n(r["zero_radiance_pct"]) - n(prev["zero_radiance_pct"])
            if prev
            else None,
            "mean_radiance_yoy_pct": pct(n(r["mean_radiance"]), n(yoy["mean_radiance"]))
            if yoy
            else None,
            "p95_radiance_yoy_pct": pct(n(r["p95_radiance"]), n(yoy["p95_radiance"]))
            if yoy
            else None,
            "comparison_note": "Descriptive change only; no causal attribution.",
        }
        nrows.append(row)
    with (output_dir / "national_temporal_diagnostics_29_months.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        w = csv.DictWriter(f, fieldnames=list(nrows[0]))
        w.writeheader()
        w.writerows(nrows)
    # Governorate monthly changes from harmonized metrics; missing fields remain null.
    src = OUT / "governorate_metrics_harmonized.csv"
    grows = read(src)
    by = collections.defaultdict(dict)
    for r in grows:
        by[r["adm1_pcode"]][r["month"]] = r
    out = []
    for code, series in sorted(by.items()):
        for i, m in enumerate(months):
            r = series.get(m)
            if not r:
                continue
            prev = series.get(months[i - 1]) if i > 0 else None
            yoy = series.get(months[i - 12]) if i >= 12 else None
            out.append(
                {
                    "month": m,
                    "adm1_pcode": code,
                    "mean_radiance": r.get("mean_radiance", ""),
                    "p95_radiance": r.get("p95_radiance", ""),
                    "mean_radiance_mom_pct": pct(
                        n(r.get("mean_radiance")), n(prev.get("mean_radiance"))
                    )
                    if prev
                    else None,
                    "p95_radiance_mom_pct": pct(
                        n(r.get("p95_radiance")), n(prev.get("p95_radiance"))
                    )
                    if prev
                    else None,
                    "mean_radiance_yoy_pct": pct(
                        n(r.get("mean_radiance")), n(yoy.get("mean_radiance"))
                    )
                    if yoy
                    else None,
                    "p95_radiance_yoy_pct": pct(
                        n(r.get("p95_radiance")), n(yoy.get("p95_radiance"))
                    )
                    if yoy
                    else None,
                    "source_schema_id": r.get("source_schema_id", ""),
                    "mom_source_schema_match": schema_comparison(
                        r.get("source_schema_id", ""),
                        prev.get("source_schema_id", "") if prev else "",
                    )[0],
                    "mom_schema_qualification": schema_comparison(
                        r.get("source_schema_id", ""),
                        prev.get("source_schema_id", "") if prev else "",
                    )[1],
                    "yoy_source_schema_match": schema_comparison(
                        r.get("source_schema_id", ""),
                        yoy.get("source_schema_id", "") if yoy else "",
                    )[0],
                    "yoy_schema_qualification": schema_comparison(
                        r.get("source_schema_id", ""),
                        yoy.get("source_schema_id", "") if yoy else "",
                    )[1],
                    "comparison_note": "Descriptive change only; no causal attribution. Source-schema flags compare header layouts only and do not establish scientific equivalence.",
                }
            )
    with (output_dir / "governorate_temporal_diagnostics_406_rows.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    summary = {
        "months": len(nrows),
        "national_rows": len(nrows),
        "governorate_rows": len(out),
        "mom_comparisons": len(nrows) - 1,
        "yoy_comparisons": max(0, len(nrows) - 12),
        "governorate_mom_schema_mismatch_rows": sum(
            1 for row in out if row["mom_source_schema_match"] is False
        ),
        "governorate_yoy_schema_mismatch_rows": sum(
            1 for row in out if row["yoy_source_schema_match"] is False
        ),
        "schema_match_interpretation": "source_schema_id identifies exact source header layout only; a match is not proof of scientific equivalence and a mismatch alone is not proof of a measurement break.",
        "note": "Changes are descriptive comparisons of consistently recalculated monthly radiance. They are not anomalies, causal effects, economic indicators, or proof of power/population/reconstruction changes.",
    }
    (output_dir / "temporal_diagnostics_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(summary)


def main() -> None:
    result = run_staged_output_set(
        OUT,
        "build_temporal_diagnostics_29_months",
        [
            "national_temporal_diagnostics_29_months.csv",
            "governorate_temporal_diagnostics_406_rows.csv",
            "temporal_diagnostics_summary.json",
        ],
        _build_into,
    )
    print("staged output set", result, flush=True)


if __name__ == "__main__":
    main()
