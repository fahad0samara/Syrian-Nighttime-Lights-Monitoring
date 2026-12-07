"""
quality_assessment_2023.py

Phase 3: VNP46A3 Data Quality Assessment (Read-Only) for 2023
Processes all 24 HDF5 granules for tiles h21v05 and h22v05.
Uses chunked/windowed reading (400 rows per chunk) to maintain minimal memory footprint.
Generates comprehensive layer statistics, categorical distributions, and monthly comparison tables.
"""

import os
import sys
import glob
import json
import logging
from datetime import datetime, timezone

import h5py
import numpy as np
import pandas as pd

# Directory setup
RASTERS_DIR = os.path.join("data", "raw", "rasters")
OUTPUT_DIR = os.path.join("data", "quality_assessment", "2023")

LOG_PATH = os.path.join(OUTPUT_DIR, "errors_and_warnings.log")
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)

CHUNK_ROWS = 400
TOTAL_ROWS = 2400
TOTAL_COLS = 2400
TOTAL_CELLS = TOTAL_ROWS * TOTAL_COLS

RAD_HIST_BINS = [0.0, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 500.0, np.inf]
RAD_HIST_LABELS = [
    "[0.0, 0.5)",
    "[0.5, 1.0)",
    "[1.0, 2.0)",
    "[2.0, 5.0)",
    "[5.0, 10.0)",
    "[10.0, 20.0)",
    "[20.0, 50.0)",
    "[50.0, 100.0)",
    "[100.0, 500.0)",
    ">= 500.0",
]

NUM_HIST_BINS = [1, 6, 11, 16, 21, 26, 32, np.inf]
NUM_HIST_LABELS = ["1-5", "6-10", "11-15", "16-20", "21-25", "26-31", ">= 32"]

QUALITY_LABELS = {
    0: "Good Quality",
    1: "Poor Quality",
    2: "Gap Filled",
    255: "Fill Value",
}

LWM_LABELS = {
    0: "Land & Desert",
    1: "Land no Desert",
    2: "Inland Water",
    3: "Sea Water",
    5: "Coastal",
    255: "Fill Value",
}


def parse_filename(fname):
    # VNP46A3.A<YYYY><DOY>.<tile>...
    parts = fname.split(".")
    year = int(parts[1][1:5])
    doy = int(parts[1][5:8])
    dt = (
        datetime(year, 1, 1)
        + np.timedelta64(doy - 1, "D").astype("timedelta64[s]").item()
    )
    month = dt.strftime("%Y-%m")
    tile = parts[2]
    return month, tile


