from pathlib import Path
import csv
import json
import collections

ROOT = Path("C:\\Users\\fahad\\OneDrive\\Desktop\\Syrian Nighttime Lights Monitoring")
BASE = ROOT / "data/processed/spatial_pilot"
OUT = ROOT / "data/readiness/project_closure_2026_11"


def add(checks, m, k, a, b, tol):
    try:
        av = float(a)
        bv = float(b)
    except (TypeError, ValueError, OverflowError):
        return
    delta = abs(av - bv)
    checks.append(
        {
            "month": m,
            "field": k,
            "stored_summary": bv,
            "raw_recalculation": av,
            "abs_delta": delta,
            "status": "PASS" if delta <= tol else "FAIL",
        }
    )


def main():
    output_path = OUT / "snow_covered_summary_reconciliation.csv"
    from scripts.safe_audit_outputs import ensure_outputs_absent

    ensure_outputs_absent([output_path])
    raw = {
        r["month"]: r
        for r in csv.DictReader(
            (OUT / "snow_covered_layer_29_month_audit.csv").open(encoding="utf-8-sig")
        )
    }
    checks = []
    for m, rr in raw.items():
        p = BASE / m
        sums = list(p.glob("*summary.json"))
        if not sums:
            continue
        d = None
        src = None
        for sp in sums:
            try:
                x = json.loads(sp.read_text(encoding="utf-8-sig"))
            except (json.JSONDecodeError, OSError, UnicodeDecodeError):
                continue
            candidates = []
            if isinstance(x.get("snow_covered_audit"), dict):
                candidates.append(("snow_covered_audit", x["snow_covered_audit"]))
            for parent in ["national_summary", "national_metrics"]:
                if isinstance(x.get(parent), dict):
                    for key in [
                        "snow_covered_layer_audit",
                        "snow_covered_layer",
                        "snow_covered_audit",
                    ]:
                        if isinstance(x[parent].get(key), dict):
                            candidates.append((parent + "." + key, x[parent][key]))
            for key in ["snow_covered_layer", "snow_covered_audit"]:
                if isinstance(x.get(key), dict):
                    candidates.append((key, x[key]))
            if candidates:
                d = candidates[0][1]
                src = sp.name + "::" + candidates[0][0]
                break
        if not d:
            continue
        mapping = {
            "valid_pixels": ["valid_pixels", "valid_cells"],
            "fill_pixels": ["fill_pixels", "fill_cells"],
            "mean_radiance_float64": ["mean_radiance", "mean_radiance_nw"],
            "max_radiance": ["max_radiance", "max_radiance_nw"],
            "radiance_sum_float64": ["radiance_sum", "radiance_sum_float64"],
            "median_radiance_float32": ["median_radiance"],
            "p25_float32": ["p25_radiance"],
            "p75_float32": ["p75_radiance"],
            "p95_float32": ["p95_radiance"],
            "p99_float32": ["p99_radiance"],
        }
        for k, cands in mapping.items():
            val = next((d[c] for c in cands if c in d), None)
            if val is not None:
                tol = 0.0001 if k == "radiance_sum_float64" else 5.1e-05
                add(checks, m, k, rr[k], val, tol)
        if src:
            for x in checks:
                if x["month"] == m:
                    x["source_summary"] = src
    p = OUT / "snow_covered_summary_reconciliation.csv"
    with p.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "month",
                "source_summary",
                "field",
                "stored_summary",
                "raw_recalculation",
                "abs_delta",
                "status",
            ],
        )
        w.writeheader()
        w.writerows(checks)
    print(
        "checks",
        len(checks),
        "statuses",
        dict(collections.Counter((x["status"] for x in checks))),
        "months",
        len(set((x["month"] for x in checks))),
    )
    for x in checks:
        if x["status"] != "PASS":
            print(x)


if __name__ == "__main__":
    main()
