from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np
from scipy.ndimage import binary_dilation

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)
SOURCE = EVIDENCE / "noaa20_syria_monthly_subsets_2023_01_2025_05.json"
OUT_JSON = EVIDENCE / "noaa20_strict_radiance_tail_sensitivity.json"
OUT_CSV = EVIDENCE / "noaa20_strict_radiance_tail_sensitivity_by_month.csv"
OUT_MD = EVIDENCE / "noaa20_strict_radiance_tail_sensitivity.md"
WINDOWS = {"h21v05": (720, 1919, 1200, 2399), "h22v05": (720, 1919, 0, 719)}
RAD, QA, LWM, PLATFORM = (
    "AllAngle_Composite_Snow_Free",
    "AllAngle_Composite_Snow_Free_Quality",
    "Land_Water_Mask",
    "DNB_Platform",
)
VALID_LWM = (0, 1, 2, 3, 5)
SEED = 20261205
SAMPLE_FRACTION = 0.01


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def boundary(mask: np.ndarray) -> np.ndarray:
    valid = np.isin(mask, VALID_LWM)
    edge = np.zeros(mask.shape, dtype=bool)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == dx == 0:
                continue
            shifted = np.roll(mask, (dy, dx), axis=(0, 1))
            shifted_valid = np.roll(valid, (dy, dx), axis=(0, 1))
            if dy == -1:
                shifted[-1, :] = 255
                shifted_valid[-1, :] = False
            if dy == 1:
                shifted[0, :] = 255
                shifted_valid[0, :] = False
            if dx == -1:
                shifted[:, -1] = 255
                shifted_valid[:, -1] = False
            if dx == 1:
                shifted[:, 0] = 255
                shifted_valid[:, 0] = False
            edge |= valid & shifted_valid & (mask != shifted)
    return edge


