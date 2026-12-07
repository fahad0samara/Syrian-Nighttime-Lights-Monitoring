from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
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
DIFF = E / "noaa20_top_1000_abs_pair_differences.csv"
RADMAX = E / "noaa20_top_1000_pair_radiance_maxima.csv"
OUT_JSON = E / "noaa20_persistent_outlier_site_timeseries.json"
OUT_CSV = E / "noaa20_persistent_outlier_site_timeseries.csv"
WINDOWS = {"h21v05": (720, 1919, 1200, 2399), "h22v05": (720, 1919, 0, 719)}
RAD = "AllAngle_Composite_Snow_Free"
QA = "AllAngle_Composite_Snow_Free_Quality"
LWM = "Land_Water_Mask"
NUM = "AllAngle_Composite_Snow_Free_Num"
PLATFORM = "DNB_Platform"
VALID = (0, 1, 2, 3, 5)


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


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main():
    for p in (OUT_JSON, OUT_CSV):
        if p.exists():
            raise FileExistsError(p)
    diff_rows = read_csv(DIFF)
    rad_rows = read_csv(RADMAX)
    diff_freq = Counter(
        (r["tile"], int(r["row_in_hdf5"]), int(r["col_in_hdf5"])) for r in diff_rows
    )
    rad_freq = Counter(
        (r["tile"], int(r["row_in_hdf5"]), int(r["col_in_hdf5"])) for r in rad_rows
    )
    top_diff = sorted(
        diff_freq,
        key=lambda k: (
            diff_freq[k],
            max(
                float(r["abs_difference"])
                for r in diff_rows
                if (r["tile"], int(r["row_in_hdf5"]), int(r["col_in_hdf5"])) == k
            ),
        ),
        reverse=True,
    )[:10]
    top_rad = sorted(
        rad_freq,
        key=lambda k: (
            rad_freq[k],
            max(
                float(r["max_platform_radiance"])
                for r in rad_rows
                if (r["tile"], int(r["row_in_hdf5"]), int(r["col_in_hdf5"])) == k
            ),
        ),
        reverse=True,
    )[:10]
    sites = sorted(set(top_diff) | set(top_rad))
    labels = {k: [] for k in sites}
    for k in sites:
        if k in top_diff:
            labels[k].append("frequent_top_abs_difference")
        if k in top_rad:
            labels[k].append("frequent_top_radiance_maximum")
    records = json.loads(SOURCE.read_text(encoding="utf-8"))["acquisition"]["files"]
    if len(records) != 58:
        raise ValueError(f"Expected 58 records, got {len(records)}")
    rows = []
    integrity = []
    for rec in records:
        npz = (ROOT / rec["path"]).resolve()
        if ROOT.resolve() not in npz.parents or not npz.is_file():
            raise FileNotFoundError(npz)
        if npz.stat().st_size != rec["bytes"] or sha256(npz) != rec["sha256"]:
            raise ValueError("Subset SHA/size mismatch " + rec["path"])
        with np.load(npz, allow_pickle=False) as z:
            a = {k: z[k] for k in (RAD, QA, LWM, NUM, PLATFORM)}
        r0, r1, c0, c1 = WINDOWS[rec["tile"]]
        sp = ROOT / "data/raw/rasters" / rec["snpp_comparison_granule_id"]
        with h5py.File(sp, "r") as h:
            g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            b = {
                k: g[k][r0 : r1 + 1, c0 : c1 + 1] for k in (RAD, QA, LWM, NUM, PLATFORM)
            }
        if not np.all(a[PLATFORM] == 1) or not np.all(b[PLATFORM] == 0):
            raise ValueError("Platform mismatch " + rec["month"] + " " + rec["tile"])
        edge = binary_dilation(
            boundary(a[LWM]) | boundary(b[LWM]),
            structure=np.ones((3, 3), dtype=bool),
            iterations=1,
        )
        for tile, row, col in sites:
            if tile != rec["tile"]:
                continue
            rr = row - r0
            cc = col - c0
            if not (0 <= rr < a[RAD].shape[0] and 0 <= cc < a[RAD].shape[1]):
                continue
            x = float(a[RAD][rr, cc])
            y = float(b[RAD][rr, cc])
            qa_a = int(a[QA][rr, cc])
            qa_b = int(b[QA][rr, cc])
            la = int(a[LWM][rr, cc])
            lb = int(b[LWM][rr, cc])
            na = int(a[NUM][rr, cc])
            nb = int(b[NUM][rr, cc])
            radvalid = (
                np.isfinite(x)
                and np.isfinite(y)
                and x >= 0
                and y >= 0
                and x != -999.9
                and y != -999.9
            )
            pair = bool(
                radvalid
                and qa_a == 0
                and qa_b == 0
                and la in VALID
                and lb in VALID
                and la == lb
            )
            strict = bool(pair and not edge[rr, cc])
            ul_lon = 30.0 if tile == "h21v05" else 40.0
            lon = ul_lon + (col + 0.5) * 10 / 2400
            lat = 40.0 - (row + 0.5) * 10 / 2400
            rows.append(
                {
                    "site_id": f"{tile}_{row}_{col}",
                    "tile": tile,
                    "row_hdf5": row,
                    "col_hdf5": col,
                    "latitude": lat,
                    "longitude": lon,
                    "month": rec["month"],
                    "noaa20_radiance": x,
                    "snpp_radiance": y,
                    "bias_noaa20_minus_snpp": x - y if radvalid else None,
                    "abs_difference": abs(x - y) if radvalid else None,
                    "noaa20_qa": qa_a,
                    "snpp_qa": qa_b,
                    "noaa20_lwm": la,
                    "snpp_lwm": lb,
                    "noaa20_num": na,
                    "snpp_num": nb,
                    "qa0_same_lwm_pair": pair,
                    "strict_interior_pair": strict,
                    "selection_reason": ";".join(labels[(tile, row, col)]),
                    "top1000_abs_diff_frequency": diff_freq[(tile, row, col)],
                    "top1000_radiance_frequency": rad_freq[(tile, row, col)],
                }
            )
        integrity.append(
            {"month": rec["month"], "tile": rec["tile"], "subset_sha256": rec["sha256"]}
        )
    summaries = []
    for site in sites:
        rr = [
            x
            for x in rows
            if x["site_id"] == f"{site[0]}_{site[1]}_{site[2]}"
            and x["strict_interior_pair"]
        ]
        if not rr:
            continue
        dif = np.array([x["bias_noaa20_minus_snpp"] for x in rr])
        ax = np.array([x["noaa20_radiance"] for x in rr])
        ay = np.array([x["snpp_radiance"] for x in rr])
        summaries.append(
            {
                "site_id": f"{site[0]}_{site[1]}_{site[2]}",
                "tile": site[0],
                "row_hdf5": site[1],
                "col_hdf5": site[2],
                "latitude": rr[0]["latitude"],
                "longitude": rr[0]["longitude"],
                "strict_months": len(rr),
                "top1000_abs_diff_frequency": diff_freq[site],
                "top1000_radiance_frequency": rad_freq[site],
                "mean_bias": float(dif.mean()),
                "median_bias": float(np.median(dif)),
                "max_abs_difference": float(np.max(np.abs(dif))),
                "noaa20_radiance_median": float(np.median(ax)),
                "snpp_radiance_median": float(np.median(ay)),
                "months_negative_bias": int((dif < 0).sum()),
                "months_positive_bias": int((dif > 0).sum()),
            }
        )
    summaries.sort(
        key=lambda x: (
            x["top1000_abs_diff_frequency"] + x["top1000_radiance_frequency"]
        ),
        reverse=True,
    )
    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "selection": "Top 10 spatial pixels by recurrence in top-1000 absolute pair differences union top 10 by recurrence in top-1000 maximum radiance; full monthly series extracted for all 29 months where pair data exist.",
        "selected_sites": len(sites),
        "month_tile_records_verified": len(integrity),
        "timeseries_rows": len(rows),
        "site_summaries": summaries,
        "source_integrity": integrity,
        "interpretation": {
            "tile_georeferencing": "HDF-EOS geographic grid metadata: h21v05 upper-left (30E,40N), h22v05 upper-left (40E,40N), 10-degree tile width/height, 2400 pixels per side. Coordinates are pixel centers.",
            "paired_status": "QA0 both platforms and identical valid LWM class; strict additionally excludes one-pixel class-boundary neighborhood.",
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
            {
                "status": "PASS",
                "selected_sites": len(sites),
                "timeseries_rows": len(rows),
                "summaries": summaries[:15],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
