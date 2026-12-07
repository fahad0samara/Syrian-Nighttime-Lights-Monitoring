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
OUT_JSON = E / "noaa20_hotspot_radiance_centroid_shift.json"
OUT_CSV = E / "noaa20_hotspot_radiance_centroid_shift.csv"
OUT_MD = E / "noaa20_hotspot_radiance_centroid_shift.md"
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


def centroid(values, rows, cols, mode):
    if mode == "raw":
        weights = np.maximum(values, 0.0)
    elif mode == "background_subtracted":
        weights = np.maximum(values - float(np.median(values)), 0.0)
    else:
        raise ValueError(mode)
    total = float(weights.sum(dtype=np.float64))
    if total <= 0:
        return None
    return float(np.dot(weights, rows) / total), float(np.dot(weights, cols) / total)


def summarize(rows):
    out = {}
    for size in (3, 5):
        for mode in ("raw", "background_subtracted"):
            z = [
                r for r in rows if r["window_size"] == size and r["weight_mode"] == mode
            ]
            dr = np.array([r["centroid_row_noaa20_minus_snpp"] for r in z])
            dc = np.array([r["centroid_col_noaa20_minus_snpp"] for r in z])
            dist = np.array([r["centroid_distance_pixels"] for r in z])
            out[f"{size}x{size}_{mode}"] = {
                "n_site_months": len(z),
                "median_row_shift_pixels": float(np.median(dr)),
                "mean_row_shift_pixels": float(np.mean(dr)),
                "median_col_shift_pixels": float(np.median(dc)),
                "mean_col_shift_pixels": float(np.mean(dc)),
                "median_shift_distance_pixels": float(np.median(dist)),
                "p90_shift_distance_pixels": float(np.quantile(dist, 0.9)),
                "positive_col_shift_share": float(np.mean(dc > 0)),
                "positive_row_shift_share": float(np.mean(dr > 0)),
            }
    return out


def main():
    for p in (OUT_JSON, OUT_CSV, OUT_MD):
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
            raise ValueError("NOAA subset SHA/size mismatch " + rec["path"])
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
            for size in (3, 5):
                rad = size // 2
                sl = (slice(rr - rad, rr + rad + 1), slice(cc - rad, cc + rad + 1))
                mask = strict[sl]
                if int(mask.sum()) < 3:
                    continue
                xx = x[sl][mask]
                yy = y[sl][mask]
                gr, gc = np.indices((size, size))
                gr = gr[mask] - rad
                gc = gc[mask] - rad
                for mode in ("raw", "background_subtracted"):
                    ca = centroid(xx, gr, gc, mode)
                    cb = centroid(yy, gr, gc, mode)
                    if ca is None or cb is None:
                        continue
                    dr = ca[0] - cb[0]
                    dc = ca[1] - cb[1]
                    rows.append(
                        {
                            "site_id": site["id"],
                            "tile": site["tile"],
                            "latitude": site["lat"],
                            "longitude": site["lon"],
                            "month": rec["month"],
                            "window_size": size,
                            "weight_mode": mode,
                            "strict_valid_pixels": int(mask.sum()),
                            "centroid_row_noaa20": ca[0],
                            "centroid_col_noaa20": ca[1],
                            "centroid_row_snpp": cb[0],
                            "centroid_col_snpp": cb[1],
                            "centroid_row_noaa20_minus_snpp": dr,
                            "centroid_col_noaa20_minus_snpp": dc,
                            "centroid_distance_pixels": float(np.hypot(dr, dc)),
                        }
                    )
        integrity.append(
            {"month": rec["month"], "tile": rec["tile"], "subset_sha256": rec["sha256"]}
        )
    overall = summarize(rows)
    by_site = {}
    for site in SITES:
        z = [r for r in rows if r["site_id"] == site["id"]]
        by_site[site["id"]] = {
            "latitude": site["lat"],
            "longitude": site["lon"],
            **summarize(z),
        }
    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "audit": "Radiance-weighted centroid displacement at recurring high-outlier hotspot sites",
        "selected_sites": SITES,
        "selection_basis": "Five geographically separated recurrent high-outlier centers from the top-1000 difference/radiance localization audit; not a representative national sample.",
        "method": {
            "windows": "3x3 and 5x5 pixel neighborhoods",
            "population": "QA=0 on both platforms, same valid LWM class per cell, excluding one-pixel neighborhoods around either platform class boundary",
            "centroid_modes": {
                "raw": "weights equal nonnegative radiance",
                "background_subtracted": "weights equal max(radiance - within-window median, 0), to emphasize local excess radiance",
            },
            "shift_sign": "NOAA-20 centroid minus Suomi-NPP centroid; positive column is east/right, positive row is south/down in the geographic tile array.",
            "coordinates": "HDF-EOS geographic tile pixel centers; 15-arc-second cells.",
        },
        "timeseries_rows": len(rows),
        "overall_centroid_shift": overall,
        "by_site": by_site,
        "source_integrity": {
            "verified_tile_month_records": len(integrity),
            "records": integrity,
        },
        "interpretation": {
            "purpose": "Quantify whether recurring high-outlier sites show a consistent subpixel difference in spatial radiance distribution. Centroid displacement is not proof of geolocation error; PSF, angular response, compositing and local radiance evolution can also move a radiance-weighted centroid.",
            "selected_sites_not_representative": True,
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
    lines = [
        "# NOAA-20 / Suomi-NPP hotspot radiance-centroid displacement audit",
        "",
        "Five recurrent high-outlier centers were examined over 29 months using strict QA0/common-LWM/interior pixels in 3x3 and 5x5 windows. The five centers are selected outliers, not a representative Syria sample.",
        "",
        "| Window / weights | Site-months | Median row shift (px) | Median column shift (px) | Median distance (px) | Positive column shift |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for key, v in overall.items():
        lines.append(
            f"| {key} | {v['n_site_months']} | {v['median_row_shift_pixels']:.4f} | {v['median_col_shift_pixels']:.4f} | {v['median_shift_distance_pixels']:.4f} | {v['positive_col_shift_share']:.1%} |"
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "A positive column shift means the NOAA-20 radiance-weighted centroid lies east/right of the Suomi-NPP centroid in the tile array. The centroid differences are subpixel-scale. This is consistent with differences in spatial response, registration, resampling or compositing, but does not prove a geolocation error or identify a cause. The selected sites are intentionally high-outlier locations and cannot support a Syria-wide shift estimate. No correction or production change was made; the platform comparability gate remains open.",
        "",
        "## Reproduction",
        "",
        "- Script: `scripts/audit_noaa20_hotspot_radiance_centroid_shift.py`",
        "- JSON: `noaa20_hotspot_radiance_centroid_shift.json`",
        "- CSV: `noaa20_hotspot_radiance_centroid_shift.csv`",
        "",
    ]
    with OUT_MD.open("x", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print(
        json.dumps(
            {
                "status": "PASS",
                "timeseries_rows": len(rows),
                "overall": overall,
                "by_site": by_site,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
