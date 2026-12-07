from pathlib import Path
import csv
import json
import re
import math
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/processed/spatial_pilot"
OUT = ROOT / "data/readiness/project_closure_2026_11"
CSV_OUT = OUT / "mask_rounding_semantics_audit.csv"
JSON_OUT = OUT / "mask_rounding_semantics_audit.json"


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def value(row, key):
    try:
        x = float(row[key])
        return x if math.isfinite(x) else None
    except (KeyError, TypeError, ValueError):
        return None


def check(out, month, code, table, metric, actual, expected, tolerance=0.01):
    if actual is None or expected is None:
        return
    delta = actual - expected
    out.append(
        {
            "month": month,
            "adm1_pcode": code,
            "table": table,
            "check": metric,
            "actual": actual,
            "expected": expected,
            "difference": delta,
            "tolerance": tolerance,
            "status": "PASS" if abs(delta) <= tolerance else "FAIL",
        }
    )


def main():
    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent
    ensure_outputs_absent((CSV_OUT, JSON_OUT))

    results = []
    months = []
    skipped = []
    for folder in sorted(SRC.iterdir()):
        if not folder.is_dir() or not re.fullmatch(r"20\d{2}_\d{2}", folder.name):
            continue
        month = folder.name
        paths = {
            k: folder / f"{k}_{month}.csv"
            for k in [
                "governorate_metrics",
                "governorate_quality",
                "governorate_land_water",
            ]
        }
        if not all(p.exists() for p in paths.values()):
            skipped.append(month)
            continue
        metrics, quality, land = (
            read(paths[k])
            for k in [
                "governorate_metrics",
                "governorate_quality",
                "governorate_land_water",
            ]
        )
        maps = [
            {r.get("adm1_pcode"): r for r in rows} for rows in (metrics, quality, land)
        ]
        if any(len(rows) != 14 for rows in (metrics, quality, land)):
            check(
                results,
                month,
                "ALL",
                "structure",
                "14_governorates",
                sum(len(x) for x in (metrics, quality, land)),
                42,
                0,
            )
        months.append(month)
        for code, m in maps[0].items():
            q = maps[1].get(code, {})
            land_row = maps[2].get(code, {})
            total = value(m, "total_pixels")
            valid = value(m, "valid_pixels")
            fill = value(m, "fill_pixels")
            check(
                results,
                month,
                code,
                "metrics",
                "radiance_valid_plus_fill_equals_total",
                valid + fill if valid is not None and fill is not None else None,
                total,
            )
            q255 = value(q, "q255_count_all")
            if q255 is None:
                q255 = value(q, "q255_count")
            # Across the source tables, product QA=255 and LWM=255 are expected to align
            # with the official radiance-fill population for the monthly products observed.
            check(
                results,
                month,
                code,
                "quality",
                "qa255_count_equals_radiance_fill",
                q255,
                fill,
            )
            lwm255 = value(land_row, "class_255_fill_count")
            check(
                results,
                month,
                code,
                "land_water",
                "lwm255_count_equals_radiance_fill",
                lwm255,
                fill,
            )
            numfill = value(q, "num_fill_count")
            if numfill is None:
                numfill = value(q, "num_fill_count_all")
            if numfill is not None and fill is not None:
                check(
                    results,
                    month,
                    code,
                    "quality",
                    "num_fill_not_exceed_radiance_fill",
                    numfill,
                    min(numfill, fill),
                    0,
                )
            # Recompute percentages using source-defined populations and row-level rounding.
            for pct, count, denom, table, row in [
                ("valid_coverage_pct", "valid_pixels", "total_pixels", "metrics", m),
                ("q0_pct_all", "q0_count_all", "total_pixels", "quality", q),
                ("q1_pct_all", "q1_count_all", "total_pixels", "quality", q),
                ("q2_pct_all", "q2_count_all", "total_pixels", "quality", q),
                (
                    "class_0_land_desert_pct",
                    "class_0_land_desert_count",
                    "total_pixels",
                    "land_water",
                    land_row,
                ),
                (
                    "class_1_land_no_desert_pct",
                    "class_1_land_no_desert_count",
                    "total_pixels",
                    "land_water",
                    land_row,
                ),
                (
                    "class_2_inland_water_pct",
                    "class_2_inland_water_count",
                    "total_pixels",
                    "land_water",
                    land_row,
                ),
                (
                    "class_3_sea_water_pct",
                    "class_3_sea_water_count",
                    "total_pixels",
                    "land_water",
                    land_row,
                ),
                (
                    "class_5_coastal_pct",
                    "class_5_coastal_count",
                    "total_pixels",
                    "land_water",
                    land_row,
                ),
                (
                    "class_255_fill_pct",
                    "class_255_fill_count",
                    "total_pixels",
                    "land_water",
                    land_row,
                ),
            ]:
                a = value(row, pct)
                c = value(row, count)
                d = value(row, denom)
                if a is not None and c is not None and d:
                    raw = row[pct].strip()
                    decimals = len(raw.split(".")[-1]) if "." in raw else 0
                    tol = max(0.000051, 0.5 * 10 ** (-decimals) + 1e-12)
                    check(
                        results,
                        month,
                        code,
                        table,
                        pct + "_formula",
                        a,
                        c / d * 100,
                        tol,
                    )
            # num_zero_pct changed source denominator in June 2023; keep that break explicit.
            a = value(q, "num_zero_pct")
            c = value(q, "num_zero_count")
            if a is not None and c is not None and total:
                den = total if month <= "2023_05" else value(q, "valid_radiance_pixels")
                if den:
                    raw = q["num_zero_pct"].strip()
                    decimals = len(raw.split(".")[-1]) if "." in raw else 0
                    tol = max(0.000051, 0.5 * 10 ** (-decimals) + 1e-12)
                    check(
                        results,
                        month,
                        code,
                        "quality",
                        "num_zero_pct_source_denominator_formula",
                        a,
                        c / den * 100,
                        tol,
                    )
    # summary
    counts = Counter(x["status"] for x in results)
    OUT.mkdir(parents=True, exist_ok=True)
    with CSV_OUT.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "month",
                "adm1_pcode",
                "table",
                "check",
                "actual",
                "expected",
                "difference",
                "tolerance",
                "status",
            ],
        )
        writer.writeheader()
        writer.writerows(results)
    summary = {
        "audit": "monthly_mask_and_rounding_semantics",
        "months_checked": months,
        "month_count": len(months),
        "governorate_months": len(months) * 14,
        "checks_total": len(results),
        "status_counts": dict(counts),
        "skipped_months": skipped,
        "rules": {
            "radiance_partition": "valid_pixels + fill_pixels = total_pixels",
            "qa_fill_alignment": "QA=255 count reconciled against radiance fill count for each governorate-month",
            "land_water_fill_alignment": "LWM=255 count reconciled against radiance fill count for each governorate-month",
            "num_fill": "Num FillValue count must not exceed radiance-fill count; the observed source count is independently retained",
            "percentages": "Recomputed from stored numerator and declared denominator using each rowâ€™s displayed precision",
            "num_zero_pct": "Denominator is total_pixels through 2023-05; valid_radiance_pixels from 2023-06 through 2023-07; not emitted thereafter.",
        },
        "scope_note": "Checks output-table arithmetic and the source-denominator convention. It does not re-read all source rasters or certify product calibration/science validity.",
    }
    JSON_OUT.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    for row in results:
        if row["status"] == "FAIL":
            print("FAIL", row)
    if counts.get("FAIL", 0):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
