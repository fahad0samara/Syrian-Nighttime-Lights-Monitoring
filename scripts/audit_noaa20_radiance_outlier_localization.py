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
OUT_JSON = EVIDENCE / "noaa20_radiance_outlier_localization.json"
OUT_DIFF = EVIDENCE / "noaa20_top_1000_abs_pair_differences.csv"
OUT_RAD = EVIDENCE / "noaa20_top_1000_pair_radiance_maxima.csv"
WINDOWS = {"h21v05": (720, 1919, 1200, 2399), "h22v05": (720, 1919, 0, 719)}
RAD = "AllAngle_Composite_Snow_Free"
QA = "AllAngle_Composite_Snow_Free_Quality"
LWM = "Land_Water_Mask"
PLATFORM = "DNB_Platform"
NUM = "AllAngle_Composite_Snow_Free_Num"
VALID = (0, 1, 2, 3, 5)
TOP = 1000


def sha256(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1024 * 1024), b""):
            h.update(c)
    return h.hexdigest()


def boundary(mask):
    valid = np.isin(mask, VALID)
    edge = np.zeros(mask.shape, dtype=bool)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == dx == 0:
                continue
            sm = np.roll(mask, (dy, dx), axis=(0, 1))
            sv = np.roll(valid, (dy, dx), axis=(0, 1))
            if dy == -1:
                sm[-1, :] = 255
                sv[-1, :] = False
            if dy == 1:
                sm[0, :] = 255
                sv[0, :] = False
            if dx == -1:
                sm[:, -1] = 255
                sv[:, -1] = False
            if dx == 1:
                sm[:, 0] = 255
                sv[:, 0] = False
            edge |= valid & sv & (mask != sm)
    return edge


