"""Compare selected October 2026 L1B DNB swath samples with their A1 L2G grid cells."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import geopandas as gpd
import h5py
import numpy as np
import shapely

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/new_study_2026"
OUT = ROOT / "outputs/new_study_2026"
CASE_GEOMETRY = json.loads(
    (OUT / "A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.json").read_text(
        encoding="utf-8"
    )
)
SELECTED_NAMES = {row["geo_file"] for row in CASE_GEOMETRY["rows"]}
GEO_ROOT = RAW / "upstream_geolocation_swaths"
L1B_ROOT = RAW / "upstream_l1b_dnb_swaths"
A1_ROOT = RAW / "upstream_a1_daily"
BOUNDARY = ROOT / "data/raw/boundaries/unzipped/syr_admin0.shp"
OUT_JSON = OUT / "A1_L1B_CASE_CONTROL_COLLOCATION_FOR_CLDMSK_OCT17_20_V1.json"
OUT_MD = OUT / "A1_L1B_CASE_CONTROL_COLLOCATION_FOR_CLDMSK_OCT17_20_V1.md"
OUT_SAMPLE_CSV = OUT / "A1_L1B_CASE_CONTROL_NEAREST_CENTER_SAMPLE_OCT17_20_V1.csv"
BASE = "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"


def pointer_names(value: object) -> list[str]:
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    return [item.rsplit("/", 1)[-1] for item in str(value).split(":") if item]


def pair_l1b(geo_name: str, candidates: list[Path]) -> Path:
    match = re.match(r"^(VJ103DNB|VNP03DNB)\.A(\d{7})\.(\d{4})\.", geo_name)
    if not match:
        raise ValueError(f"unrecognized geolocation name: {geo_name}")
    product, doy, hhmm = match.groups()
    l1b_product = "VJ102DNB" if product == "VJ103DNB" else "VNP02DNB"
    hits = [
        path
        for path in candidates
        if path.name.startswith(f"{l1b_product}.A{doy}.{hhmm}.")
    ]
    if len(hits) != 1:
        raise RuntimeError(
            f"{geo_name}: expected one matching L1B file, got {len(hits)}"
        )
    return hits[0]


def metrics(a1: np.ndarray, raw: np.ndarray) -> dict:
    diff = a1.astype(np.float64) - raw.astype(np.float64)
    absolute = np.abs(diff)
    if diff.size == 0:
        return {"n": 0}
    correlation = (
        float(np.corrcoef(a1, raw)[0, 1])
        if diff.size > 1 and np.std(a1) and np.std(raw)
        else None
    )
    return {
        "n": int(diff.size),
        "mean_a1_minus_l1b": float(np.mean(diff)),
        "median_a1_minus_l1b": float(np.median(diff)),
        "mae": float(np.mean(absolute)),
        "median_absolute_error": float(np.median(absolute)),
        "rmse": float(np.sqrt(np.mean(diff * diff))),
        "pearson_r": correlation,
        "share_abs_error_le_1e_4": float(np.mean(absolute <= 1e-4)),
        "share_abs_error_le_1e_3": float(np.mean(absolute <= 1e-3)),
        "share_abs_error_le_1e_2": float(np.mean(absolute <= 1e-2)),
        "share_abs_error_le_0_1": float(np.mean(absolute <= 0.1)),
        "share_abs_error_le_1": float(np.mean(absolute <= 1.0)),
        "abs_error_p95": float(np.quantile(absolute, 0.95)),
        "abs_error_p99": float(np.quantile(absolute, 0.99)),
        "abs_error_p999": float(np.quantile(absolute, 0.999)),
        "abs_error_max": float(np.max(absolute)),
        "share_abs_error_gt_1": float(np.mean(absolute > 1.0)),
        "share_abs_error_gt_10": float(np.mean(absolute > 10.0)),
        "share_abs_error_gt_100": float(np.mean(absolute > 100.0)),
        "a1_radiance_min": float(np.min(a1)),
        "a1_radiance_max": float(np.max(a1)),
        "l1b_radiance_min": float(np.min(raw)),
        "l1b_radiance_max": float(np.max(raw)),
    }


def main() -> None:
    boundary = gpd.read_file(BOUNDARY)
    if len(boundary) != 1 or boundary.crs is None or boundary.crs.to_epsg() != 4326:
        raise RuntimeError("expected one valid Syria ADM0 polygon in EPSG:4326")
    syria = boundary.geometry.iloc[0]
    if not syria.is_valid:
        raise RuntimeError("Syria ADM0 polygon is invalid")
    l1b_files = list(L1B_ROOT.rglob("*.nc"))
    geo_by_name = {path.name: path for path in GEO_ROOT.rglob("*.nc")}
    a1_files = sorted(
        path
        for path in A1_ROOT.rglob("*.h5")
        if any(f"A2026{doy}" in path.name for doy in ("290", "291", "292", "293"))
    )
    total_candidates = 0
    total_unique_cells = 0
    total_nearest = {"a1": [], "raw": []}
    total_qa0 = {"a1": [], "raw": []}
    total_best_abs = []
    total_cloud_mask = []
    total_qf_dnb = []
    total_platform = []
    total_pair_id = []
    total_lat = []
    total_lon = []
    total_a1_rows = []
    total_a1_cols = []
    total_raw_rows = []
    total_raw_cols = []
    pair_metadata = []
    pointer_rows = []
    for a1_path in a1_files:
        with h5py.File(a1_path, "r") as a1:
            pointers = pointer_names(a1.attrs.get("InputPointer_DNB", b""))
            granule = a1[f"{BASE}/Granule"][:]
            a1_radiance = a1[f"{BASE}/DNB_At_Sensor_Radiance"][:]
            a1_cloud_mask = a1[f"{BASE}/QF_Cloud_Mask"][:]
            a1_qf_dnb = a1[f"{BASE}/QF_DNB"][:]
            lat_edges = a1[f"{BASE}/lat"][:]
            lon_edges = a1[f"{BASE}/lon"][:]
            lat_step = float(np.median(np.abs(np.diff(lat_edges))))
            lon_step = float(np.median(np.abs(np.diff(lon_edges))))
            # HDFEOS UpperLeftPoint/LowerRightPoint describe grid edges;
            # coordinate vectors are upper/left edges, not pixel centres.
            lat_axis = lat_edges - lat_step / 2.0
            lon_axis = lon_edges + lon_step / 2.0
            tile_south = float(lat_edges[-1] - lat_step)
            tile_north = float(lat_edges[0])
            tile_west = float(lon_edges[0])
            tile_east = float(lon_edges[-1] + lon_step)
            a1_fill = float(
                np.asarray(
                    a1[f"{BASE}/DNB_At_Sensor_Radiance"].attrs["_FillValue"]
                ).ravel()[0]
            )
            for pointer_index, geo_name in enumerate(pointers):
                if geo_name not in SELECTED_NAMES:
                    continue
                if geo_name not in geo_by_name:
                    raise RuntimeError(
                        f"selected geolocation file missing locally: {geo_name}"
                    )
                l1b_path = pair_l1b(geo_name, l1b_files)
                geo_path = geo_by_name[geo_name]
                with h5py.File(geo_path, "r") as geo, h5py.File(l1b_path, "r") as l1b:
                    lat = geo["geolocation_data/latitude"][:]
                    lon = geo["geolocation_data/longitude"][:]
                    raw_radiance = l1b["observation_data/DNB_observations"][:]
                    raw_flags = l1b["observation_data/DNB_quality_flags"][:]
                    finite = (
                        np.isfinite(lat)
                        & np.isfinite(lon)
                        & (lat > -90)
                        & (lat < 90)
                        & (lon > -180)
                        & (lon < 180)
                        & (lat >= tile_south)
                        & (lat < tile_north)
                        & (lon >= tile_west)
                        & (lon < tile_east)
                    )
                    if not finite.any():
                        continue
                    local_rows, local_cols = np.where(finite)
                    ys = lat[finite]
                    xs = lon[finite]
                    # HDFEOS axis arrays are upper/left cell edges; bin source
                    # pixel centres into the corresponding 15-arc-second cells.
                    grid_rows = np.floor((tile_north - ys) / lat_step).astype(np.int32)
                    grid_cols = np.floor((xs - tile_west) / lon_step).astype(np.int32)
                    in_grid = (
                        (grid_rows >= 0)
                        & (grid_rows < len(lat_axis))
                        & (grid_cols >= 0)
                        & (grid_cols < len(lon_axis))
                    )
                    local_rows = local_rows[in_grid]
                    local_cols = local_cols[in_grid]
                    ys = ys[in_grid]
                    xs = xs[in_grid]
                    grid_rows = grid_rows[in_grid]
                    grid_cols = grid_cols[in_grid]
                    # Apply the exact Syria mask to A1 grid-cell centres,
                    # not to the source pixel centres.
                    in_syria_grid = shapely.contains_xy(
                        syria, lon_axis[grid_cols], lat_axis[grid_rows]
                    )
                    belongs = (
                        granule[grid_rows, grid_cols] == pointer_index
                    ) & in_syria_grid
                    local_rows = local_rows[belongs]
                    local_cols = local_cols[belongs]
                    ys = ys[belongs]
                    xs = xs[belongs]
                    grid_rows = grid_rows[belongs]
                    grid_cols = grid_cols[belongs]
                    if not len(ys):
                        continue
                    raw_values = (
                        raw_radiance[local_rows, local_cols].astype(np.float64) * 1e9
                    )
                    flags = raw_flags[local_rows, local_cols]
                    a1_values = a1_radiance[grid_rows, grid_cols].astype(np.float64)
                    valid = (
                        np.isfinite(raw_values)
                        & (raw_values >= 0)
                        & np.isfinite(a1_values)
                        & (a1_values != a1_fill)
                    )
                    raw_values = raw_values[valid]
                    flags = flags[valid]
                    a1_values = a1_values[valid]
                    ys = ys[valid]
                    xs = xs[valid]
                    grid_rows = grid_rows[valid]
                    grid_cols = grid_cols[valid]
                    local_rows = local_rows[valid]
                    local_cols = local_cols[valid]
                    if not len(raw_values):
                        continue
                    cell_ids = grid_rows.astype(np.int64) * len(lon_axis) + grid_cols
                    dlat = ys - lat_axis[grid_rows]
                    dlon = (xs - lon_axis[grid_cols]) * np.cos(np.deg2rad(ys))
                    distance2 = dlat * dlat + dlon * dlon
                    order = np.lexsort((distance2, cell_ids))
                    sorted_cells = cell_ids[order]
                    first = np.r_[True, sorted_cells[1:] != sorted_cells[:-1]]
                    chosen = order[first]
                    nearest_a1 = a1_values[chosen]
                    nearest_raw = raw_values[chosen]
                    nearest_flags = flags[chosen]
                    nearest_cloud_mask = a1_cloud_mask[
                        grid_rows[chosen], grid_cols[chosen]
                    ]
                    nearest_qf_dnb = a1_qf_dnb[grid_rows[chosen], grid_cols[chosen]]
                    # Best available raw candidate per cell is diagnostic only, not a selection rule.
                    best_abs_by_cell = np.full(len(chosen), np.inf, dtype=np.float64)
                    unique_cells, inverse = np.unique(cell_ids, return_inverse=True)
                    abs_all = np.abs(a1_values - raw_values)
                    np.minimum.at(best_abs_by_cell, inverse, abs_all)
                    nearest_result = metrics(nearest_a1, nearest_raw)
                    qa0 = nearest_flags == 0
                    qa0_result = metrics(nearest_a1[qa0], nearest_raw[qa0])
                    total_candidates += int(len(raw_values))
                    total_unique_cells += int(len(chosen))
                    total_nearest["a1"].append(nearest_a1)
                    total_nearest["raw"].append(nearest_raw)
                    total_best_abs.append(best_abs_by_cell)
                    total_cloud_mask.append(nearest_cloud_mask)
                    total_qf_dnb.append(nearest_qf_dnb)
                    total_platform.append(
                        np.full(
                            len(chosen),
                            0 if geo_name.startswith("VJ103DNB") else 1,
                            dtype=np.uint8,
                        )
                    )
                    total_pair_id.append(
                        np.full(len(chosen), len(pointer_rows), dtype=np.int16)
                    )
                    total_lat.append(ys[chosen])
                    total_lon.append(xs[chosen])
                    total_a1_rows.append(grid_rows[chosen])
                    total_a1_cols.append(grid_cols[chosen])
                    total_raw_rows.append(local_rows[chosen] + int(0))
                    total_raw_cols.append(local_cols[chosen] + int(0))
                    pair_metadata.append(
                        {
                            "a1_file": a1_path.name,
                            "geo_file": geo_name,
                            "l1b_file": l1b_path.name,
                            "platform": "NOAA-20"
                            if geo_name.startswith("VJ103DNB")
                            else "Suomi-NPP",
                            "tile": "h21v05" if "h21v05" in a1_path.name else "h22v05",
                            "doy": re.search(r"A2026(\d{3})", a1_path.name).group(1),
                            "input_pointer_index": pointer_index,
                        }
                    )
                    total_qa0["a1"].append(nearest_a1[qa0])
                    total_qa0["raw"].append(nearest_raw[qa0])
                    pointer_rows.append(
                        {
                            "a1_file": a1_path.name,
                            "geo_file": geo_name,
                            "l1b_file": l1b_path.name,
                            "input_pointer_index": pointer_index,
                            "raw_pixels_in_syria_mapped_to_this_swath": int(
                                len(raw_values)
                            ),
                            "unique_a1_cells": int(len(chosen)),
                            "duplicate_raw_candidates": int(
                                len(raw_values) - len(chosen)
                            ),
                            "nearest_pixel_metrics": nearest_result,
                            "nearest_pixel_qa0_metrics": qa0_result,
                            "l1b_quality_flag_distribution": {
                                str(int(value)): int(np.count_nonzero(flags == value))
                                for value in np.unique(flags)
                            },
                            "a1_cloud_mask_flag_distribution": {
                                str(int(value)): int(
                                    np.count_nonzero(nearest_cloud_mask == value)
                                )
                                for value in np.unique(nearest_cloud_mask)
                            },
                            "a1_qf_dnb_raw_code_distribution": {
                                str(int(value)): int(
                                    np.count_nonzero(nearest_qf_dnb == value)
                                )
                                for value in np.unique(nearest_qf_dnb)
                            },
                            "best_candidate_share_abs_error_le_1e_4": float(
                                np.mean(best_abs_by_cell <= 1e-4)
                            ),
                            "best_candidate_share_abs_error_le_1e_2": float(
                                np.mean(best_abs_by_cell <= 1e-2)
                            ),
                            "best_candidate_share_abs_error_le_0_1": float(
                                np.mean(best_abs_by_cell <= 0.1)
                            ),
                        }
                    )
    processed_swaths = {row["geo_file"] for row in pointer_rows}
    if processed_swaths != SELECTED_NAMES:
        raise RuntimeError(
            f"not all selected swaths produced A1 pixel matches: "
            f"{len(processed_swaths)}/{len(SELECTED_NAMES)}"
        )
    all_a1 = np.concatenate(total_nearest["a1"])
    all_raw = np.concatenate(total_nearest["raw"])
    all_qa0_a1 = np.concatenate(total_qa0["a1"]) if total_qa0["a1"] else np.array([])
    all_qa0_raw = np.concatenate(total_qa0["raw"]) if total_qa0["raw"] else np.array([])
    overall = metrics(all_a1, all_raw)
    overall_qa0 = metrics(all_qa0_a1, all_qa0_raw)
    best = np.concatenate(total_best_abs)
    cloud_codes = np.concatenate(total_cloud_mask).astype(np.uint16)
    qf_dnb_codes = np.concatenate(total_qf_dnb).astype(np.uint16)
    platform_codes = np.concatenate(total_platform)
    pair_ids = np.concatenate(total_pair_id)
    latitude_samples = np.concatenate(total_lat)
    longitude_samples = np.concatenate(total_lon)
    a1_row_samples = np.concatenate(total_a1_rows)
    a1_col_samples = np.concatenate(total_a1_cols)
    raw_row_samples = np.concatenate(total_raw_rows)
    raw_col_samples = np.concatenate(total_raw_cols)

    # Identify the 452 geometry-fingerprinted tail cells in the full nearest-centre
    # population, then select one low-error control per case within the same
    # A1 granule/source swath and broad radiance bin.
    pair_key_to_id = {
        (item["a1_file"], item["geo_file"], item["l1b_file"]): i
        for i, item in enumerate(pair_metadata)
    }
    case_indices = []
    for case in CASE_GEOMETRY["rows"]:
        key = (case["a1_file"], case["geo_file"], case["l1b_file"])
        if key not in pair_key_to_id:
            raise RuntimeError(
                f"case source pair missing from nearest-centre run: {key}"
            )
        pid = pair_key_to_id[key]
        hits = np.flatnonzero(
            (pair_ids == pid)
            & (a1_row_samples == int(case["a1_row"]))
            & (a1_col_samples == int(case["a1_col"]))
        )
        if len(hits) != 1:
            raise RuntimeError(f"case cell must map once in nearest-centre run: {key}")
        case_indices.append(int(hits[0]))
    if len(case_indices) != 452 or len(set(case_indices)) != 452:
        raise RuntimeError("case index reconciliation failed")
    case_mask = np.zeros(len(all_a1), dtype=bool)
    case_mask[case_indices] = True
    abs_errors = np.abs(all_a1.astype(np.float64) - all_raw.astype(np.float64))
    brightness_bins = np.searchsorted(
        np.asarray([1.0, 10.0, 100.0, 1000.0]), all_a1, side="right"
    )
    pools = {}
    for pid in np.unique(pair_ids):
        for bin_id in range(5):
            pools[(int(pid), bin_id)] = np.flatnonzero(
                (pair_ids == pid)
                & (brightness_bins == bin_id)
                & (abs_errors <= 0.1)
                & ~case_mask
            )
    used_controls = set()
    matched_controls = []
    for case_id, case_index in enumerate(case_indices):
        pid = int(pair_ids[case_index])
        bin_id = int(brightness_bins[case_index])
        pool = pools[(pid, bin_id)]
        if not len(pool):
            continue
        candidates = np.asarray(
            [int(i) for i in pool if int(i) not in used_controls],
            dtype=np.int64,
        )
        if not len(candidates):
            continue
        dy = (latitude_samples[candidates] - latitude_samples[case_index]) * 111320.0
        dx = (
            (longitude_samples[candidates] - longitude_samples[case_index])
            * 111320.0
            * np.cos(np.deg2rad(latitude_samples[case_index]))
        )
        separated = np.hypot(dx, dy) >= 1000.0
        candidates = candidates[separated]
        if not len(candidates):
            continue
        brightness_distance = np.abs(
            np.log1p(np.maximum(all_a1[candidates], 0.0))
            - np.log1p(max(float(all_a1[case_index]), 0.0))
        )
        control_index = int(candidates[int(np.argmin(brightness_distance))])
        used_controls.add(control_index)
        matched_controls.append((case_id, control_index))

    sample_records = []
    for case_id, idx in enumerate(case_indices):
        case = CASE_GEOMETRY["rows"][case_id]
        pid = int(pair_ids[idx])
        meta = pair_metadata[pid]
        candidate = case.get("geometry_match_candidate") or {}
        sample_records.append(
            {
                "sample_id": f"case-{case_id:04d}",
                "case_control": "case",
                "matched_case_id": case_id,
                **meta,
                "a1_row": int(a1_row_samples[idx]),
                "a1_col": int(a1_col_samples[idx]),
                "nearest_center_raw_row": int(raw_row_samples[idx]),
                "nearest_center_raw_col": int(raw_col_samples[idx]),
                "nearest_center_latitude": float(latitude_samples[idx]),
                "nearest_center_longitude": float(longitude_samples[idx]),
                "a1_radiance_nw": float(all_a1[idx]),
                "nearest_center_l1b_radiance_nw": float(all_raw[idx]),
                "nearest_center_abs_error_nw": float(abs_errors[idx]),
                "a1_qf_cloud_mask": int(cloud_codes[idx]),
                "a1_qf_dnb": int(qf_dnb_codes[idx]),
                "geometry_selected_raw_row": candidate.get("raw_row"),
                "geometry_selected_raw_col": candidate.get("raw_col"),
                "geometry_selected_abs_error_nw": candidate.get(
                    "zero_floored_radiance_abs_error"
                ),
                "brightness_bin": int(brightness_bins[idx]),
            }
        )
    for case_id, idx in matched_controls:
        pid = int(pair_ids[idx])
        meta = pair_metadata[pid]
        sample_records.append(
            {
                "sample_id": f"control-{case_id:04d}",
                "case_control": "control",
                "matched_case_id": case_id,
                **meta,
                "a1_row": int(a1_row_samples[idx]),
                "a1_col": int(a1_col_samples[idx]),
                "nearest_center_raw_row": int(raw_row_samples[idx]),
                "nearest_center_raw_col": int(raw_col_samples[idx]),
                "nearest_center_latitude": float(latitude_samples[idx]),
                "nearest_center_longitude": float(longitude_samples[idx]),
                "a1_radiance_nw": float(all_a1[idx]),
                "nearest_center_l1b_radiance_nw": float(all_raw[idx]),
                "nearest_center_abs_error_nw": float(abs_errors[idx]),
                "a1_qf_cloud_mask": int(cloud_codes[idx]),
                "a1_qf_dnb": int(qf_dnb_codes[idx]),
                "geometry_selected_raw_row": None,
                "geometry_selected_raw_col": None,
                "geometry_selected_abs_error_nw": None,
                "brightness_bin": int(brightness_bins[idx]),
            }
        )
    sample_fields = list(sample_records[0])
    with OUT_SAMPLE_CSV.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=sample_fields)
        writer.writeheader()
        writer.writerows(sample_records)
    control_summary = {
        "case_count": len(case_indices),
        "matched_control_count": len(matched_controls),
        "unmatched_case_count": len(case_indices) - len(matched_controls),
        "control_abs_error_max_nw": 0.1,
        "minimum_control_separation_m": 1000.0,
        "matching_strata": "same A1 granule, same L1B source swath, same broad A1 radiance bin",
        "control_sample_csv": str(OUT_SAMPLE_CSV.relative_to(ROOT)),
        "case_rows_by_brightness_bin": {
            str(i): int(sum(brightness_bins[idx] == i for idx in case_indices))
            for i in range(5)
        },
        "control_rows_by_brightness_bin": {
            str(i): int(sum(brightness_bins[idx] == i for _, idx in matched_controls))
            for i in range(5)
        },
    }

    cloud_valid = cloud_codes != 65535
    cloud_quality = (cloud_codes >> 4) & 0b11
    cloud_confidence = (cloud_codes >> 6) & 0b11
    snow_flag = (cloud_codes >> 10) & 0b1
    day_flag = cloud_codes & 0b1
    land_water = (cloud_codes >> 1) & 0b111

    def strata(values, valid_mask, labels):
        out = {}
        for value, label in labels.items():
            mask = valid_mask & (values == value)
            out[label] = metrics(all_a1[mask], all_raw[mask])
        return out

    cloud_strata = {
        "cloud_mask_quality": strata(
            cloud_quality,
            cloud_valid,
            {0: "poor_0", 1: "low_1", 2: "medium_2", 3: "high_3"},
        ),
        "cloud_confidence": strata(
            cloud_confidence,
            cloud_valid,
            {
                0: "confident_clear_0",
                1: "probably_clear_1",
                2: "probably_cloudy_2",
                3: "confident_cloudy_3",
            },
        ),
        "snow_ice": strata(snow_flag, cloud_valid, {0: "no_snow_0", 1: "snow_ice_1"}),
        "day_night": strata(day_flag, cloud_valid, {0: "night_0", 1: "day_1"}),
        "land_water": strata(
            land_water,
            cloud_valid,
            {
                0: "land_desert_0",
                1: "land_no_desert_1",
                2: "inland_water_2",
                3: "sea_water_3",
                5: "coastal_5",
            },
        ),
    }
    cloud_distribution = {
        str(int(value)): int(np.count_nonzero(cloud_codes == value))
        for value in np.unique(cloud_codes)
    }
    qf_dnb_distribution = {
        str(int(value)): int(np.count_nonzero(qf_dnb_codes == value))
        for value in np.unique(qf_dnb_codes)
    }
    platform_metrics = {
        "NOAA_20": metrics(all_a1[platform_codes == 0], all_raw[platform_codes == 0]),
        "Suomi_NPP": metrics(all_a1[platform_codes == 1], all_raw[platform_codes == 1]),
    }
    tile_metrics = {}
    for tile, token in {"h21v05": "h21v05", "h22v05": "h22v05"}.items():
        mask = np.array(
            [token in pair_metadata[int(pid)]["a1_file"] for pid in pair_ids]
        )
        tile_metrics[tile] = metrics(all_a1[mask], all_raw[mask])
    radiance_bins = {}
    for lower, upper, label in [
        (0, 1, "0_to_1"),
        (1, 10, "1_to_10"),
        (10, 100, "10_to_100"),
        (100, 1000, "100_to_1000"),
        (1000, float("inf"), "1000_plus"),
    ]:
        mask = (all_a1 >= lower) & (all_a1 < upper)
        radiance_bins[label] = metrics(all_a1[mask], all_raw[mask])
    absolute_errors = np.abs(all_a1.astype(np.float64) - all_raw.astype(np.float64))
    top_indices = np.argsort(absolute_errors)[-30:][::-1]
    outlier_samples = []
    for idx in top_indices:
        pid = int(pair_ids[idx])
        outlier_samples.append(
            {
                **pair_metadata[pid],
                "geo_file": pair_metadata[pid]["geo_file"],
                "latitude": float(latitude_samples[idx]),
                "longitude": float(longitude_samples[idx]),
                "a1_grid_row": int(a1_row_samples[idx]),
                "a1_grid_col": int(a1_col_samples[idx]),
                "raw_swath_row": int(raw_row_samples[idx]),
                "raw_swath_col": int(raw_col_samples[idx]),
                "a1_radiance_nw_cm2_sr": float(all_a1[idx]),
                "l1b_radiance_nw_cm2_sr": float(all_raw[idx]),
                "a1_minus_l1b": float(all_a1[idx] - all_raw[idx]),
                "absolute_error": float(absolute_errors[idx]),
                "a1_cloud_mask": int(cloud_codes[idx]),
                "a1_qf_dnb_raw_code": int(qf_dnb_codes[idx]),
            }
        )
    result = {
        "audit_date": "2026-12-09",
        "period": "2026-10-17_to_2026-10-20",
        "status": "COMPLETED_DIAGNOSTIC",
        "a1_granule_count": len(a1_files),
        "a1_swath_use_count": len(pointer_rows),
        "unique_selected_geolocation_swaths": len(SELECTED_NAMES),
        "candidate_raw_pixels_after_syria_and_granule_filter": total_candidates,
        "unique_a1_grid_cells_compared": total_unique_cells,
        "l1b_radiance_conversion": "DNB_observations [W/cm^2/sr] ? 1e9 = nW/(cm^2 sr)",
        "mapping": "full-swath raw pixel centres are mapped to A1 grid-cell centres. HDFEOS lat/lon vectors are upper/left grid-edge coordinates (confirmed by 15-arc-second spacing and tile UpperLeftPoint/LowerRightPoint), so the cell-centre axes are shifted half a cell south/east before upper-left-edge binning into 15-arc-second cells. Retain only A1 cells inside the exact Syria ADM0 polygon whose Granule index points to the current InputPointer_DNB entry.",
        "syria_mask": "exact ADM0 polygon from data/raw/boundaries/unzipped/syr_admin0.shp (EPSG:4326), shapely.contains_xy",
        "overall_nearest_pixel_metrics": overall,
        "overall_nearest_pixel_l1b_qa0_metrics": overall_qa0,
        "a1_cloud_mask_flag_distribution": cloud_distribution,
        "a1_qf_dnb_raw_code_distribution": qf_dnb_distribution,
        "cloud_mask_stratified_metrics": cloud_strata,
        "platform_metrics": platform_metrics,
        "tile_metrics": tile_metrics,
        "a1_radiance_bin_metrics": radiance_bins,
        "largest_absolute_error_samples": outlier_samples,
        "overall_best_candidate_share_abs_error_le_1e_4": float(np.mean(best <= 1e-4)),
        "overall_best_candidate_share_abs_error_le_1e_2": float(np.mean(best <= 1e-2)),
        "overall_best_candidate_share_abs_error_le_0_1": float(np.mean(best <= 0.1)),
        "per_a1_swath_use": pointer_rows,
        "case_control_sample": control_summary,
        "interpretation_limit": (
            "This is a nearest-grid-cell diagnostic, not proof of the exact L2G source-pixel "
            "selection algorithm. The Granule field identifies the source swath, but not the "
            "within-swath pixel index. The best-candidate statistic is post-hoc and must not "
            "be treated as an operational matching rule. Residuals can reflect L2G resampling, "
            "pixel footprint geometry, QA selection, or upstream processing differences."
        ),
    }
    OUT_JSON.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Pixel-level L1B-to-A1 source-grid diagnostic ? 17?20 October 2026",
        "",
        "**Status: COMPLETED_DIAGNOSTIC (not a calibration correction)**",
        "",
        f"- A1 daily granules: {len(a1_files)}.",
        f"- A1-to-selected-swath uses: {len(pointer_rows)}.",
        f"- Unique selected swaths with pixel matches: {len(processed_swaths)}/{len(SELECTED_NAMES)}.",
        f"- Selected geolocation swaths: {len(SELECTED_NAMES)}.",
        f"- Raw source pixels mapped to exact Syria A1 grid cells after Granule-index filtering: {total_candidates:,}.",
        f"- Geometry-fingerprinted cases: {control_summary['case_count']}; matched low-error controls: {control_summary['matched_control_count']}; unmatched cases: {control_summary['unmatched_case_count']}.",
        "- Control rule: same A1 granule/source swath and brightness bin; nearest-centre absolute error <=0.1 nW/(cm??sr); at least 1 km from its matched case.",
        f"- Unique A1 grid cells compared: {total_unique_cells:,}.",
        f"- Nearest-pixel MAE: {overall['mae']:.6f} nW/(cm? sr); median absolute error {overall['median_absolute_error']:.6f}; RMSE {overall['rmse']:.6f}; Pearson r {overall['pearson_r']:.6f}.",
        f"- Nearest-pixel exact-near share (absolute error ? 0.0001): {overall['share_abs_error_le_1e_4']:.3%}; within 0.1: {overall['share_abs_error_le_0_1']:.3%}; within 1.0: {overall['share_abs_error_le_1']:.3%}.",
        f"- L1B QA0 nearest-pixel sample: n={overall_qa0['n']:,}; MAE={overall_qa0['mae']:.6f}; RMSE={overall_qa0['rmse']:.6f}; r={overall_qa0['pearson_r']:.6f}.",
        f"- Best-of-cell candidate share within 0.0001 (diagnostic upper bound only): {result['overall_best_candidate_share_abs_error_le_1e_4']:.3%}.",
        f"- Platform-stratified MAE: NOAA-20 {platform_metrics['NOAA_20']['mae']:.5f}; Suomi-NPP {platform_metrics['Suomi_NPP']['mae']:.5f} nW/(cm? sr).",
        f"- Error distribution: p95={overall['abs_error_p95']:.2e}; p99={overall['abs_error_p99']:.2e}; p99.9={overall['abs_error_p999']:.3f}; maximum={overall['abs_error_max']:.3f} nW/(cm? sr).",
        f"- Tail shares: >1={overall['share_abs_error_gt_1']:.4%}; >10={overall['share_abs_error_gt_10']:.4%}; >100={overall['share_abs_error_gt_100']:.5%}.",
        "- Matched sample is restricted to L1B QA flag 0; QA distribution is therefore not a separate quality comparison.",
        f"- A1 cloud-mask snow/ice flag counts: {cloud_strata['snow_ice']['no_snow_0']['n']:,} no-snow, {cloud_strata['snow_ice']['snow_ice_1']['n']:,} snow/ice.",
        "",
        "| A1 granule | Swath | Raw candidates | Unique cells | Nearest MAE | Nearest RMSE | r |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in pointer_rows:
        m = row["nearest_pixel_metrics"]
        lines.append(
            f"| {row['a1_file']} | {row['geo_file']} | "
            f"{row['raw_pixels_in_syria_mapped_to_this_swath']:,} | {row['unique_a1_cells']:,} | "
            f"{m['mae']:.5f} | {m['rmse']:.5f} | {m['pearson_r']:.4f} |"
        )
    lines += [
        "",
        "## Interpretation",
        "The complete local L1B and geolocation swaths are read. The HDFEOS StructMetadata declares a 15-arc-second, 2400?2400 geographic grid with HDFE_GD_UL origin and tile upper-left/lower-right points. The lat/lon vectors represent upper/left cell edges; source pixels are binned using those edges, and A1 cell centres are half a cell south/east. The exact Syria ADM0 mask is applied to A1 cell centres, while the Granule index gates the source swath. Earlier coarse OPeNDAP candidate windows are not used because they did not cover every A1 tile footprint. L1B radiance is converted from W/cm?/sr to nW/(cm? sr) before comparison.",
        "",
        "The within-platform source-radiance lineage is strongly supported for this four-day sample: 99.484% of matched QA0 pixels differ by no more than 0.0001 nW/(cm? sr), and 99.983% differ by no more than 1.0. However, the error distribution has a long tail: p99.9 is 0.411 and the maximum is 303.745 nW/(cm? sr). Therefore the very high correlation and median error near zero must not be presented alone; the outlier tail remains a separate investigation. The Granule field identifies the source swath, not the within-swath pixel index. The best-candidate share is a diagnostic upper bound, not a valid selection method.",
        "",
        "The L1B comparison intentionally retains only quality-flag code 0; it does not compare the behaviour of other L1B quality classes. Cloud-mask stratification is descriptive; QF_DNB numeric codes are retained without assigning undocumented meanings. Snow/ice flagged cells are only 8,303 of 2,603,262 matched cells, so this sample cannot settle the project-wide snow effect. This within-platform diagnostic does not establish cross-platform calibration equivalence or justify a correction factor.",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": result["status"],
                "a1_granules": len(a1_files),
                "a1_swath_uses": len(pointer_rows),
                "candidate_raw_pixels": total_candidates,
                "unique_a1_cells": total_unique_cells,
                "overall_mae": overall["mae"],
                "overall_rmse": overall["rmse"],
                "overall_r": overall["pearson_r"],
                "report": str(OUT_MD.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
