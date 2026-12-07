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
OUT_JSON = E / "noaa20_hotspot_spatial_cross_correlation.json"
OUT_CSV = E / "noaa20_hotspot_spatial_cross_correlation.csv"
OUT_MD = E / "noaa20_hotspot_spatial_cross_correlation.md"
WINDOWS = {"h21v05": (720, 1919, 1200, 2399), "h22v05": (720, 1919, 0, 719)}
RAD = "AllAngle_Composite_Snow_Free"
QA = "AllAngle_Composite_Snow_Free_Quality"
LWM = "Land_Water_Mask"
PLATFORM = "DNB_Platform"
VALID = (0, 1, 2, 3, 5)
SIZES = (3, 5, 7)
SHIFTS = tuple((dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1))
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


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def boundary(mask):
    valid = np.isin(mask, VALID)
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


def paired_slices(shape, r0, c0, size, dy, dx):
    half = size // 2
    ar0, ac0 = r0 - half, c0 - half
    ar1, ac1 = ar0 + size, ac0 + size
    y0, x0 = max(ar0, 0, -dy), max(ac0, 0, -dx)
    y1, x1 = min(ar1, shape[0], shape[0] - dy), min(ac1, shape[1], shape[1] - dx)
    if y1 <= y0 or x1 <= x0:
        return None
    return (slice(y0, y1), slice(x0, x1)), (
        slice(y0 + dy, y1 + dy),
        slice(x0 + dx, x1 + dx),
    )


def corr_score(x, y, mask, minimum):
    n = int(mask.sum())
    if n < minimum:
        return None, n, "INSUFFICIENT_VALID_PAIRS"
    xv, yv = (
        x[mask].astype(np.float64, copy=False),
        y[mask].astype(np.float64, copy=False),
    )
    if float(np.std(xv)) <= 1e-12 or float(np.std(yv)) <= 1e-12:
        return None, n, "LOW_TEXTURE_OR_CONSTANT"
    score = float(np.corrcoef(xv, yv)[0, 1])
    if not np.isfinite(score):
        return None, n, "NONFINITE_CORRELATION"
    return score, n, "OK"


