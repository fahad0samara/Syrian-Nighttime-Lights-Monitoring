from pathlib import Path
import csv
import re
import collections

ROOT = (
    Path(r".")
    / "data/processed/spatial_pilot"
)
OUT = (
    Path(r".")
    / "data/readiness/project_closure_2026_11"
)


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError, OverflowError):
        return None


def main():
    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent
    ensure_outputs_absent((OUT / "monthly_semantic_reconciliation.csv",))

    results = []
    for d in sorted(ROOT.iterdir()):
        if not d.is_dir() or not re.fullmatch(r"20\d{2}_\d{2}", d.name):
            continue
        m = d.name
        specs = [
            ("governorate_metrics", "adm1_pcode"),
            ("governorate_quality", "adm1_pcode"),
            ("governorate_land_water", "adm1_pcode"),
        ]
        for stem, key in specs:
            p = d / f"{stem}_{m}.csv"
            if not p.exists():
                continue
            rows = read(p)
            codes = [r.get(key, "").strip() for r in rows]
            results.append(
                {
                    "month": m,
                    "check": stem + "_rows_codes",
                    "status": "PASS"
                    if len(rows) == 14 and len(set(codes)) == 14 and all(codes)
                    else "REVIEW",
                    "detail": f"rows={len(rows)} unique_codes={len(set(codes))} blank_codes={sum(not c for c in codes)}",
                }
            )
        # national vs summed governorate count fields
        pairs = [
            (
                "governorate_metrics",
                "national_metrics",
                [
                    "total_pixels",
                    "valid_pixels",
                    "fill_pixels",
                    "radiance_sum_float64",
                    "zero_radiance_count",
                    "positive_radiance_count",
                ],
            ),
            (
                "governorate_quality",
                "national_quality",
                [
                    "total_pixels",
                    "q0_count",
                    "q1_count",
                    "q2_count",
                    "q255_count",
                    "num_sum",
                    "num_valid_pixels",
                ],
            ),
            (
                "governorate_land_water",
                "national_land_water",
                [
                    "total_pixels",
                    "class_0_land_desert_count",
                    "class_1_land_no_desert_count",
                    "class_2_inland_water_count",
                    "class_3_sea_water_count",
                    "class_5_coastal_count",
                    "class_255_fill_count",
                ],
            ),
        ]
        for gs, ns, fields in pairs:
            gp = d / f"{gs}_{m}.csv"
            np = d / f"{ns}_{m}.csv"
            if not gp.exists() or not np.exists():
                continue
            gr = read(gp)
            nr = read(np)
            if len(nr) != 1:
                results.append(
                    {
                        "month": m,
                        "check": gs + "_vs_" + ns,
                        "status": "REVIEW",
                        "detail": f"national_rows={len(nr)}",
                    }
                )
                continue
            for field in fields:
                if field not in nr[0] or field not in gr[0]:
                    continue
                vals = [num(r.get(field)) for r in gr]
                nv = num(nr[0].get(field))
                if nv is None or any(v is None for v in vals):
                    continue
                total = sum(vals)
                delta = abs(total - nv)
                tol = max(1e-5, abs(nv) * 1e-9)
                results.append(
                    {
                        "month": m,
                        "check": f"{gs}_sum_vs_{ns}.{field}",
                        "status": "PASS" if delta <= tol else "FAIL",
                        "detail": f"governorate_sum={total:.12g};national={nv:.12g};delta={delta:.6g}",
                    }
                )
    # output
    p = OUT / "monthly_semantic_reconciliation.csv"
    with p.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["month", "check", "status", "detail"])
        w.writeheader()
        w.writerows(results)
    counts = collections.Counter(x["status"] for x in results)
    print("checks", len(results), "status", dict(counts))
    for x in results:
        if x["status"] != "PASS":
            print(x)


if __name__ == "__main__":
    main()
