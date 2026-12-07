from pathlib import Path
import csv
import json
import math
from collections import Counter

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

ROOT = Path(r".")
SRC = ROOT / "data/processed/spatial_pilot"
OUT = ROOT / "data/readiness/project_closure_2026_11"


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def num(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def add(checks, month, table, metric, diff, tol=0.01):
    checks.append(
        {
            "month": month,
            "table": table,
            "metric": metric,
            "difference": diff,
            "tolerance": tol,
            "status": "PASS" if abs(diff) <= tol else "FAIL",
        }
    )


def write_outputs(checks, summary, output_dir=OUT):
    """Publish the national/governorate reconciliation CSV/JSON pair together."""
    output_dir = Path(output_dir)
    csv_name = "national_governorate_reconciliation_audit.csv"
    json_name = "national_governorate_reconciliation_audit.json"
    fields = ["month", "table", "metric", "difference", "tolerance", "status"]

    def build(stage: Path) -> None:
        with (stage / csv_name).open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(checks)
        (stage / json_name).write_text(
            json.dumps(summary, indent=2) + "\\n", encoding="utf-8"
        )

    return run_staged_output_set(
        output_dir,
        "national_governorate_reconciliation_audit",
        [csv_name, json_name],
        build,
    )


def main():
    output_paths = [
        OUT / "national_governorate_reconciliation_audit.csv",
        OUT / "national_governorate_reconciliation_audit.json",
    ]
    existing = [path for path in output_paths if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing evidence: "
            + ", ".join(str(path) for path in existing)
        )
    OUT.mkdir(parents=True, exist_ok=True)
    checks = []
    for d in sorted(SRC.iterdir()):
        if not d.is_dir() or len(d.name) != 7 or d.name[4] != "_":
            continue
        m = d.name
        for stem in ["metrics", "quality", "land_water"]:
            nf = d / f"national_{stem}_{m}.csv"
            gf = d / f"governorate_{stem}_{m}.csv"
            if not nf.exists() or not gf.exists():
                continue
            nr_rows = read(nf)
            gr = read(gf)
            if len(nr_rows) != 1 or len(gr) != 14:
                add(
                    checks,
                    m,
                    stem,
                    "row_cardinality",
                    len(nr_rows) - 1 if len(nr_rows) != 1 else len(gr) - 14,
                    0,
                )
                continue
            n = nr_rows[0]
            # Additive counts; percentages are tested separately from their stated denominators.
            countcols = [
                c
                for c in n
                if c.endswith("_count")
                or c
                in [
                    "total_pixels",
                    "valid_pixels",
                    "fill_pixels",
                    "num_valid_pixels",
                    "num_fill_count",
                ]
            ]
            for c in countcols:
                vals = [num(r.get(c)) for r in gr]
                nv = num(n.get(c))
                if nv is not None and vals and all(v is not None for v in vals):
                    add(checks, m, stem, c, nv - sum(vals))
            # National means are pooled across the governorate pixel populations, not unweighted averages.
            if stem == "metrics" and num(n.get("mean_radiance")) is not None:
                sums = [num(r.get("radiance_sum_float64")) for r in gr]
                counts = [num(r.get("valid_pixels")) for r in gr]
                if all(x is not None for x in sums + counts) and sum(counts) > 0:
                    expected = sum(sums) / sum(counts)
                    add(
                        checks,
                        m,
                        stem,
                        "mean_radiance_pooled_vs_national",
                        num(n["mean_radiance"]) - expected,
                        0.000051,
                    )
            if stem == "quality" and num(n.get("num_mean")) is not None:
                # Num means pooled using the national Num valid population where source counts support it.
                ns = num(n.get("num_sum"))
                nv = num(n.get("num_valid_pixels"))
                if ns is not None and nv:
                    add(
                        checks,
                        m,
                        stem,
                        "num_mean_vs_national_sum_population",
                        num(n["num_mean"]) - ns / nv,
                        0.000051,
                    )
            # Recompute published percentages from national counts and denominators.
            pct_pairs = []
            if stem == "metrics":
                pct_pairs = [
                    ("valid_coverage_pct", "valid_pixels", "total_pixels"),
                    ("zero_radiance_pct", "zero_radiance_count", "valid_pixels"),
                ]
            if stem == "quality":
                pct_pairs = [
                    (c, c.replace("_pct_all", "_count"), "total_pixels")
                    for c in n
                    if c.endswith("_pct_all")
                ]
            if stem == "land_water":
                pct_pairs = [
                    (c, c.replace("_pct", "_count"), "total_pixels")
                    for c in n
                    if c.endswith("_pct") and c.replace("_pct", "_count") in n
                ]
            for pct, count, den in pct_pairs:
                a = num(n.get(pct))
                c = num(n.get(count))
                dv = num(n.get(den))
                if a is not None and c is not None and dv:
                    # Source files use varying explicit decimal precision; allow half of last displayed unit, up to 1e-4.
                    decimals = len(n[pct].split(".")[-1]) if "." in n[pct] else 0
                    tol = max(0.000051, 0.5 * 10 ** (-decimals) + 1e-12)
                    expected = c / dv * 100
                    add(checks, m, stem, pct + "_formula", a - expected, tol)
    # Output evidence
    counts = Counter(x["status"] for x in checks)
    summary = {
        "audit": "national_vs_governorate_source_reconciliation",
        "months_checked": sorted({x["month"] for x in checks}),
        "checks_total": len(checks),
        "status_counts": dict(counts),
        "table_month_pairs": len({(x["month"], x["table"]) for x in checks}),
        "method": "Additive count conservation; pooled radiance mean from governorate radiance sums and valid pixel counts; national Num mean checked against national Num sum/valid population; published national percentages recomputed from count and declared denominator. Quantiles are not additive and are not compared.",
        "scope_note": "Only months with both national and 14-governorate source tables are tested. This verifies arithmetic consistency, not calibration, product accuracy, or scientific validity.",
    }
    publication = write_outputs(checks, summary, OUT)
    summary["publication"] = publication
    print(json.dumps(summary, indent=2))
    for x in checks:
        if x["status"] == "FAIL":
            print("FAIL", x)
    if counts.get("FAIL", 0):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
