"""Compare selected October 2026 L1B DNB swath samples with their A1 L2G grid cells."""

from __future__ import annotations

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
SELECTED = json.loads(
    (OUT / "A1_UPSTREAM_DNB_GEOLOCATION_SWATHS_USED_IN_SYRIA_OCT17_20.json").read_text(
        encoding="utf-8"
    )
)
WINDOWS = json.loads(
    (
        OUT / "A1_UPSTREAM_DNB_GEOLOCATION_OPENDAP_SYRIA_WINDOW_PLAN_OCT17_20.json"
    ).read_text(encoding="utf-8")
)
WINDOW_BY_FILE = {row["file"]: row["window"] for row in WINDOWS["files"]}
SELECTED_NAMES = {
    row.get("geolocation_swath", row.get("file")) for row in SELECTED["swaths"]
}
GEO_ROOT = RAW / "upstream_geolocation_swaths"
L1B_ROOT = RAW / "upstream_l1b_dnb_swaths"
A1_ROOT = RAW / "upstream_a1_daily"
BOUNDARY = ROOT / "data/raw/boundaries/unzipped/syr_admin0.shp"
OUT_JSON = OUT / "A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V2.json"
OUT_MD = OUT / "A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V2.md"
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


def nearest_axis(axis: np.ndarray, values: np.ndarray) -> np.ndarray:
    if axis[0] > axis[-1]:
        ordered = -axis
        query = -values
    else:
        ordered = axis
        query = values
    upper = np.searchsorted(ordered, query)
    upper = np.clip(upper, 0, len(axis) - 1)
    lower = np.maximum(upper - 1, 0)
    choose_upper = np.abs(axis[upper] - values) < np.abs(axis[lower] - values)
    return np.where(choose_upper, upper, lower).astype(np.int32)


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
    pointer_rows = []
    for a1_path in a1_files:
        with h5py.File(a1_path, "r") as a1:
            pointers = pointer_names(a1.attrs.get("InputPointer_DNB", b""))
            granule = a1[f"{BASE}/Granule"][:]
            a1_radiance = a1[f"{BASE}/DNB_At_Sensor_Radiance"][:]
            lat_axis = a1[f"{BASE}/lat"][:]
            lon_axis = a1[f"{BASE}/lon"][:]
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
                if geo_name not in WINDOW_BY_FILE:
                    raise RuntimeError(
                        f"no candidate window for selected swath: {geo_name}"
                    )
                l1b_path = pair_l1b(geo_name, l1b_files)
                window = WINDOW_BY_FILE[geo_name]
                r0, r1 = int(window["row_min"]), int(window["row_max"]) + 1
                c0, c1 = int(window["col_min"]), int(window["col_max"]) + 1
                geo_path = geo_by_name[geo_name]
                with h5py.File(geo_path, "r") as geo, h5py.File(l1b_path, "r") as l1b:
                    lat = geo["geolocation_data/latitude"][r0:r1, c0:c1]
                    lon = geo["geolocation_data/longitude"][r0:r1, c0:c1]
                    raw_radiance = l1b["observation_data/DNB_observations"][
                        r0:r1, c0:c1
                    ]
                    raw_flags = l1b["observation_data/DNB_quality_flags"][r0:r1, c0:c1]
                    finite = (
                        np.isfinite(lat)
                        & np.isfinite(lon)
                        & (lat > -90)
                        & (lat < 90)
                        & (lon > -180)
                        & (lon < 180)
                        & (lat >= lat_axis.min())
                        & (lat <= lat_axis.max())
                        & (lon >= lon_axis.min())
                        & (lon <= lon_axis.max())
                    )
                    if not finite.any():
                        continue
                    local_rows, local_cols = np.where(finite)
                    ys = lat[finite]
                    xs = lon[finite]
                    in_syria = shapely.contains_xy(syria, xs, ys)
                    local_rows = local_rows[in_syria]
                    local_cols = local_cols[in_syria]
                    ys = ys[in_syria]
                    xs = xs[in_syria]
                    if not len(ys):
                        continue
                    grid_rows = nearest_axis(lat_axis, ys)
                    grid_cols = nearest_axis(lon_axis, xs)
                    a1_assigned_syria_cells = int(
                        np.count_nonzero(
                            (granule == pointer_index)
                            & shapely.contains_xy(
                                syria,
                                np.broadcast_to(lon_axis[None, :], granule.shape),
                                np.broadcast_to(lat_axis[:, None], granule.shape),
                            )
                        )
                    )
                    belongs = granule[grid_rows, grid_cols] == pointer_index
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
    if len(pointer_rows) < 17:
        raise RuntimeError(
            f"expected at least 17 A1?swath uses, found {len(pointer_rows)}"
        )
    all_a1 = np.concatenate(total_nearest["a1"])
    all_raw = np.concatenate(total_nearest["raw"])
    all_qa0_a1 = np.concatenate(total_qa0["a1"]) if total_qa0["a1"] else np.array([])
    all_qa0_raw = np.concatenate(total_qa0["raw"]) if total_qa0["raw"] else np.array([])
    overall = metrics(all_a1, all_raw)
    overall_qa0 = metrics(all_qa0_a1, all_qa0_raw)
    best = np.concatenate(total_best_abs)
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
        "mapping": "nearest A1 15-arc-second lat/lon grid-cell centre using the A1 lat/lon coordinate axes; only cells whose Granule index points to the current InputPointer_DNB entry are retained",
        "syria_mask": "exact ADM0 polygon from data/raw/boundaries/unzipped/syr_admin0.shp (EPSG:4326), shapely.contains_xy",
        "overall_nearest_pixel_metrics": overall,
        "overall_nearest_pixel_l1b_qa0_metrics": overall_qa0,
        "overall_best_candidate_share_abs_error_le_1e_4": float(np.mean(best <= 1e-4)),
        "overall_best_candidate_share_abs_error_le_1e_2": float(np.mean(best <= 1e-2)),
        "overall_best_candidate_share_abs_error_le_0_1": float(np.mean(best <= 0.1)),
        "per_a1_swath_use": pointer_rows,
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
        f"- Unique selected swaths with pixel matches: {len(processed_swaths)}/17.",
        f"- Selected geolocation swaths: {len(SELECTED_NAMES)}.",
        f"- Raw Syria pixels retained after exact polygon and A1 Granule-index filtering: {total_candidates:,}.",
        f"- Unique A1 grid cells compared: {total_unique_cells:,}.",
        f"- Nearest-pixel MAE: {overall['mae']:.6f} nW/(cm? sr); median absolute error {overall['median_absolute_error']:.6f}; RMSE {overall['rmse']:.6f}; Pearson r {overall['pearson_r']:.6f}.",
        f"- Nearest-pixel exact-near share (absolute error ? 0.0001): {overall['share_abs_error_le_1e_4']:.3%}; within 0.1: {overall['share_abs_error_le_0_1']:.3%}; within 1.0: {overall['share_abs_error_le_1']:.3%}.",
        f"- L1B QA0 nearest-pixel sample: n={overall_qa0['n']:,}; MAE={overall_qa0['mae']:.6f}; RMSE={overall_qa0['rmse']:.6f}; r={overall_qa0['pearson_r']:.6f}.",
        f"- Best-of-cell candidate share within 0.0001 (diagnostic upper bound only): {result['overall_best_candidate_share_abs_error_le_1e_4']:.3%}.",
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
        "The A1 Granule layer is used as the source-swath gate, and the A1 HDFEOS lat/lon coordinate axes are used as the 15-arc-second grid reference. The L1B radiance is converted from W/cm?/sr to nW/(cm? sr) before comparison. This avoids comparing unrelated swaths or assuming an unverified tile transform.",
        "",
        "The nearest-grid-cell comparison is expected to differ from exact L2G source-pixel selection where several L1B pixels map to one grid cell or where the L2G processor applies its own selection/resampling logic. The best-candidate share is a diagnostic upper bound, not a valid selection method.",
        "",
        "No cross-platform correction factor is inferred from this diagnostic. The audit tests data lineage and approximate radiance consistency only.",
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