def main():
    for path in (OUT_JSON, OUT_CSV, OUT_MD):
        if path.exists():
            raise FileExistsError(path)
    records = json.loads(SOURCE.read_text(encoding="utf-8"))["acquisition"]["files"]
    if len(records) != 58:
        raise ValueError(f"Expected 58 source records, got {len(records)}")
    output_rows, integrity = [], []
    for rec in records:
        subset = (ROOT / rec["path"]).resolve()
        if ROOT.resolve() not in subset.parents or not subset.is_file():
            raise FileNotFoundError(subset)
        if subset.stat().st_size != rec["bytes"] or sha256(subset) != rec["sha256"]:
            raise ValueError("Subset SHA/size mismatch: " + rec["path"])
        with np.load(subset, allow_pickle=False) as archive:
            a = {key: archive[key] for key in (RAD, QA, LWM, PLATFORM)}
        r0, r1, c0, c1 = WINDOWS[rec["tile"]]
        snpp_path = ROOT / "data/raw/rasters" / rec["snpp_comparison_granule_id"]
        with h5py.File(snpp_path, "r") as hdf:
            fields = hdf["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            b = {
                key: fields[key][r0 : r1 + 1, c0 : c1 + 1]
                for key in (RAD, QA, LWM, PLATFORM)
            }
        if not np.all(a[PLATFORM] == 1) or not np.all(b[PLATFORM] == 0):
            raise ValueError(
                f"Platform identity mismatch: {rec['month']} {rec['tile']}"
            )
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
            rr, cc = site["row"] - r0, site["col"] - c0
            for size in SIZES:
                minimum = {3: 5, 5: 9, 7: 15}[size]
                scores = []
                for dy, dx in SHIFTS:
                    slices = paired_slices(x.shape, rr, cc, size, dy, dx)
                    if slices is None:
                        continue
                    sa, sb = slices
                    mask = strict[sa] & strict[sb] & (a[LWM][sa] == b[LWM][sb])
                    score, n, state = corr_score(x[sa], y[sb], mask, minimum)
                    scores.append(
                        {"dy": dy, "dx": dx, "score": score, "n": n, "state": state}
                    )
                zero = next((v for v in scores if v["dy"] == 0 and v["dx"] == 0), None)
                usable = [v for v in scores if v["score"] is not None]
                base = {
                    "site_id": site["id"],
                    "tile": site["tile"],
                    "month": rec["month"],
                    "window_size": size,
                }
                if not usable:
                    output_rows.append(
                        {
                            **base,
                            "valid_offsets": 0,
                            "zero_shift_corr": None,
                            "best_shift_dy": None,
                            "best_shift_dx": None,
                            "best_shift_corr": None,
                            "best_minus_zero_corr": None,
                            "best_tie_count": 0,
                            "best_shift_status": "NO_USABLE_CORRELATION",
                            "best_shift_pairs": None,
                            "runner_up_corr": None,
                            "best_minus_runner_up_corr": None,
                            "offset_scores": scores,
                        }
                    )
                    continue
                ranked = sorted(usable, key=lambda value: value["score"], reverse=True)
                best_score = ranked[0]["score"]
                runner_up_score = ranked[1]["score"] if len(ranked) > 1 else None
                best_minus_runner_up = (
                    best_score - runner_up_score
                    if runner_up_score is not None
                    else None
                )
                tied = [v for v in usable if abs(v["score"] - best_score) <= 1e-10]
                best = sorted(
                    tied, key=lambda v: (abs(v["dy"]) + abs(v["dx"]), v["dy"], v["dx"])
                )[0]
                zero_score = zero["score"] if zero else None
                status = "UNIQUE_BEST" if len(tied) == 1 else "TIED_BEST_OFFSETS"
                if zero_score is None:
                    status += "_ZERO_SHIFT_UNAVAILABLE"
                output_rows.append(
                    {
                        **base,
                        "valid_offsets": len(usable),
                        "zero_shift_corr": zero_score,
                        "best_shift_dy": best["dy"],
                        "best_shift_dx": best["dx"],
                        "best_shift_corr": best_score,
                        "best_minus_zero_corr": best_score - zero_score
                        if zero_score is not None
                        else None,
                        "best_tie_count": len(tied),
                        "best_shift_status": status,
                        "best_shift_pairs": best["n"],
                        "runner_up_corr": runner_up_score,
                        "best_minus_runner_up_corr": best_minus_runner_up,
                        "offset_scores": scores,
                    }
                )
        integrity.append(
            {"month": rec["month"], "tile": rec["tile"], "subset_sha256": rec["sha256"]}
        )
    summaries = {}
    for size in SIZES:
        group = [r for r in output_rows if r["window_size"] == size]
        usable = [r for r in group if r["best_shift_corr"] is not None]
        zero = [r for r in usable if r["zero_shift_corr"] is not None]
        moved = [
            r for r in usable if r["best_shift_dy"] != 0 or r["best_shift_dx"] != 0
        ]
        unique = [r for r in usable if r["best_shift_status"] == "UNIQUE_BEST"]
        summaries[f"{size}x{size}"] = {
            "site_month_windows": len(group),
            "usable_windows": len(usable),
            "zero_shift_usable_windows": len(zero),
            "unique_best_windows": len(unique),
            "nonzero_best_offset_windows": len(moved),
            "nonzero_best_offset_share_of_usable": len(moved) / len(usable)
            if usable
            else None,
            "median_best_minus_zero_corr": float(
                np.median([r["best_minus_zero_corr"] for r in zero])
            )
            if zero
            else None,
            "median_best_corr": float(np.median([r["best_shift_corr"] for r in usable]))
            if usable
            else None,
            "median_zero_corr": float(np.median([r["zero_shift_corr"] for r in zero]))
            if zero
            else None,
            "median_best_minus_runner_up_corr": float(
                np.median(
                    [
                        r["best_minus_runner_up_corr"]
                        for r in usable
                        if r["best_minus_runner_up_corr"] is not None
                    ]
                )
            )
            if any(r["best_minus_runner_up_corr"] is not None for r in usable)
            else None,
            "best_offset_counts": {
                f"dy{dy}_dx{dx}": sum(
                    r["best_shift_dy"] == dy and r["best_shift_dx"] == dx
                    for r in usable
                )
                for dy, dx in SHIFTS
            },
        }
    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "audit": "Integer-pixel spatial cross-correlation around selected recurring NOAA-20/Suomi-NPP radiance outlier sites",
        "selected_sites": SITES,
        "window_sizes": list(SIZES),
        "tested_offsets_pixels": [list(v) for v in SHIFTS],
        "method": {
            "pairing": "NOAA-20 pixels at (row,col) compared with Suomi-NPP pixels at (row+dy,col+dx); reported best offset is the Suomi-NPP sampling offset relative to NOAA-20 in array coordinates.",
            "population": "QA=0 on both platforms, strict valid common LWM class, same LWM class for each cross-offset pair, and exclusion of one-pixel neighborhoods around either platform's LWM class boundaries.",
            "score": "Pearson correlation of paired radiances within each local window; each offset uses its actual overlapping pixels and requires at least 5, 9 or 15 pairs for 3x3, 5x5 or 7x7 respectively.",
            "limitations": "Small windows, low texture, changing light sources, PSF, angular response, compositing and resampling can affect scores. A discrete best offset is not a geolocation-error estimate.",
        },
        "timeseries_rows": len(output_rows),
        "summary_by_window": summaries,
        "results": output_rows,
        "source_integrity": {
            "verified_tile_month_records": len(integrity),
            "records": integrity,
        },
        "interpretation": {
            "selected_sites_not_representative": True,
            "no_correction_applied": True,
            "raw_inputs_modified": False,
            "production_outputs_modified": False,
            "platform_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
        },
    }
    with OUT_JSON.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    with OUT_CSV.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output_rows[0]))
        writer.writeheader()
        writer.writerows(output_rows)
    lines = [
        "# NOAA-20 / Suomi-NPP hotspot spatial cross-correlation audit",
        "",
        "Five selected recurring outlier sites were compared over the 29-month overlap. The analysis tests integer offsets from -1 to +1 pixel in each axis, using strict QA0/common-LWM/interior pairs. Selected hotspots are not representative of Syria.",
        "",
        "| Window | Windows | Usable | Nonzero best offset | Median best-minus-zero correlation | Median zero correlation | Median best-minus-runner-up margin |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key, value in summaries.items():
        gain, zero_score, margin = (
            value["median_best_minus_zero_corr"],
            value["median_zero_corr"],
            value["median_best_minus_runner_up_corr"],
        )
        if gain is not None and zero_score is not None and margin is not None:
            lines.append(
                f"| {key} | {value['site_month_windows']} | {value['usable_windows']} | {value['nonzero_best_offset_windows']} | {gain:.5f} | {zero_score:.5f} | {margin:.6f} |"
            )
        else:
            lines.append(
                f"| {key} | {value['site_month_windows']} | {value['usable_windows']} | {value['nonzero_best_offset_windows']} | n/a | n/a | n/a |"
            )
    lines += [
        "",
        "## Interpretation",
        "",
        "The best integer offset is a local correlation diagnostic only. It is not a direct geolocation-error estimate: PSF, angular response, compositing, resampling, low texture and real temporal changes in lights can affect the result. No resampling, correction or production change was made; the platform comparability gate remains open.",
        "",
        "## Reproduction",
        "",
        "- Script: scripts/audit_noaa20_hotspot_spatial_cross_correlation.py",
        "- JSON: noaa20_hotspot_spatial_cross_correlation.json",
        "- CSV: noaa20_hotspot_spatial_cross_correlation.csv",
        "",
    ]
    with OUT_MD.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines))
    print(
        json.dumps(
            {
                "status": "PASS",
                "timeseries_rows": len(output_rows),
                "summary_by_window": summaries,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
