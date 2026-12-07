from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np
from scipy.ndimage import binary_dilation

ROOT = Path(__file__).resolve().parents[1]
E = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)
SOURCE = E / "noaa20_syria_monthly_subsets_2023_01_2025_05.json"
OUT_JSON = E / "noaa20_hotspot_neighborhood_conservation.json"
OUT_CSV = E / "noaa20_hotspot_neighborhood_conservation.csv"
WINDOWS = {"h21v05": (720, 1919, 1200, 2399), "h22v05": (720, 1919, 0, 719)}
RAD = "AllAngle_Composite_Snow_Free"
QA = "AllAngle_Composite_Snow_Free_Quality"
LWM = "Land_Water_Mask"
PLATFORM = "DNB_Platform"
VALID = (0, 1, 2, 3, 5)
SITES = [
    {
        "id": "west_euphrates_cluster",
        "tile": "h21v05",
        "row": 1220,
        "col": 1907,
        "lat": 34.9145833333,
        "lon": 37.9479166667,
    },
    {
        "id": "southeast_cluster",
        "tile": "h22v05",
        "row": 1221,
        "col": 198,
        "lat": 34.9104166667,
        "lon": 40.8270833333,
    },
    {
        "id": "northeast_cluster_a",
        "tile": "h22v05",
        "row": 740,
        "col": 455,
        "lat": 36.9145833333,
        "lon": 41.8979166667,
    },
    {
        "id": "northeast_cluster_b",
        "tile": "h22v05",
        "row": 733,
        "col": 511,
        "lat": 36.94375,
        "lon": 42.13125,
    },
    {
        "id": "southwest_cluster",
        "tile": "h21v05",
        "row": 1268,
        "col": 1591,
        "lat": 34.7145833333,
        "lon": 36.63125,
    },
]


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
    for p in (OUT_JSON, OUT_CSV):
        if p.exists():
            raise FileExistsError(p)
    recs = json.loads(SOURCE.read_text(encoding="utf-8"))["acquisition"]["files"]
    if len(recs) != 58:
        raise ValueError(f"Expected 58 records, got {len(recs)}")
    rows = []
    integrity = []
    for rec in recs:
        npz = (ROOT / rec["path"]).resolve()
        if ROOT.resolve() not in npz.parents or not npz.is_file():
            raise FileNotFoundError(npz)
        if npz.stat().st_size != rec["bytes"] or sha256(npz) != rec["sha256"]:
            raise ValueError("Subset SHA/size mismatch " + rec["path"])
        with np.load(npz, allow_pickle=False) as z:
            a = {k: z[k] for k in (RAD, QA, LWM, PLATFORM)}
        r0, r1, c0, c1 = WINDOWS[rec["tile"]]
        sp = ROOT / "data/raw/rasters" / rec["snpp_comparison_granule_id"]
        with h5py.File(sp, "r") as h:
            g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            b = {k: g[k][r0 : r1 + 1, c0 : c1 + 1] for k in (RAD, QA, LWM, PLATFORM)}
        if not np.all(a[PLATFORM] == 1) or not np.all(b[PLATFORM] == 0):
            raise ValueError(
                "Platform identity mismatch " + rec["month"] + " " + rec["tile"]
            )
        x = a[RAD].astype(np.float64)
        y = b[RAD].astype(np.float64)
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
            & np.isin(a[LWM], VALID)
            & np.isin(b[LWM], VALID)
            & (a[LWM] == b[LWM])
        )
        strict = common & ~binary_dilation(
            boundary(a[LWM]) | boundary(b[LWM]),
            structure=np.ones((3, 3), dtype=bool),
            iterations=1,
        )
        for site in SITES:
            if site["tile"] != rec["tile"]:
                continue
            rr = site["row"] - r0
            cc = site["col"] - c0
            for size in (1, 3, 5):
                rad = size // 2
                sl = (slice(rr - rad, rr + rad + 1), slice(cc - rad, cc + rad + 1))
                sx = x[sl]
                sy = y[sl]
                sm = strict[sl]
                if size == 1:
                    n = int(sm.sum())
                    sumx = float(sx[sm].sum()) if n else None
                    sumy = float(sy[sm].sum()) if n else None
                else:
                    n = int(sm.sum())
                    sumx = float(sx[sm].sum()) if n else None
                    sumy = float(sy[sm].sum()) if n else None
                if n:
                    diff = sumx - sumy
                    mean_bias = diff / n
                    denom = (sumx + sumy) / 2
                    rel_bias = diff / denom if denom else None
                    meanx = sumx / n
                    meany = sumy / n
                    maxx = float(sx[sm].max())
                    maxy = float(sy[sm].max())
                else:
                    diff = mean_bias = rel_bias = meanx = meany = maxx = maxy = None
                rows.append(
                    {
                        "site_id": site["id"],
                        "tile": site["tile"],
                        "latitude": site["lat"],
                        "longitude": site["lon"],
                        "month": rec["month"],
                        "window_size": size,
                        "strict_valid_pixels": n,
                        "window_noaa20_sum": sumx,
                        "window_snpp_sum": sumy,
                        "window_sum_bias": diff,
                        "window_mean_noaa20": meanx,
                        "window_mean_snpp": meany,
                        "window_mean_bias": mean_bias,
                        "window_relative_sum_bias": rel_bias,
                        "window_max_noaa20": maxx,
                        "window_max_snpp": maxy,
                        "center_strict_valid": bool(strict[rr, cc])
                        if size > 1
                        else bool(n),
                    }
                )
        integrity.append(
            {"month": rec["month"], "tile": rec["tile"], "sha256": rec["sha256"]}
        )
    summaries = []
    for site in SITES:
        s = {
            "site_id": site["id"],
            "tile": site["tile"],
            "latitude": site["lat"],
            "longitude": site["lon"],
        }
        for size in (1, 3, 5):
            z = [
                r
                for r in rows
                if r["site_id"] == site["id"]
                and r["window_size"] == size
                and r["strict_valid_pixels"] > 0
            ]
            if z:
                biases = np.array([r["window_mean_bias"] for r in z])
                rel = np.array(
                    [
                        r["window_relative_sum_bias"]
                        for r in z
                        if r["window_relative_sum_bias"] is not None
                    ]
                )
                s[f"{size}x{size}"] = {
                    "months_with_valid_pairs": len(z),
                    "mean_bias_per_valid_pixel": float(biases.mean()),
                    "median_bias_per_valid_pixel": float(np.median(biases)),
                    "mean_relative_sum_bias": float(rel.mean()) if rel.size else None,
                    "median_relative_sum_bias": float(np.median(rel))
                    if rel.size
                    else None,
                    "months_positive_sum_bias": int(
                        sum(r["window_sum_bias"] > 0 for r in z)
                    ),
                    "months_negative_sum_bias": int(
                        sum(r["window_sum_bias"] < 0 for r in z)
                    ),
                }
        summaries.append(s)
    pooled_neighborhood = {}
    for size in (1, 3, 5):
        valid_rows = [
            r for r in rows if r["window_size"] == size and r["strict_valid_pixels"] > 0
        ]
        total_x = sum(r["window_noaa20_sum"] for r in valid_rows)
        total_y = sum(r["window_snpp_sum"] for r in valid_rows)
        total_n = sum(r["strict_valid_pixels"] for r in valid_rows)
        relative = [
            r["window_relative_sum_bias"]
            for r in valid_rows
            if r["window_relative_sum_bias"] is not None
        ]
        pooled_neighborhood[str(size)] = {
            "site_month_windows": len(valid_rows),
            "strict_valid_pixel_cells": total_n,
            "pooled_noaa20_radiance_sum": total_x,
            "pooled_snpp_radiance_sum": total_y,
            "pooled_sum_bias": total_x - total_y,
            "pooled_relative_sum_bias": (total_x - total_y) / ((total_x + total_y) / 2)
            if total_x + total_y
            else None,
            "pooled_mean_bias_per_valid_pixel": (total_x - total_y) / total_n
            if total_n
            else None,
            "mean_month_window_relative_bias": float(np.mean(relative))
            if relative
            else None,
            "mean_absolute_month_window_relative_bias": float(np.mean(np.abs(relative)))
            if relative
            else None,
        }
    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "selected_hotspot_centers": SITES,
        "selection_basis": "High-recurrence pixels in the independently computed top-1000 pair-difference and top-1000 radiance lists; five geographically separated centers selected to test local radiance conservation.",
        "method": {
            "windows": "1x1 center, 3x3, and 5x5 pixel neighborhoods",
            "mask": "QA=0 on both platforms, same valid LWM class per cell, and exclusion of one-pixel neighborhoods around either platform class boundary",
            "statistics": "paired sum, mean per valid pixel, relative sum bias, and local maximum",
            "georeferencing": "HDF-EOS geographic grid; 10-degree tiles at 2400 pixels per side; pixel-center coordinates.",
        },
        "timeseries_rows": len(rows),
        "site_summaries": summaries,
        "pooled_neighborhood_comparison": pooled_neighborhood,
        "source_integrity": {
            "verified_tile_month_records": len(integrity),
            "records": integrity,
        },
        "interpretation": {
            "purpose": "Test whether large single-pixel discrepancies are reduced when radiance is aggregated over small neighborhoods, which would be consistent with spatial redistribution/point-spread/geolocation effects but would not prove a specific cause.",
            "no_correction_applied": True,
            "raw_inputs_modified": False,
            "production_outputs_modified": False,
            "platform_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
        },
    }
    with OUT_JSON.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write("\n")
    with OUT_CSV.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(
        json.dumps(
            {"status": "PASS", "timeseries_rows": len(rows), "summaries": summaries},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