def main():
    for p in (OUT_JSON, OUT_DIFF, OUT_RAD):
        if p.exists():
            raise FileExistsError(p)
    recs = json.loads(SOURCE.read_text(encoding="utf-8"))["acquisition"]["files"]
    if len(recs) != 58:
        raise ValueError(f"Expected 58 records, got {len(recs)}")
    diff_candidates = []
    rad_candidates = []
    counts = {
        p: {str(t): 0 for t in (100, 500, 1000, 3000)} for p in ("noaa20", "snpp")
    }
    class_counts = defaultdict(
        lambda: {
            "noaa20_gt100": 0,
            "snpp_gt100": 0,
            "either_gt100": 0,
            "either_gt500": 0,
            "either_gt1000": 0,
            "either_gt3000": 0,
        }
    )
    num_summary = defaultdict(
        lambda: {
            "n": 0,
            "noaa20_num_sum": 0,
            "snpp_num_sum": 0,
            "noaa20_num_zero": 0,
            "snpp_num_zero": 0,
        }
    )
    integrity = []
    source_attrs = {}
    for rec in recs:
        npz = (ROOT / rec["path"]).resolve()
        if ROOT.resolve() not in npz.parents or not npz.is_file():
            raise FileNotFoundError(npz)
        if npz.stat().st_size != rec["bytes"] or sha256(npz) != rec["sha256"]:
            raise ValueError("NOAA subset SHA/size mismatch " + rec["path"])
        with np.load(npz, allow_pickle=False) as z:
            a = {k: z[k] for k in (RAD, QA, LWM, PLATFORM, NUM) if k in z.files}
        if NUM not in a:
            raise KeyError("NOAA subset missing Num: " + rec["path"])
        r0, r1, c0, c1 = WINDOWS[rec["tile"]]
        sp = ROOT / "data/raw/rasters" / rec["snpp_comparison_granule_id"]
        with h5py.File(sp, "r") as h:
            g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            b = {
                k: g[k][r0 : r1 + 1, c0 : c1 + 1] for k in (RAD, QA, LWM, PLATFORM, NUM)
            }
            if not source_attrs:
                source_attrs["snpp_radiance"] = {
                    k: (str(g[RAD].attrs[k])) for k in g[RAD].attrs
                }
        x = a[RAD].astype(np.float64)
        y = b[RAD].astype(np.float64)
        d = x - y
        ad = np.abs(d)
        mx = np.maximum(x, y)
        valid = (
            np.isfinite(x)
            & np.isfinite(y)
            & (x >= 0)
            & (y >= 0)
            & (x != -999.9)
            & (y != -999.9)
        )
        strict = (
            valid
            & (a[QA] == 0)
            & (b[QA] == 0)
            & np.isin(a[LWM], VALID)
            & np.isin(b[LWM], VALID)
            & (a[LWM] == b[LWM])
        )
        strict &= ~binary_dilation(
            boundary(a[LWM]) | boundary(b[LWM]),
            structure=np.ones((3, 3), dtype=bool),
            iterations=1,
        )
        xx = x[strict]
        yy = y[strict]
        cc = a[LWM][strict]
        na = a[NUM][strict]
        nb = b[NUM][strict]
        for c in VALID:
            cm = cc == c
            if cm.any():
                z = class_counts[c]
                z["noaa20_gt100"] += int((xx[cm] > 100).sum())
                z["snpp_gt100"] += int((yy[cm] > 100).sum())
                for t in (100, 500, 1000, 3000):
                    z[f"either_gt{t}"] += int(((xx[cm] > t) | (yy[cm] > t)).sum())
        for plat, v in (("noaa20", xx), ("snpp", yy)):
            for t in (100, 500, 1000, 3000):
                counts[plat][str(t)] += int((v > t).sum())
        for label, mask in (
            ("all", np.ones(xx.shape, dtype=bool)),
            ("either_gt100", (xx > 100) | (yy > 100)),
            ("either_gt500", (xx > 500) | (yy > 500)),
            ("either_gt1000", (xx > 1000) | (yy > 1000)),
            ("either_gt3000", (xx > 3000) | (yy > 3000)),
        ):
            z = num_summary[label]
            z["n"] += int(mask.sum())
            z["noaa20_num_sum"] += int(na[mask].sum(dtype=np.uint64))
            z["snpp_num_sum"] += int(nb[mask].sum(dtype=np.uint64))
            z["noaa20_num_zero"] += int((na[mask] == 0).sum())
            z["snpp_num_zero"] += int((nb[mask] == 0).sum())
        # Candidate top-k by absolute difference and by maximum radiance, retaining source pixel coordinates.
        for kind, values, dest in (
            ("abs_diff", ad, diff_candidates),
            ("max_radiance", mx, rad_candidates),
        ):
            vals = values[strict]
            if vals.size == 0:
                continue
            k = min(TOP, vals.size)
            ix = np.argpartition(vals, -k)[-k:]
            rows, cols = np.nonzero(
                strict
            )  # stable flat-index mapping for strict positions
            # Instead map flattened strict positions through argwhere once per pair.
            coords = np.argwhere(strict)
            for q in ix:
                rr, cl = coords[q]
                av = float(x[rr, cl])
                bv = float(y[rr, cl])
                delta = av - bv
                dest.append(
                    {
                        "month": rec["month"],
                        "tile": rec["tile"],
                        "row_in_subset": int(rr),
                        "col_in_subset": int(cl),
                        "row_in_hdf5": int(r0 + rr),
                        "col_in_hdf5": int(c0 + cl),
                        "noaa20_radiance": av,
                        "snpp_radiance": bv,
                        "noaa20_minus_snpp": delta,
                        "abs_difference": abs(delta),
                        "max_platform_radiance": max(av, bv),
                        "lwm_class": int(a[LWM][rr, cl]),
                        "noaa20_qa": int(a[QA][rr, cl]),
                        "snpp_qa": int(b[QA][rr, cl]),
                        "noaa20_num": int(a[NUM][rr, cl]),
                        "snpp_num": int(b[NUM][rr, cl]),
                    }
                )
        integrity.append(
            {
                "month": rec["month"],
                "tile": rec["tile"],
                "strict_pairs": int(strict.sum()),
                "noaa20_subset_sha256": rec["sha256"],
                "snpp_granule": rec["snpp_comparison_granule_id"],
                "noaa20_granule": rec["source_granule_id"],
            }
        )
    # Global top-k exact from per-record candidates.
    diff_candidates = sorted(
        diff_candidates, key=lambda z: z["abs_difference"], reverse=True
    )[:TOP]
    rad_candidates = sorted(
        rad_candidates, key=lambda z: z["max_platform_radiance"], reverse=True
    )[:TOP]
    for path, rows in ((OUT_DIFF, diff_candidates), (OUT_RAD, rad_candidates)):
        with path.open("x", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "strict_population_pairs": sum(x["strict_pairs"] for x in integrity),
        "top_k": TOP,
        "radiance_threshold_counts": counts,
        "threshold_counts_by_lwm_class": {str(k): v for k, v in class_counts.items()},
        "observation_count_diagnostics": {
            k: {
                **v,
                "noaa20_num_mean": v["noaa20_num_sum"] / v["n"] if v["n"] else None,
                "snpp_num_mean": v["snpp_num_sum"] / v["n"] if v["n"] else None,
            }
            for k, v in num_summary.items()
        },
        "top_abs_difference": diff_candidates[:20],
        "top_radiance_maxima": rad_candidates[:20],
        "metadata_attributes": source_attrs,
        "source_integrity": integrity,
        "interpretation": {
            "QA0_both_platforms": True,
            "same_valid_lwm_and_strict_interior": True,
            "Num_is_observation_count_not_radiance_quality_score": "Num is reported for diagnosis only; it is not used as a filter.",
            "no_correction_applied": True,
            "production_outputs_modified": False,
            "raw_inputs_modified": False,
            "platform_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
        },
        "outputs": {
            "top_abs_difference_csv": OUT_DIFF.name,
            "top_radiance_maxima_csv": OUT_RAD.name,
        },
    }
    with OUT_JSON.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(
        json.dumps(
            {
                "status": "PASS",
                "strict_population_pairs": summary["strict_population_pairs"],
                "threshold_counts": counts,
                "by_class": summary["threshold_counts_by_lwm_class"],
                "num": summary["observation_count_diagnostics"],
                "top_abs_difference": diff_candidates[:10],
                "top_radiance_maxima": rad_candidates[:10],
                "metadata_attributes": source_attrs,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
