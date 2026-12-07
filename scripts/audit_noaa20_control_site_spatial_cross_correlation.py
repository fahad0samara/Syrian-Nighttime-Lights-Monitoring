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
HOTSPOT_JSON = E / "noaa20_hotspot_spatial_cross_correlation.json"
OUT_JSON = E / "noaa20_control_site_spatial_cross_correlation.json"
OUT_CSV = E / "noaa20_control_site_spatial_cross_correlation.csv"
OUT_MD = E / "noaa20_control_site_spatial_cross_correlation.md"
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
        "id": "h21v05_control_01",
        "tile": "h21v05",
        "row": 770,
        "col": 1218,
        "lat": 36.78958333333333,
        "lon": 35.077083333333334,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 0.7383115924134547,
        "baseline_local_std_7x7": 0.7266972892552082,
        "lwm_class": 1,
    },
    {
        "id": "h21v05_control_02",
        "tile": "h21v05",
        "row": 914,
        "col": 1690,
        "lat": 36.18958333333333,
        "lon": 37.04375,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 0.48638019209005395,
        "baseline_local_std_7x7": 0.6180120090620527,
        "lwm_class": 1,
    },
    {
        "id": "h21v05_control_03",
        "tile": "h21v05",
        "row": 738,
        "col": 1698,
        "lat": 36.922916666666666,
        "lon": 37.077083333333334,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 1.2939133151453368,
        "baseline_local_std_7x7": 1.5507043539828749,
        "lwm_class": 1,
    },
    {
        "id": "h21v05_control_04",
        "tile": "h21v05",
        "row": 1586,
        "col": 1330,
        "lat": 33.389583333333334,
        "lon": 35.54375,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 0.9645028752940041,
        "baseline_local_std_7x7": 0.6884832395470112,
        "lwm_class": 1,
    },
    {
        "id": "h21v05_control_05",
        "tile": "h21v05",
        "row": 938,
        "col": 1482,
        "lat": 36.08958333333333,
        "lon": 36.177083333333336,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 2.188988920985436,
        "baseline_local_std_7x7": 2.045230032634249,
        "lwm_class": 1,
    },
    {
        "id": "h21v05_control_06",
        "tile": "h21v05",
        "row": 1690,
        "col": 1298,
        "lat": 32.95625,
        "lon": 35.41041666666666,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 2.5380566497238313,
        "baseline_local_std_7x7": 1.851799127403486,
        "lwm_class": 1,
    },
    {
        "id": "h21v05_control_07",
        "tile": "h21v05",
        "row": 1810,
        "col": 1250,
        "lat": 32.45625,
        "lon": 35.21041666666667,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 6.320622974512529,
        "baseline_local_std_7x7": 3.0876277246247645,
        "lwm_class": 1,
    },
    {
        "id": "h21v05_control_08",
        "tile": "h21v05",
        "row": 1786,
        "col": 1210,
        "lat": 32.55625,
        "lon": 35.04375,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 4.101061536341297,
        "baseline_local_std_7x7": 2.7551661498692646,
        "lwm_class": 1,
    },
    {
        "id": "h21v05_control_09",
        "tile": "h21v05",
        "row": 1874,
        "col": 1466,
        "lat": 32.18958333333333,
        "lon": 36.110416666666666,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 14.069131016731262,
        "baseline_local_std_7x7": 7.51333994380572,
        "lwm_class": 1,
    },
    {
        "id": "h21v05_control_10",
        "tile": "h21v05",
        "row": 898,
        "col": 1474,
        "lat": 36.25625,
        "lon": 36.14375,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 12.821072357041496,
        "baseline_local_std_7x7": 8.387090193430094,
        "lwm_class": 1,
    },
    {
        "id": "h22v05_control_01",
        "tile": "h22v05",
        "row": 746,
        "col": 178,
        "lat": 36.889583333333334,
        "lon": 40.74375,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 0.24059837752459,
        "baseline_local_std_7x7": 0.6350364559801205,
        "lwm_class": 1,
    },
    {
        "id": "h22v05_control_02",
        "tile": "h22v05",
        "row": 738,
        "col": 58,
        "lat": 36.922916666666666,
        "lon": 40.24375,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 0.4227208750588553,
        "baseline_local_std_7x7": 0.22489710587375364,
        "lwm_class": 1,
    },
    {
        "id": "h22v05_control_03",
        "tile": "h22v05",
        "row": 786,
        "col": 538,
        "lat": 36.72291666666667,
        "lon": 42.24375,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 0.6849175028654994,
        "baseline_local_std_7x7": 1.1144385804943278,
        "lwm_class": 1,
    },
    {
        "id": "h22v05_control_04",
        "tile": "h22v05",
        "row": 802,
        "col": 490,
        "lat": 36.65625,
        "lon": 42.04375,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 0.5708592540147354,
        "baseline_local_std_7x7": 0.8147080479772951,
        "lwm_class": 1,
    },
    {
        "id": "h22v05_control_05",
        "tile": "h22v05",
        "row": 746,
        "col": 618,
        "lat": 36.889583333333334,
        "lon": 42.577083333333334,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 0.7081038708589515,
        "baseline_local_std_7x7": 0.8737495680778055,
        "lwm_class": 1,
    },
    {
        "id": "h22v05_control_06",
        "tile": "h22v05",
        "row": 826,
        "col": 690,
        "lat": 36.55625,
        "lon": 42.87708333333333,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 0.8016704722326629,
        "baseline_local_std_7x7": 0.327905487250854,
        "lwm_class": 1,
    },
    {
        "id": "h22v05_control_07",
        "tile": "h22v05",
        "row": 738,
        "col": 674,
        "lat": 36.922916666666666,
        "lon": 42.81041666666667,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 1.458735271984217,
        "baseline_local_std_7x7": 1.1033679305937407,
        "lwm_class": 1,
    },
    {
        "id": "h22v05_control_08",
        "tile": "h22v05",
        "row": 730,
        "col": 538,
        "lat": 36.95625,
        "lon": 42.24375,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 1.3190903104081446,
        "baseline_local_std_7x7": 0.6719339909465485,
        "lwm_class": 1,
    },
    {
        "id": "h22v05_control_09",
        "tile": "h22v05",
        "row": 730,
        "col": 402,
        "lat": 36.95625,
        "lon": 41.677083333333336,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 8.171605739666491,
        "baseline_local_std_7x7": 14.467807847316262,
        "lwm_class": 1,
    },
    {
        "id": "h22v05_control_10",
        "tile": "h22v05",
        "row": 762,
        "col": 498,
        "lat": 36.822916666666664,
        "lon": 42.077083333333334,
        "baseline_month": "2023-01",
        "baseline_mean_radiance": 2.4459826198159433,
        "baseline_local_std_7x7": 2.7473586216382175,
        "lwm_class": 1,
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
    hotspot_data = json.loads(HOTSPOT_JSON.read_text(encoding="utf-8"))

    def comparison_summary(rows):
        usable_rows = [r for r in rows if r["best_shift_corr"] is not None]
        moved_rows = [
            r for r in usable_rows if r["best_shift_dy"] != 0 or r["best_shift_dx"] != 0
        ]
        west_rows = [r for r in moved_rows if r["best_shift_dx"] == -1]
        gains = [
            r["best_minus_zero_corr"]
            for r in moved_rows
            if r["best_minus_zero_corr"] is not None
        ]
        zero_rows = [r for r in usable_rows if r["zero_shift_corr"] is not None]
        return {
            "windows": len(rows),
            "usable_windows": len(usable_rows),
            "zero_shift_best_windows": sum(
                r["best_shift_dy"] == 0 and r["best_shift_dx"] == 0 for r in usable_rows
            ),
            "nonzero_best_offset_windows": len(moved_rows),
            "nonzero_best_offset_share": len(moved_rows) / len(usable_rows)
            if usable_rows
            else None,
            "dx_minus_one_among_nonzero": len(west_rows),
            "dx_minus_one_share_among_nonzero": len(west_rows) / len(moved_rows)
            if moved_rows
            else None,
            "median_gain_among_nonzero": float(np.median(gains)) if gains else None,
            "mean_gain_among_nonzero": float(np.mean(gains)) if gains else None,
            "median_zero_shift_correlation": float(
                np.median([r["zero_shift_corr"] for r in zero_rows])
            )
            if zero_rows
            else None,
        }

    hotspot_comparison = {}
    for size in SIZES:
        key = f"{size}x{size}"
        hotspot_rows = [r for r in hotspot_data["results"] if r["window_size"] == size]
        control_rows = [r for r in output_rows if r["window_size"] == size]
        hotspot_comparison[key] = {
            "hotspots": comparison_summary(hotspot_rows),
            "controls": comparison_summary(control_rows),
        }

    summary_by_tile = {}
    for size in SIZES:
        for tile in ("h21v05", "h22v05"):
            tile_rows = [
                r for r in output_rows if r["window_size"] == size and r["tile"] == tile
            ]
            tile_usable = [r for r in tile_rows if r["best_shift_corr"] is not None]
            tile_moved = [
                r
                for r in tile_usable
                if r["best_shift_dy"] != 0 or r["best_shift_dx"] != 0
            ]
            tile_west = [r for r in tile_moved if r["best_shift_dx"] == -1]
            summary_by_tile[f"{size}x{size}_{tile}"] = {
                "windows": len(tile_rows),
                "usable_windows": len(tile_usable),
                "nonzero_best_offset_windows": len(tile_moved),
                "nonzero_best_offset_share": len(tile_moved) / len(tile_usable)
                if tile_usable
                else None,
                "dx_minus_one_among_nonzero": len(tile_west),
                "dx_minus_one_share_among_nonzero": len(tile_west) / len(tile_moved)
                if tile_moved
                else None,
            }

    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "audit": "Integer-pixel spatial cross-correlation at deterministic non-hotspot control sites",
        "selected_sites": SITES,
        "selection_basis": "Twenty controls selected once from January 2023 strict QA0/common-LWM/interior pixels on class-1 land. Each 7x7 neighborhood was fully strict-valid; tile-specific mean radiance and 7x7 texture were at or above their candidate medians. Sites within 12 pixels of any hotspot center or either top-1000 outlier list were excluded. Two sites were sampled from each of five baseline mean-radiance quantile bins with at least 40-pixel separation; fixed seed 20261205. Controls are not a probability sample and are not matched to hotspot intensity.",
        "hotspot_comparison": hotspot_comparison,
        "summary_by_tile": summary_by_tile,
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
        "# NOAA-20 / Suomi-NPP non-hotspot control-site spatial cross-correlation audit",
        "",
        "Twenty deterministic non-hotspot control sites were compared over the 29-month overlap. The analysis tests integer offsets from -1 to +1 pixel in each axis, using strict QA0/common-LWM/interior pairs. Controls are selected textured known-land locations, not a probability sample or an independent geolocation reference.",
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
        "## Hotspot comparison",
        "",
        "| Window | Group | Usable | Nonzero best | Nonzero share | dx=-1 among nonzero | Median gain when nonzero |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for key, groups in hotspot_comparison.items():
        for group_name in ("hotspots", "controls"):
            value = groups[group_name]
            lines.append(
                f"| {key} | {group_name} | {value['usable_windows']} | {value['nonzero_best_offset_windows']} | {value['nonzero_best_offset_share']:.1%} | {value['dx_minus_one_share_among_nonzero']:.1%} | {value['median_gain_among_nonzero']:.4f} |"
            )
    lines += [
        "",
        "## Control-site tile breakdown",
        "",
        "| Window | Tile | Usable | Nonzero best | Nonzero share | dx=-1 among nonzero |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for key, value in summary_by_tile.items():
        lines.append(
            f"| {key.split('_')[0]} | {key.split('_')[1]} | {value['usable_windows']} | {value['nonzero_best_offset_windows']} | {value['nonzero_best_offset_share']:.1%} | {value['dx_minus_one_share_among_nonzero']:.1%} |"
            if value["dx_minus_one_share_among_nonzero"] is not None
            else f"| {key.split('_')[0]} | {key.split('_')[1]} | {value['usable_windows']} | {value['nonzero_best_offset_windows']} | n/a | n/a |"
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "The control sites provide a comparison for the selected hotspot results, but are not an independent geolocation reference. The best integer offset is a local correlation diagnostic only. It is not a direct geolocation-error estimate: PSF, angular response, compositing, resampling, low texture and real temporal changes in lights can affect the result. No resampling, correction or production change was made; the platform comparability gate remains open.",
        "",
        "## Reproduction",
        "",
        "- Script: scripts/audit_noaa20_control_site_spatial_cross_correlation.py",
        "- JSON: noaa20_control_site_spatial_cross_correlation.json",
        "- CSV: noaa20_control_site_spatial_cross_correlation.csv",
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