def load_pair(rec: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    npz = (ROOT / rec["path"]).resolve()
    if ROOT.resolve() not in npz.parents or not npz.is_file():
        raise FileNotFoundError(npz)
    if npz.stat().st_size != rec["bytes"] or sha256(npz) != rec["sha256"]:
        raise ValueError(f"Subset hash/size mismatch: {rec['path']}")
    with np.load(npz, allow_pickle=False) as z:
        a = {k: z[k] for k in (RAD, QA, LWM, PLATFORM)}
    r0, r1, c0, c1 = WINDOWS[rec["tile"]]
    sp = ROOT / "data/raw/rasters" / rec["snpp_comparison_granule_id"]
    if not sp.is_file():
        raise FileNotFoundError(sp)
    with h5py.File(sp, "r") as h:
        g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
        b = {k: g[k][r0 : r1 + 1, c0 : c1 + 1] for k in (RAD, QA, LWM, PLATFORM)}
    if any(a[k].shape != b[k].shape for k in a):
        raise ValueError(f"Shape mismatch {rec['month']} {rec['tile']}")
    if not np.all(a[PLATFORM] == 1) or not np.all(b[PLATFORM] == 0):
        raise ValueError(f"Platform identity mismatch {rec['month']} {rec['tile']}")
    x, y = a[RAD].astype(np.float64), b[RAD].astype(np.float64)
    valid = (
        np.isfinite(x)
        & np.isfinite(y)
        & (x >= 0)
        & (y >= 0)
        & (x != -999.9)
        & (y != -999.9)
    )
    common = (
        valid
        & (a[QA] == 0)
        & (b[QA] == 0)
        & np.isin(a[LWM], VALID_LWM)
        & np.isin(b[LWM], VALID_LWM)
        & (a[LWM] == b[LWM])
    )
    edges = binary_dilation(
        boundary(a[LWM]) | boundary(b[LWM]),
        structure=np.ones((3, 3), dtype=bool),
        iterations=1,
    )
    strict = common & ~edges
    return x, y, strict, a[LWM]


def sums(x: np.ndarray, y: np.ndarray) -> dict:
    d = x - y
    return {
        "n": int(x.size),
        "sum_x": float(x.sum(dtype=np.float64)),
        "sum_y": float(y.sum(dtype=np.float64)),
        "sum_d": float(d.sum(dtype=np.float64)),
        "sum_abs_d": float(np.abs(d).sum(dtype=np.float64)),
        "sum_sq_d": float(np.dot(d, d)),
        "max_noaa20": float(x.max()) if x.size else None,
        "max_snpp": float(y.max()) if y.size else None,
    }


def metrics(s: dict) -> dict:
    n = s["n"]
    return (
        {
            "n": n,
            "noaa20_mean": s["sum_x"] / n,
            "snpp_mean": s["sum_y"] / n,
            "bias": s["sum_d"] / n,
            "mae": s["sum_abs_d"] / n,
            "rmse": float(np.sqrt(s["sum_sq_d"] / n)),
            "max_noaa20": s["max_noaa20"],
            "max_snpp": s["max_snpp"],
        }
        if n
        else {"n": 0}
    )


def add(dst: dict, src: dict) -> None:
    for k in ("n", "sum_x", "sum_y", "sum_d", "sum_abs_d", "sum_sq_d"):
        dst[k] = dst.get(k, 0) + src[k]
    for k in ("max_noaa20", "max_snpp"):
        if src[k] is not None:
            dst[k] = max(dst.get(k, -np.inf), src[k])


def main() -> None:
    for p in (OUT_JSON, OUT_CSV, OUT_MD):
        if p.exists():
            raise FileExistsError(f"Refusing to overwrite {p}")
    records = json.loads(SOURCE.read_text(encoding="utf-8"))["acquisition"]["files"]
    if len(records) != 58:
        raise ValueError(f"Expected 58 records, got {len(records)}")
    rng = np.random.default_rng(SEED)
    sample_x, sample_y, sample_d, sample_abs_d, sample_max_xy = [], [], [], [], []
    base = {}
    by_month = defaultdict(dict)
    by_class = defaultdict(dict)
    integrity = []
    # Pass 1: exact pooled moments and deterministic 1% spatially uniform sample for robust quantile thresholds.
    for rec in records:
        x, y, strict, lwm = load_pair(rec)
        xx, yy = x[strict], y[strict]
        if xx.size == 0:
            continue
        s = sums(xx, yy)
        add(base, s)
        m = by_month[rec["month"]]
        add(m, s)
        for c in VALID_LWM:
            mask = strict & (lwm == c)
            if mask.any():
                add(by_class[c], sums(x[mask], y[mask]))
        k = max(1, int(strict.size * SAMPLE_FRACTION))
        flat = rng.choice(strict.size, size=k, replace=False)
        keep = strict.ravel()[flat]
        if keep.any():
            xv = x.ravel()[flat][keep]
            yv = y.ravel()[flat][keep]
            dv = xv - yv
            sample_x.append(xv)
            sample_y.append(yv)
            sample_d.append(dv)
            sample_abs_d.append(np.abs(dv))
            sample_max_xy.append(np.maximum(xv, yv))
        integrity.append(
            {
                "path": rec["path"],
                "sha256": rec["sha256"],
                "bytes": rec["bytes"],
                "month": rec["month"],
                "tile": rec["tile"],
                "strict_pairs": int(strict.sum()),
            }
        )
    sx, sy, sd, sad, smx = [
        np.concatenate(v)
        for v in (sample_x, sample_y, sample_d, sample_abs_d, sample_max_xy)
    ]
    q_levels = [0.5, 0.9, 0.95, 0.99, 0.999, 0.9999]
    q_abs = {str(q): float(np.quantile(sad, q)) for q in q_levels}
    q_x = {str(q): float(np.quantile(sx, q)) for q in q_levels}
    q_y = {str(q): float(np.quantile(sy, q)) for q in q_levels}
    q_maxxy = {str(q): float(np.quantile(smx, q)) for q in q_levels}
    # Pass 2: exact full-population contribution of sampled global thresholds.
    thresholds = {
        "abs_diff_p99": q_abs["0.99"],
        "abs_diff_p999": q_abs["0.999"],
        "max_platform_radiance_p99": q_maxxy["0.99"],
        "max_platform_radiance_p999": q_maxxy["0.999"],
    }
    tail = {
        k: {
            "n": 0,
            "sum_abs_d": 0.0,
            "sum_sq_d": 0.0,
            "sum_d": 0.0,
            "sum_x": 0.0,
            "sum_y": 0.0,
        }
        for k in thresholds
    }
    monthly_tail = defaultdict(
        lambda: {
            k: {"n": 0, "sum_abs_d": 0.0, "sum_sq_d": 0.0, "sum_d": 0.0}
            for k in thresholds
        }
    )
    for rec in records:
        x, y, strict, lwm = load_pair(rec)
        xx = x[strict]
        yy = y[strict]
        d = xx - yy
        ad = np.abs(d)
        mx = np.maximum(xx, yy)
        masks = {
            "abs_diff_p99": ad > thresholds["abs_diff_p99"],
            "abs_diff_p999": ad > thresholds["abs_diff_p999"],
            "max_platform_radiance_p99": mx > thresholds["max_platform_radiance_p99"],
            "max_platform_radiance_p999": mx > thresholds["max_platform_radiance_p999"],
        }
        for name, mask in masks.items():
            n = int(mask.sum())
            t = tail[name]
            mt = monthly_tail[rec["month"]][name]
            for dest in (t, mt):
                dest["n"] += n
                dest["sum_abs_d"] += float(ad[mask].sum(dtype=np.float64))
                dest["sum_sq_d"] += float(np.dot(d[mask], d[mask]))
                dest["sum_d"] += float(d[mask].sum(dtype=np.float64))
            if name.startswith("max_platform"):
                t["sum_x"] += float(xx[mask].sum(dtype=np.float64))
                t["sum_y"] += float(yy[mask].sum(dtype=np.float64))
    n = base["n"]
    total_abs = base["sum_abs_d"]
    total_sq = base["sum_sq_d"]
    for name, t in tail.items():
        t["share_of_total_abs_error"] = t["sum_abs_d"] / total_abs
        t["share_of_total_squared_error"] = t["sum_sq_d"] / total_sq
        t["share_of_pairs"] = t["n"] / n
        t["mean_bias_in_tail"] = t["sum_d"] / t["n"] if t["n"] else None
    # Sample-based robust quantiles and trimmed metrics; exact aggregate sums for thresholds are reported separately.
    robust = {}
    for q in (0.99, 0.999):
        cut = q_abs[str(q)]
        mask = sad <= cut
        robust[str(q)] = {
            "sample_pairs": int(mask.sum()),
            "sample_bias": float(sd[mask].mean()),
            "sample_mae": float(sad[mask].mean()),
            "sample_rmse": float(np.sqrt(np.mean(sd[mask] ** 2))),
            "abs_diff_cutoff": cut,
        }
    monthly = {}
    for month, s in sorted(by_month.items()):
        mm = metrics(s)
        mm["tail_contribution"] = {
            k: {
                "n": v["n"],
                "share_of_month_squared_error": (
                    v["sum_sq_d"] / s["sum_sq_d"] if s["sum_sq_d"] else None
                ),
                "share_of_month_abs_error": (
                    v["sum_abs_d"] / s["sum_abs_d"] if s["sum_abs_d"] else None
                ),
            }
            for k, v in monthly_tail[month].items()
        }
        monthly[month] = mm
    classes = {str(c): metrics(s) for c, s in sorted(by_class.items())}
    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "audit": "Strict QA0 + identical valid LWM + one-pixel boundary-neighborhood exclusion; radiance tail sensitivity",
        "sample": {
            "method": "deterministic 1% simple random sample of each paired tile-month array; seed 20261205; thresholds approximate, all threshold tail contributions then counted exactly on full population",
            "seed": SEED,
            "fraction_per_tile_month": SAMPLE_FRACTION,
            "sample_pairs": int(sad.size),
            "quantile_levels": q_levels,
            "abs_diff_quantiles": q_abs,
            "noaa20_radiance_quantiles": q_x,
            "snpp_radiance_quantiles": q_y,
            "max_of_platform_radiances_quantiles": q_maxxy,
        },
        "population": {
            "strict_pairs": n,
            "tile_month_records_verified": len(integrity),
            "exact_pooled_metrics": metrics(base),
            "strict_class_metrics": classes,
        },
        "tail_thresholds": thresholds,
        "tail_contributions_exact_full_population": tail,
        "sample_based_trimmed_metrics": robust,
        "by_month": monthly,
        "interpretation": {
            "rmse_vs_mae": "RMSE sensitivity to large absolute pair differences is quantified by exact contribution shares above sample-derived thresholds.",
            "radiance_tail": "High-radiance tail thresholds use the maximum of the two platform values per pair; tail shares are exact after threshold selection.",
            "quantile_precision": "Quantile thresholds are sample estimates, not exact full-population quantiles; tail counts and error contributions above those thresholds are exact.",
            "no_correction_applied": True,
            "raw_inputs_modified": False,
            "production_outputs_modified": False,
            "platform_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
        },
        "source_integrity": {"records": integrity},
    }
    with OUT_JSON.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write("\n")
    rows = []
    for month, v in monthly.items():
        row = {
            "month": month,
            **{
                k: v[k]
                for k in (
                    "n",
                    "noaa20_mean",
                    "snpp_mean",
                    "bias",
                    "mae",
                    "rmse",
                    "max_noaa20",
                    "max_snpp",
                )
            },
        }
        for name, t in v["tail_contribution"].items():
            row[name + "_n"] = t["n"]
            row[name + "_share_sqerr"] = t["share_of_month_squared_error"]
            row[name + "_share_abserr"] = t["share_of_month_abs_error"]
        rows.append(row)
    with OUT_CSV.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    lines = [
        "# NOAA-20 / Suomi-NPP strict radiance tail sensitivity",
        "",
        "## Sampled distribution thresholds",
        "",
        f"Deterministic sample: {sad.size:,} paired pixels (1% per tile-month; seed {SEED}). Thresholds are sample-derived; full-population tail counts and error sums are exact above those thresholds.",
        "",
        "| Metric | p50 | p90 | p95 | p99 | p99.9 | p99.99 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for label, vals in (
        ("Absolute pair difference", q_abs),
        ("NOAA-20 radiance", q_x),
        ("Suomi-NPP radiance", q_y),
        ("Maximum platform radiance", q_maxxy),
    ):
        lines.append(
            "| "
            + label
            + " | "
            + " | ".join(f"{vals[str(q)]:.6g}" for q in q_levels)
            + " |"
        )
    lines += [
        "",
        "## Exact contribution of upper error tails",
        "",
        "| Tail | Pair share | Share of absolute error | Share of squared error | Tail mean bias |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, t in tail.items():
        lines.append(
            f"| {name} | {t['share_of_pairs']:.4%} | {t['share_of_total_abs_error']:.4%} | {t['share_of_total_squared_error']:.4%} | {t['mean_bias_in_tail']:.6f} |"
        )
    lines += [
        "",
        "## Robust sample-based metrics after trimming largest absolute differences",
        "",
        "| Retained sample | Bias | MAE | RMSE | Cutoff |",
        "|---|---:|---:|---:|---:|",
    ]
    for q, v in robust.items():
        lines.append(
            f"| Lower {float(q) * 100:g}% | {v['sample_bias']:.6f} | {v['sample_mae']:.6f} | {v['sample_rmse']:.6f} | {v['abs_diff_cutoff']:.6f} |"
        )
    lines += [
        "",
        "## Monthly diagnostics",
        "",
        "| Month | N | Bias | MAE | RMSE | Max NOAA-20 | Max SNPP |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for m, v in monthly.items():
        lines.append(
            f"| {m} | {v['n']:,} | {v['bias']:.6f} | {v['mae']:.6f} | {v['rmse']:.6f} | {v['max_noaa20']:.3f} | {v['max_snpp']:.3f} |"
        )
    lines += [
        "",
        "## Interpretation guardrails",
        "",
        "The 1% sample supplies approximate quantile cutoffs. Tail counts and sums above those cutoffs are exact over the strict paired population. The trimmed summaries are sample-based and are sensitivity diagnostics, not calibrated estimates. Large radiance outliers may reflect genuine bright sources, residual product artifacts, or platform-specific processing; this audit alone cannot distinguish them. No observations were deleted from source data, and no correction or production change was made.",
        "",
        "## Reproduction",
        "",
        "- Script: `scripts/audit_noaa20_strict_radiance_tail_sensitivity.py`",
        "- JSON: `noaa20_strict_radiance_tail_sensitivity.json`",
        "- CSV: `noaa20_strict_radiance_tail_sensitivity_by_month.csv`",
        "",
    ]
    with OUT_MD.open("x", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print(
        json.dumps(
            {
                "status": "PASS",
                "strict_pairs": n,
                "sample_pairs": int(sad.size),
                "population": result["population"]["exact_pooled_metrics"],
                "quantiles_abs_diff": q_abs,
                "tail_contributions": tail,
                "trimmed": robust,
                "november_2023": monthly.get("2023-11"),
                "june_2024": monthly.get("2024-06"),
                "platform_gate": result["interpretation"]["platform_gate"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