def process_granule(fpath):
    fname = os.path.basename(fpath)
    month, tile = parse_filename(fname)
    logging.info(f"Processing Granule: {fname} (Month: {month}, Tile: {tile})")

    granule_layer_stats = []
    categorical_rows = []

    with h5py.File(fpath, "r") as h5f:
        df_group = h5f["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]

        # ---------------------------------------------------------
        # 1. Radiance Layers: Snow_Free & Snow_Covered
        # ---------------------------------------------------------
        for rad_sds in [
            "AllAngle_Composite_Snow_Free",
            "AllAngle_Composite_Snow_Covered",
        ]:
            if rad_sds not in df_group:
                logging.warning(f"{fname}: Missing SDS {rad_sds}")
                continue

            dset = df_group[rad_sds]
            nan_count = 0
            pos_inf_count = 0
            neg_inf_count = 0
            fill_count = 0
            other_neg_count = 0
            zero_count = 0
            strictly_pos_count = 0

            # Streaming accumulators for valid cells
            valid_values_list = []
            hist_counts = np.zeros(len(RAD_HIST_LABELS), dtype=np.int64)

            for r_start in range(0, TOTAL_ROWS, CHUNK_ROWS):
                r_end = min(r_start + CHUNK_ROWS, TOTAL_ROWS)
                chunk = dset[r_start:r_end, :]

                # Check NaNs and Infs
                nans = np.isnan(chunk)
                nan_count += int(nans.sum())

                pos_infs = np.isposinf(chunk)
                pos_inf_count += int(pos_infs.sum())

                neg_infs = np.isneginf(chunk)
                neg_inf_count += int(neg_infs.sum())

                # Official Fill is -999.9
                fills = np.isclose(chunk, -999.9, atol=1e-3)
                fill_count += int(fills.sum())

                # Other negatives
                other_negs = (chunk < 0) & (~fills) & (~neg_infs)
                other_neg_count += int(other_negs.sum())
                if other_negs.any():
                    logging.warning(
                        f"{fname} {rad_sds}: Found {other_negs.sum()} unexpected negative values (min: {chunk[other_negs].min()})"
                    )

                # Valid non-fill finite cells
                valid_mask = (
                    (~nans) & (~pos_infs) & (~neg_infs) & (~fills) & (~other_negs)
                )
                valid_chunk = chunk[valid_mask]

                if len(valid_chunk) > 0:
                    zero_count += int((valid_chunk == 0.0).sum())
                    strictly_pos_count += int((valid_chunk > 0.0).sum())
                    valid_values_list.append(valid_chunk)

                    # Update histogram
                    h_chunk, _ = np.histogram(valid_chunk, bins=RAD_HIST_BINS)
                    hist_counts += h_chunk

            valid_count = zero_count + strictly_pos_count
            inf_count = pos_inf_count + neg_inf_count

            # Statistical summaries
            if len(valid_values_list) > 0:
                all_valid = np.concatenate(valid_values_list)
                val_min = float(all_valid.min())
                val_max = float(all_valid.max())
                val_mean = float(all_valid.mean())
                val_std = float(all_valid.std())
                val_median = float(np.median(all_valid))
                p1 = float(np.percentile(all_valid, 1))
                p5 = float(np.percentile(all_valid, 5))
                p25 = float(np.percentile(all_valid, 25))
                p75 = float(np.percentile(all_valid, 75))
                p95 = float(np.percentile(all_valid, 95))
                p99 = float(np.percentile(all_valid, 99))
                del all_valid
            else:
                val_min = val_max = val_mean = val_std = val_median = np.nan
                p1 = p5 = p25 = p75 = p95 = p99 = np.nan
            del valid_values_list

            granule_layer_stats.append(
                {
                    "granule_name": fname,
                    "month": month,
                    "tile": tile,
                    "layer_name": rad_sds,
                    "total_cells": TOTAL_CELLS,
                    "valid_cells": valid_count,
                    "valid_pct": round(valid_count / TOTAL_CELLS * 100, 4),
                    "fill_cells": fill_count,
                    "fill_pct": round(fill_count / TOTAL_CELLS * 100, 4),
                    "nan_cells": nan_count,
                    "nan_pct": round(nan_count / TOTAL_CELLS * 100, 4),
                    "inf_cells": inf_count,
                    "inf_pct": round(inf_count / TOTAL_CELLS * 100, 4),
                    "other_neg_cells": other_neg_count,
                    "other_neg_pct": round(other_neg_count / TOTAL_CELLS * 100, 4),
                    "zero_cells": zero_count,
                    "zero_pct": round(zero_count / TOTAL_CELLS * 100, 4),
                    "strictly_pos_cells": strictly_pos_count,
                    "strictly_pos_pct": round(
                        strictly_pos_count / TOTAL_CELLS * 100, 4
                    ),
                    "min": round(val_min, 4) if not np.isnan(val_min) else None,
                    "max": round(val_max, 4) if not np.isnan(val_max) else None,
                    "mean": round(val_mean, 4) if not np.isnan(val_mean) else None,
                    "std": round(val_std, 4) if not np.isnan(val_std) else None,
                    "median": round(val_median, 4)
                    if not np.isnan(val_median)
                    else None,
                    "p1": round(p1, 4) if not np.isnan(p1) else None,
                    "p5": round(p5, 4) if not np.isnan(p5) else None,
                    "p25": round(p25, 4) if not np.isnan(p25) else None,
                    "p75": round(p75, 4) if not np.isnan(p75) else None,
                    "p95": round(p95, 4) if not np.isnan(p95) else None,
                    "p99": round(p99, 4) if not np.isnan(p99) else None,
                }
            )

            # Record Radiance Histogram into categorical_rows
            for label, count in zip(RAD_HIST_LABELS, hist_counts):
                categorical_rows.append(
                    {
                        "granule_name": fname,
                        "month": month,
                        "tile": tile,
                        "layer_name": rad_sds + "_Binned_Radiance",
                        "category_code": label,
                        "category_label": f"Radiance {label}",
                        "count": int(count),
                        "percentage": round(int(count) / TOTAL_CELLS * 100, 4),
                    }
                )

        # ---------------------------------------------------------
        # 2. Quality Layers: Snow_Free_Quality & Snow_Covered_Quality
        # ---------------------------------------------------------
        for q_sds in [
            "AllAngle_Composite_Snow_Free_Quality",
            "AllAngle_Composite_Snow_Covered_Quality",
        ]:
            if q_sds not in df_group:
                logging.warning(f"{fname}: Missing SDS {q_sds}")
                continue

            dset = df_group[q_sds]
            q_counts = {}

            for r_start in range(0, TOTAL_ROWS, CHUNK_ROWS):
                r_end = min(r_start + CHUNK_ROWS, TOTAL_ROWS)
                chunk = dset[r_start:r_end, :]
                vals, counts = np.unique(chunk, return_counts=True)
                for v, c in zip(vals, counts):
                    v = int(v)
                    q_counts[v] = q_counts.get(v, 0) + int(c)

            # Record in categorical
            for code in sorted(q_counts.keys()):
                cnt = q_counts[code]
                lbl = QUALITY_LABELS.get(code, f"Unrecognized Code {code}")
                if code not in QUALITY_LABELS:
                    logging.warning(
                        f"{fname} {q_sds}: Unrecognized Quality code {code} count={cnt}"
                    )
                categorical_rows.append(
                    {
                        "granule_name": fname,
                        "month": month,
                        "tile": tile,
                        "layer_name": q_sds,
                        "category_code": code,
                        "category_label": lbl,
                        "count": cnt,
                        "percentage": round(cnt / TOTAL_CELLS * 100, 4),
                    }
                )

            # Also add to granule_layer_stats
            fill_q = q_counts.get(255, 0)
            valid_q = TOTAL_CELLS - fill_q
            granule_layer_stats.append(
                {
                    "granule_name": fname,
                    "month": month,
                    "tile": tile,
                    "layer_name": q_sds,
                    "total_cells": TOTAL_CELLS,
                    "valid_cells": valid_q,
                    "valid_pct": round(valid_q / TOTAL_CELLS * 100, 4),
                    "fill_cells": fill_q,
                    "fill_pct": round(fill_q / TOTAL_CELLS * 100, 4),
                    "nan_cells": 0,
                    "nan_pct": 0.0,
                    "inf_cells": 0,
                    "inf_pct": 0.0,
                    "other_neg_cells": 0,
                    "other_neg_pct": 0.0,
                    "zero_cells": q_counts.get(0, 0),
                    "zero_pct": round(q_counts.get(0, 0) / TOTAL_CELLS * 100, 4),
                    "strictly_pos_cells": valid_q - q_counts.get(0, 0),
                    "strictly_pos_pct": round(
                        (valid_q - q_counts.get(0, 0)) / TOTAL_CELLS * 100, 4
                    ),
                    "min": min(q_counts.keys()) if q_counts else None,
                    "max": max(q_counts.keys()) if q_counts else None,
                    "mean": None,
                    "std": None,
                    "median": None,
                    "p1": None,
                    "p5": None,
                    "p25": None,
                    "p75": None,
                    "p95": None,
                    "p99": None,
                }
            )

        # ---------------------------------------------------------
        # 3. Num Layers: Snow_Free_Num & Snow_Covered_Num
        # ---------------------------------------------------------
        for num_sds in [
            "AllAngle_Composite_Snow_Free_Num",
            "AllAngle_Composite_Snow_Covered_Num",
        ]:
            if num_sds not in df_group:
                logging.warning(f"{fname}: Missing SDS {num_sds}")
                continue

            dset = df_group[num_sds]
            num_fill_count = 0
            num_zero_count = 0
            valid_pos_counts = []
            num_hist_counts = np.zeros(len(NUM_HIST_LABELS), dtype=np.int64)

            for r_start in range(0, TOTAL_ROWS, CHUNK_ROWS):
                r_end = min(r_start + CHUNK_ROWS, TOTAL_ROWS)
                chunk = dset[r_start:r_end, :]

                fills = chunk == 65535
                num_fill_count += int(fills.sum())

                zeros = chunk == 0
                num_zero_count += int(zeros.sum())

                pos_mask = (~fills) & (~zeros)
                pos_chunk = chunk[pos_mask]
                if len(pos_chunk) > 0:
                    valid_pos_counts.append(pos_chunk)
                    h_c, _ = np.histogram(pos_chunk, bins=NUM_HIST_BINS)
                    num_hist_counts += h_c

            pos_total = sum(len(p) for p in valid_pos_counts)
            valid_total = num_zero_count + pos_total

            if pos_total > 0:
                all_pos = np.concatenate(valid_pos_counts)
                pos_min = int(all_pos.min())
                pos_max = int(all_pos.max())
                pos_mean = float(all_pos.mean())
                pos_std = float(all_pos.std())
                pos_median = float(np.median(all_pos))
                p25 = float(np.percentile(all_pos, 25))
                p75 = float(np.percentile(all_pos, 75))
                del all_pos
            else:
                pos_min = pos_max = 0
                pos_mean = pos_std = pos_median = p25 = p75 = 0.0
            del valid_pos_counts

            granule_layer_stats.append(
                {
                    "granule_name": fname,
                    "month": month,
                    "tile": tile,
                    "layer_name": num_sds,
                    "total_cells": TOTAL_CELLS,
                    "valid_cells": valid_total,
                    "valid_pct": round(valid_total / TOTAL_CELLS * 100, 4),
                    "fill_cells": num_fill_count,
                    "fill_pct": round(num_fill_count / TOTAL_CELLS * 100, 4),
                    "nan_cells": 0,
                    "nan_pct": 0.0,
                    "inf_cells": 0,
                    "inf_pct": 0.0,
                    "other_neg_cells": 0,
                    "other_neg_pct": 0.0,
                    "zero_cells": num_zero_count,
                    "zero_pct": round(num_zero_count / TOTAL_CELLS * 100, 4),
                    "strictly_pos_cells": pos_total,
                    "strictly_pos_pct": round(pos_total / TOTAL_CELLS * 100, 4),
                    "min": pos_min,
                    "max": pos_max,
                    "mean": round(pos_mean, 2),
                    "std": round(pos_std, 2),
                    "median": round(pos_median, 2),
                    "p1": None,
                    "p5": None,
                    "p25": round(p25, 2),
                    "p75": round(p75, 2),
                    "p95": None,
                    "p99": None,
                }
            )

            # Record categories for Num: Fill, 0, and bins
            categorical_rows.append(
                {
                    "granule_name": fname,
                    "month": month,
                    "tile": tile,
                    "layer_name": num_sds,
                    "category_code": 65535,
                    "category_label": "Fill Value (65535)",
                    "count": num_fill_count,
                    "percentage": round(num_fill_count / TOTAL_CELLS * 100, 4),
                }
            )
            categorical_rows.append(
                {
                    "granule_name": fname,
                    "month": month,
                    "tile": tile,
                    "layer_name": num_sds,
                    "category_code": 0,
                    "category_label": "0 Observations",
                    "count": num_zero_count,
                    "percentage": round(num_zero_count / TOTAL_CELLS * 100, 4),
                }
            )
            for label, count in zip(NUM_HIST_LABELS, num_hist_counts):
                categorical_rows.append(
                    {
                        "granule_name": fname,
                        "month": month,
                        "tile": tile,
                        "layer_name": num_sds,
                        "category_code": label,
                        "category_label": f"Observations {label}",
                        "count": int(count),
                        "percentage": round(int(count) / TOTAL_CELLS * 100, 4),
                    }
                )

        # ---------------------------------------------------------
        # 4. Surface Mask: Land_Water_Mask
        # ---------------------------------------------------------
        if "Land_Water_Mask" in df_group:
            dset = df_group["Land_Water_Mask"]
            lwm_counts = {}

            for r_start in range(0, TOTAL_ROWS, CHUNK_ROWS):
                r_end = min(r_start + CHUNK_ROWS, TOTAL_ROWS)
                chunk = dset[r_start:r_end, :]
                vals, counts = np.unique(chunk, return_counts=True)
                for v, c in zip(vals, counts):
                    v = int(v)
                    lwm_counts[v] = lwm_counts.get(v, 0) + int(c)

            for code in sorted(lwm_counts.keys()):
                cnt = lwm_counts[code]
                lbl = LWM_LABELS.get(code, f"Unrecognized Class {code}")
                if code not in LWM_LABELS:
                    logging.warning(
                        f"{fname} Land_Water_Mask: Unrecognized class {code} count={cnt}"
                    )
                categorical_rows.append(
                    {
                        "granule_name": fname,
                        "month": month,
                        "tile": tile,
                        "layer_name": "Land_Water_Mask",
                        "category_code": code,
                        "category_label": lbl,
                        "count": cnt,
                        "percentage": round(cnt / TOTAL_CELLS * 100, 4),
                    }
                )

            fill_lwm = lwm_counts.get(255, 0)
            valid_lwm = TOTAL_CELLS - fill_lwm
            granule_layer_stats.append(
                {
                    "granule_name": fname,
                    "month": month,
                    "tile": tile,
                    "layer_name": "Land_Water_Mask",
                    "total_cells": TOTAL_CELLS,
                    "valid_cells": valid_lwm,
                    "valid_pct": round(valid_lwm / TOTAL_CELLS * 100, 4),
                    "fill_cells": fill_lwm,
                    "fill_pct": round(fill_lwm / TOTAL_CELLS * 100, 4),
                    "nan_cells": 0,
                    "nan_pct": 0.0,
                    "inf_cells": 0,
                    "inf_pct": 0.0,
                    "other_neg_cells": 0,
                    "other_neg_pct": 0.0,
                    "zero_cells": lwm_counts.get(0, 0),
                    "zero_pct": round(lwm_counts.get(0, 0) / TOTAL_CELLS * 100, 4),
                    "strictly_pos_cells": valid_lwm - lwm_counts.get(0, 0),
                    "strictly_pos_pct": round(
                        (valid_lwm - lwm_counts.get(0, 0)) / TOTAL_CELLS * 100, 4
                    ),
                    "min": min(lwm_counts.keys()) if lwm_counts else None,
                    "max": max(lwm_counts.keys()) if lwm_counts else None,
                    "mean": None,
                    "std": None,
                    "median": None,
                    "p1": None,
                    "p5": None,
                    "p25": None,
                    "p75": None,
                    "p95": None,
                    "p99": None,
                }
            )

    return granule_layer_stats, categorical_rows


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=False)
    logging.basicConfig(
        filename=LOG_PATH,
        filemode="w",
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    logging.getLogger().addHandler(console_handler)

    h5_files = sorted(glob.glob(os.path.join(RASTERS_DIR, "*.h5")))
    logging.info(
        f"Starting Phase 3 Quality Assessment on {len(h5_files)} HDF5 granules..."
    )
    assert len(h5_files) == 24, f"Expected 24 files, found {len(h5_files)}"

    all_layer_stats = []
    all_categorical_rows = []

    for idx, fpath in enumerate(h5_files, 1):
        logging.info(f"[{idx:02d}/24] Processing {os.path.basename(fpath)}...")
        l_stats, c_rows = process_granule(fpath)
        all_layer_stats.extend(l_stats)
        all_categorical_rows.extend(c_rows)

    df_layer_stats = pd.DataFrame(all_layer_stats)
    df_categorical = pd.DataFrame(all_categorical_rows)

    # Save CSVs
    layer_stats_csv = os.path.join(OUTPUT_DIR, "granule_layer_statistics.csv")
    categorical_csv = os.path.join(OUTPUT_DIR, "categorical_distributions.csv")
    df_layer_stats.to_csv(layer_stats_csv, index=False, encoding="utf-8")
    df_categorical.to_csv(categorical_csv, index=False, encoding="utf-8")
    logging.info(f"Saved layer statistics to {layer_stats_csv}")
    logging.info(f"Saved categorical distributions to {categorical_csv}")

    # Build Monthly Tile Comparison Table (Snow-Free Radiance and Quality)
    monthly_rows = []
    months = sorted(list(set(df_layer_stats["month"])))
    for m in months:
        for t in ["h21v05", "h22v05"]:
            sf_rad = df_layer_stats[
                (df_layer_stats["month"] == m)
                & (df_layer_stats["tile"] == t)
                & (df_layer_stats["layer_name"] == "AllAngle_Composite_Snow_Free")
            ]
            sf_q = df_categorical[
                (df_categorical["month"] == m)
                & (df_categorical["tile"] == t)
                & (
                    df_categorical["layer_name"]
                    == "AllAngle_Composite_Snow_Free_Quality"
                )
            ]
            sf_num = df_layer_stats[
                (df_layer_stats["month"] == m)
                & (df_layer_stats["tile"] == t)
                & (df_layer_stats["layer_name"] == "AllAngle_Composite_Snow_Free_Num")
            ]

            sc_rad = df_layer_stats[
                (df_layer_stats["month"] == m)
                & (df_layer_stats["tile"] == t)
                & (df_layer_stats["layer_name"] == "AllAngle_Composite_Snow_Covered")
            ]
            sc_q = df_categorical[
                (df_categorical["month"] == m)
                & (df_categorical["tile"] == t)
                & (
                    df_categorical["layer_name"]
                    == "AllAngle_Composite_Snow_Covered_Quality"
                )
            ]

            # Quality code counts
            q0_cnt = (
                sf_q[sf_q["category_code"] == 0]["count"].values[0]
                if len(sf_q[sf_q["category_code"] == 0]) > 0
                else 0
            )
            q1_cnt = (
                sf_q[sf_q["category_code"] == 1]["count"].values[0]
                if len(sf_q[sf_q["category_code"] == 1]) > 0
                else 0
            )
            q2_cnt = (
                sf_q[sf_q["category_code"] == 2]["count"].values[0]
                if len(sf_q[sf_q["category_code"] == 2]) > 0
                else 0
            )
            q255_cnt = (
                sf_q[sf_q["category_code"] == 255]["count"].values[0]
                if len(sf_q[sf_q["category_code"] == 255]) > 0
                else 0
            )

            # Snow-Covered Quality code counts
            sc_q0 = (
                sc_q[sc_q["category_code"] == 0]["count"].values[0]
                if len(sc_q[sc_q["category_code"] == 0]) > 0
                else 0
            )
            sc_q1 = (
                sc_q[sc_q["category_code"] == 1]["count"].values[0]
                if len(sc_q[sc_q["category_code"] == 1]) > 0
                else 0
            )
            sc_q2 = (
                sc_q[sc_q["category_code"] == 2]["count"].values[0]
                if len(sc_q[sc_q["category_code"] == 2]) > 0
                else 0
            )

            monthly_rows.append(
                {
                    "month": m,
                    "tile": t,
                    "sf_rad_valid_pct": sf_rad["valid_pct"].values[0]
                    if len(sf_rad) > 0
                    else np.nan,
                    "sf_rad_mean": sf_rad["mean"].values[0]
                    if len(sf_rad) > 0
                    else np.nan,
                    "sf_rad_median": sf_rad["median"].values[0]
                    if len(sf_rad) > 0
                    else np.nan,
                    "sf_rad_max": sf_rad["max"].values[0]
                    if len(sf_rad) > 0
                    else np.nan,
                    "sf_q0_good_pct": round(q0_cnt / TOTAL_CELLS * 100, 2),
                    "sf_q1_poor_pct": round(q1_cnt / TOTAL_CELLS * 100, 2),
                    "sf_q2_gapfill_pct": round(q2_cnt / TOTAL_CELLS * 100, 2),
                    "sf_q255_fill_pct": round(q255_cnt / TOTAL_CELLS * 100, 2),
                    "sf_num_mean_obs": sf_num["mean"].values[0]
                    if len(sf_num) > 0
                    else np.nan,
                    "sf_num_median_obs": sf_num["median"].values[0]
                    if len(sf_num) > 0
                    else np.nan,
                    "sc_rad_mean": sc_rad["mean"].values[0]
                    if len(sc_rad) > 0
                    else np.nan,
                    "sc_q0_good_pct": round(sc_q0 / TOTAL_CELLS * 100, 2),
                    "sc_q1_poor_pct": round(sc_q1 / TOTAL_CELLS * 100, 2),
                    "sc_q2_gapfill_pct": round(sc_q2 / TOTAL_CELLS * 100, 2),
                }
            )

    df_monthly = pd.DataFrame(monthly_rows)
    monthly_csv = os.path.join(OUTPUT_DIR, "monthly_tile_comparison.csv")
    df_monthly.to_csv(monthly_csv, index=False, encoding="utf-8")
    logging.info(f"Saved monthly tile comparison to {monthly_csv}")

    # Summary JSON
    summary_data = {
        "assessment_date_utc": datetime.now(timezone.utc).isoformat(),
        "total_granules_assessed": len(h5_files),
        "total_cells_per_granule": TOTAL_CELLS,
        "anomalies_detected": {
            "nan_cells_total": int(df_layer_stats["nan_cells"].sum()),
            "inf_cells_total": int(df_layer_stats["inf_cells"].sum()),
            "other_negative_cells_total": int(df_layer_stats["other_neg_cells"].sum()),
        },
        "outputs_generated": [layer_stats_csv, categorical_csv, monthly_csv, LOG_PATH],
    }
    summary_json = os.path.join(OUTPUT_DIR, "quality_assessment_summary.json")
    with open(summary_json, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2)
    logging.info(f"Saved summary JSON to {summary_json}")
    logging.info("Phase 3 Quality Assessment completed successfully.")


if __name__ == "__main__":
    main()
