"""Forensically test neighboring L1B pixel matches for the Oct 17-20 A1 residual tail.

This is a post-hoc diagnostic, not a reconstruction of NASA's L2G selection rule.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path

import geopandas as gpd
import h5py
import numpy as np
import shapely

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/new_study_2026"
OUT = ROOT / "outputs/new_study_2026"
BOUNDARY = ROOT / "data/raw/boundaries/unzipped/syr_admin0.shp"
OUT_JSON = OUT / "A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.json"
OUT_MD = OUT / "A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.md"
OUT_CSV = OUT / "A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.csv"
V7_JSON = OUT / "A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V7.json"
SELECTED_JSON = OUT / "A1_UPSTREAM_DNB_GEOLOCATION_SWATHS_USED_IN_SYRIA_OCT17_20.json"
BASE = "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/"
DAYS = ("290", "291", "292", "293")
MATCH_TOLERANCE = 1e-4
TAIL_THRESHOLD = 1.0


def decode_names(value: object) -> list[str]:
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
        raise RuntimeError(f"{geo_name}: expected one L1B match, got {len(hits)}")
    return hits[0]


def validate_pointer_alignment(geo: list[str], l2g: list[str], ptdn: list[str]) -> None:
    if not (len(geo) == len(l2g) == len(ptdn)):
        raise RuntimeError(
            f"pointer-list lengths differ: GEO={len(geo)}, L2G={len(l2g)}, PTDN={len(ptdn)}"
        )
    for index, (geo_name, l2g_name, ptdn_name) in enumerate(zip(geo, l2g, ptdn)):
        geo_match = re.search(r"\.A(\d{7})\.(\d{4})\.", geo_name)
        l2g_match = re.search(r"\.A(\d{7})\.h\d{2}v\d{2}\.(\d{4})\.", l2g_name)
        ptdn_match = re.search(r"\.A(\d{7})\.h\d{2}v\d{2}\.(\d{4})\.", ptdn_name)
        if not (geo_match and l2g_match and ptdn_match):
            raise RuntimeError(f"unparseable pointer entry at index {index}")
        if (
            geo_match.groups() != l2g_match.groups()
            or geo_match.groups() != ptdn_match.groups()
        ):
            raise RuntimeError(
                f"pointer index {index} is not time-aligned: "
                f"{geo_name} | {l2g_name} | {ptdn_name}"
            )


def summarize(rows: list[dict], label: str) -> dict:
    subset = [row for row in rows if row["nearest_abs_error"] > float(label)]
    matched = [row for row in subset if row["neighbor_match_found"]]
    offsets = Counter(
        f"{row['neighbor_cell_row_offset']},{row['neighbor_cell_col_offset']}"
        for row in matched
    )
    distances = [row["neighbor_match_distance_m"] for row in matched]
    errors = [row["neighbor_match_abs_error"] for row in matched]
    return {
        "threshold_abs_error_gt": float(label),
        "n": len(subset),
        "neighbor_radiance_matches": len(matched),
        "neighbor_match_share": len(matched) / len(subset) if subset else None,
        "same_center_cell_matches": sum(
            row["neighbor_cell_row_offset"] == 0
            and row["neighbor_cell_col_offset"] == 0
            for row in matched
        ),
        "adjacent_center_cell_matches": sum(
            row["neighbor_cell_row_offset"] != 0 or row["neighbor_cell_col_offset"] != 0
            for row in matched
        ),
        "center_cell_offset_counts": dict(sorted(offsets.items())),
        "match_distance_m_min_median_max": (
            [
                float(np.min(distances)),
                float(np.median(distances)),
                float(np.max(distances)),
            ]
            if distances
            else None
        ),
        "match_abs_error_max": float(np.max(errors)) if errors else None,
        "match_abs_error_median": float(np.median(errors)) if errors else None,
    }


def main() -> None:
    v7_reference = json.loads(V7_JSON.read_text(encoding="utf-8"))
    selected_data = json.loads(SELECTED_JSON.read_text(encoding="utf-8"))
    selected_names = {
        row.get("geolocation_swath", row.get("file")) for row in selected_data["swaths"]
    }
    boundary = gpd.read_file(BOUNDARY)
    if len(boundary) != 1 or boundary.crs is None or boundary.crs.to_epsg() != 4326:
        raise RuntimeError("expected one Syria ADM0 polygon in EPSG:4326")
    syria = boundary.geometry.iloc[0]
    if not syria.is_valid:
        raise RuntimeError("Syria ADM0 polygon is invalid")

    a1_root = RAW / "upstream_a1_daily"
    geo_root = RAW / "upstream_geolocation_swaths"
    l1b_root = RAW / "upstream_l1b_dnb_swaths"
    a1_files = sorted(
        path
        for path in a1_root.rglob("*.h5")
        if any(f"A2026{doy}" in path.name for doy in DAYS)
        and any(f"2026_10_{day}" in path.as_posix() for day in ("17", "18", "19", "20"))
    )
    geo_by_name = {path.name: path for path in geo_root.rglob("*.nc")}
    l1b_files = list(l1b_root.rglob("*.nc"))
    if len(a1_files) != 16:
        raise RuntimeError(f"expected 16 A1 files for Oct 17-20, found {len(a1_files)}")

    alignment_rows = []
    reproduced_pair_counts = []
    output_rows = []
    total_v7_cells = 0
    total_tail_cells = 0
    total_tail_by_threshold = {1.0: 0, 10.0: 0, 100.0: 0}

    for a1_path in a1_files:
        with h5py.File(a1_path, "r") as a1:
            geo_names = decode_names(a1.attrs.get("InputPointer_DNB", b""))
            l2g_names = decode_names(a1.attrs.get("InputPointer_L2G_DNB", b""))
            ptdn_names = decode_names(a1.attrs.get("InputPointer_L2G_PNTR", b""))
            validate_pointer_alignment(geo_names, l2g_names, ptdn_names)
            granule = a1[f"{BASE}Granule"][:]
            a1_rad = a1[f"{BASE}DNB_At_Sensor_Radiance"][:]
            lat_edges = a1[f"{BASE}lat"][:]
            lon_edges = a1[f"{BASE}lon"][:]
            fill = float(
                np.asarray(
                    a1[f"{BASE}DNB_At_Sensor_Radiance"].attrs["_FillValue"]
                ).ravel()[0]
            )

        alignment_rows.append(
            {
                "a1_file": a1_path.name,
                "geo_pointer_count": len(geo_names),
                "l2g_pointer_count": len(l2g_names),
                "ptdn_pointer_count": len(ptdn_names),
                "index_alignment": "PASS",
            }
        )

        lat_step = float(np.median(np.abs(np.diff(lat_edges))))
        lon_step = float(np.median(np.abs(np.diff(lon_edges))))
        lat_axis = lat_edges - lat_step / 2.0
        lon_axis = lon_edges + lon_step / 2.0
        tile_south = float(lat_edges[-1] - lat_step)
        tile_north = float(lat_edges[0])
        tile_west = float(lon_edges[0])
        tile_east = float(lon_edges[-1] + lon_step)
        ncols = len(lon_axis)

        # The target is the A1 cell centre. Source-pixel centres are allowed
        # one extra grid cell beyond the Syria-cell bounding rectangle.
        syria_mask = shapely.contains_xy(syria, lon_axis[None, :], lat_axis[:, None])
        syria_rows, syria_cols = np.where(syria_mask)
        if not len(syria_rows):
            raise RuntimeError(f"no Syria cells in {a1_path.name}")
        min_row = max(0, int(syria_rows.min()) - 2)
        max_row = min(len(lat_axis) - 1, int(syria_rows.max()) + 2)
        min_col = max(0, int(syria_cols.min()) - 2)
        max_col = min(len(lon_axis) - 1, int(syria_cols.max()) + 2)

        for pointer_index, (geo_name, l2g_name, ptdn_name) in enumerate(
            zip(geo_names, l2g_names, ptdn_names)
        ):
            if geo_name not in selected_names:
                continue
            target_rows, target_cols = np.where(
                (granule == pointer_index) & np.isfinite(a1_rad) & (a1_rad != fill)
            )
            if not shapely.contains_xy(
                syria, lon_axis[target_cols], lat_axis[target_rows]
            ).any():
                continue
            if geo_name not in geo_by_name:
                raise FileNotFoundError(f"missing local geolocation swath: {geo_name}")
            l1b_path = pair_l1b(geo_name, l1b_files)

            with (
                h5py.File(geo_by_name[geo_name], "r") as geo,
                h5py.File(l1b_path, "r") as l1b,
            ):
                lat = geo["geolocation_data/latitude"][:]
                lon = geo["geolocation_data/longitude"][:]
                raw = l1b["observation_data/DNB_observations"][:]
                qa = l1b["observation_data/DNB_quality_flags"][:]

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
            local_rows, local_cols = np.where(finite)
            # Preserve the source geolocation dtype for grid binning so
            # this reproduces V7's float32 edge decisions exactly.
            ys = lat[finite]
            xs = lon[finite]
            raw_values = raw[finite].astype(np.float64) * 1e9
            flags = qa[finite]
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
            raw_values = raw_values[in_grid]
            flags = flags[in_grid]
            grid_rows = grid_rows[in_grid]
            grid_cols = grid_cols[in_grid]
            cell_ids = grid_rows.astype(np.int64) * ncols + grid_cols

            # Candidate pixels for the post-hoc neighbourhood match include
            # a two-cell buffer and L1B QA0, but are not used to select V7 cells.
            expanded_valid = (
                (grid_rows >= min_row)
                & (grid_rows <= max_row)
                & (grid_cols >= min_col)
                & (grid_cols <= max_col)
                & np.isfinite(raw_values)
                & (raw_values >= 0)
                & (flags == 0)
            )
            expanded_cell_ids = cell_ids[expanded_valid]
            expanded_raw_values = raw_values[expanded_valid]
            expanded_ys = ys[expanded_valid]
            expanded_xs = xs[expanded_valid]
            expanded_local_rows = local_rows[expanded_valid]
            expanded_local_cols = local_cols[expanded_valid]

            # Reproduce V7's exact per-cell nearest-centre filter: the
            # A1 Granule value must point to this input-pointer index.
            in_syria_cell = (
                shapely.contains_xy(syria, lon_axis[grid_cols], lat_axis[grid_rows])
                & (granule[grid_rows, grid_cols] == pointer_index)
                & np.isfinite(raw_values)
                & (raw_values >= 0)
                & np.isfinite(a1_rad[grid_rows, grid_cols])
                & (a1_rad[grid_rows, grid_cols] != fill)
            )
            v7_ids = cell_ids[in_syria_cell]
            v7_raw = raw_values[in_syria_cell]
            v7_y = ys[in_syria_cell]
            v7_x = xs[in_syria_cell]
            v7_rows = grid_rows[in_syria_cell]
            v7_cols = grid_cols[in_syria_cell]
            if not len(v7_ids):
                continue
            dlat = v7_y - lat_axis[v7_rows]
            dlon = (v7_x - lon_axis[v7_cols]) * np.cos(np.deg2rad(v7_y))
            distance2 = dlat * dlat + dlon * dlon
            order = np.lexsort((distance2, v7_ids))
            sorted_ids = v7_ids[order]
            first = np.r_[True, sorted_ids[1:] != sorted_ids[:-1]]
            chosen = order[first]
            reproduced_pair_counts.append(
                {
                    "a1_file": a1_path.name,
                    "geo_file": geo_name,
                    "input_pointer_index": pointer_index,
                    "unique_a1_cells": int(len(chosen)),
                }
            )
            chosen_ids = v7_ids[chosen]
            target_rows = (chosen_ids // ncols).astype(np.int32)
            target_cols = (chosen_ids % ncols).astype(np.int32)
            target_a1 = a1_rad[target_rows, target_cols].astype(np.float64)
            nearest_raw = v7_raw[chosen]
            nearest_error = np.abs(target_a1 - nearest_raw)
            total_v7_cells += len(chosen)
            tail = np.flatnonzero(nearest_error > TAIL_THRESHOLD)
            total_tail_cells += len(tail)
            for threshold in total_tail_by_threshold:
                total_tail_by_threshold[threshold] += int(
                    np.count_nonzero(nearest_error > threshold)
                )
            if not len(tail):
                continue

            # Sort the expanded, QA0 source candidates by the grid cell in
            # which their centres fall. The neighbouring-cell radiance match
            # is diagnostic only; it is not treated as an L2G selection rule.
            expanded_order = np.argsort(expanded_cell_ids, kind="stable")
            expanded_ids = expanded_cell_ids[expanded_order]
            expanded_raw = expanded_raw_values[expanded_order]
            expanded_y = expanded_ys[expanded_order]
            expanded_x = expanded_xs[expanded_order]
            expanded_rows = expanded_local_rows[expanded_order]
            expanded_cols = expanded_local_cols[expanded_order]
            for tail_index in tail:
                row = int(target_rows[tail_index])
                col = int(target_cols[tail_index])
                target_value = float(target_a1[tail_index])
                neighbour_ids = [
                    (row + dr) * ncols + (col + dc)
                    for dr in (-1, 0, 1)
                    for dc in (-1, 0, 1)
                    if 0 <= row + dr < len(lat_axis) and 0 <= col + dc < len(lon_axis)
                ]
                ranges = []
                for neighbour_id in neighbour_ids:
                    left = int(np.searchsorted(expanded_ids, neighbour_id, side="left"))
                    right = int(
                        np.searchsorted(expanded_ids, neighbour_id, side="right")
                    )
                    if right > left:
                        ranges.append(np.arange(left, right, dtype=np.int64))
                candidate_indices = (
                    np.concatenate(ranges) if ranges else np.empty(0, dtype=np.int64)
                )
                match = None
                if len(candidate_indices):
                    candidate_error = np.abs(
                        expanded_raw[candidate_indices] - target_value
                    )
                    candidate_lat = expanded_y[candidate_indices]
                    candidate_lon = expanded_x[candidate_indices]
                    dy = (candidate_lat - lat_axis[row]) * 111320.0
                    dx = (
                        (candidate_lon - lon_axis[col])
                        * 111320.0
                        * np.cos(np.deg2rad(lat_axis[row]))
                    )
                    candidate_distance = np.hypot(dx, dy)
                    eligible = np.flatnonzero(
                        (candidate_error <= MATCH_TOLERANCE)
                        & (candidate_distance <= 1000.0)
                    )
                    if len(eligible):
                        best_local = eligible[np.argmin(candidate_distance[eligible])]
                        best_index = int(candidate_indices[best_local])
                        source_row = int(expanded_rows[best_index])
                        source_col = int(expanded_cols[best_index])
                        source_grid_row = int(
                            np.floor((tile_north - expanded_y[best_index]) / lat_step)
                        )
                        source_grid_col = int(
                            np.floor((expanded_x[best_index] - tile_west) / lon_step)
                        )
                        match = {
                            "found": True,
                            "raw_row": source_row,
                            "raw_col": source_col,
                            "source_center_cell_row": source_grid_row,
                            "source_center_cell_col": source_grid_col,
                            "cell_row_offset": source_grid_row - row,
                            "cell_col_offset": source_grid_col - col,
                            "abs_error": float(candidate_error[best_local]),
                            "distance_m": float(candidate_distance[best_local]),
                        }

                output_rows.append(
                    {
                        "a1_file": a1_path.name,
                        "geo_file": geo_name,
                        "l1b_file": l1b_path.name,
                        "l2g_dnb_input": l2g_name,
                        "l2g_pointer_input": ptdn_name,
                        "granule_index": pointer_index,
                        "a1_row": row,
                        "a1_col": col,
                        "a1_radiance": target_value,
                        "nearest_center_l1b_radiance": float(nearest_raw[tail_index]),
                        "nearest_abs_error": float(nearest_error[tail_index]),
                        "neighbor_match_found": bool(match),
                        "neighbor_match_raw_row": match["raw_row"] if match else None,
                        "neighbor_match_raw_col": match["raw_col"] if match else None,
                        "neighbor_source_center_cell_row": (
                            match["source_center_cell_row"] if match else None
                        ),
                        "neighbor_source_center_cell_col": (
                            match["source_center_cell_col"] if match else None
                        ),
                        "neighbor_cell_row_offset": (
                            match["cell_row_offset"] if match else None
                        ),
                        "neighbor_cell_col_offset": (
                            match["cell_col_offset"] if match else None
                        ),
                        "neighbor_match_abs_error": match["abs_error"]
                        if match
                        else None,
                        "neighbor_match_distance_m": match["distance_m"]
                        if match
                        else None,
                        "candidate_count_3x3": int(len(candidate_indices)),
                    }
                )

    expected_v7_cells = int(v7_reference["unique_a1_grid_cells_compared"])
    expected_gt1 = round(
        v7_reference["overall_nearest_pixel_metrics"]["share_abs_error_gt_1"]
        * expected_v7_cells
    )
    expected_pairs = {
        (row["a1_file"], row["geo_file"], row["input_pointer_index"]): row[
            "unique_a1_cells"
        ]
        for row in v7_reference["per_a1_swath_use"]
    }
    actual_pairs = {
        (row["a1_file"], row["geo_file"], row["input_pointer_index"]): row[
            "unique_a1_cells"
        ]
        for row in reproduced_pair_counts
    }
    pair_mismatches = [
        {
            "key": key,
            "expected": expected_pairs.get(key),
            "actual": actual_pairs.get(key),
        }
        for key in sorted(set(expected_pairs) | set(actual_pairs))
        if expected_pairs.get(key) != actual_pairs.get(key)
    ]
    if total_v7_cells != expected_v7_cells:
        print(json.dumps({"pair_count_mismatches": pair_mismatches}, indent=2))
        raise RuntimeError(
            f"V7 cell-count reproduction failed: {total_v7_cells} != {expected_v7_cells}"
        )
    if total_tail_cells != expected_gt1 or len(output_rows) != total_tail_cells:
        raise RuntimeError(
            f"V7 residual-tail reproduction failed: {total_tail_cells} != {expected_gt1}"
        )
    summaries = {
        str(threshold): summarize(output_rows, str(threshold))
        for threshold in (1.0, 10.0, 100.0)
    }
    matched = [row for row in output_rows if row["neighbor_match_found"]]
    payload = {
        "period": "2026-10-17_to_2026-10-20",
        "status": "COMPLETED_DIAGNOSTIC",
        "a1_files": len(a1_files),
        "pointer_alignment": {
            "files_checked": len(alignment_rows),
            "all_geo_l2g_ptdn_lists_same_length_and_time_order": True,
            "rows": alignment_rows,
        },
        "v7_reproduction": {
            "unique_syria_cells_compared": total_v7_cells,
            "nearest_center_residual_gt_1_count": total_tail_cells,
            "nearest_center_residual_gt_10_count": total_tail_by_threshold[10.0],
            "nearest_center_residual_gt_100_count": total_tail_by_threshold[100.0],
        },
        "candidate_match_method": (
            "For each V7 within-cell nearest-centre residual >1 nW/(cm^2 sr), "
            "search QA0 L1B pixels from the same source swath whose geolocation "
            "centres fall in the 3x3 A1-cell neighbourhood. A match is a post-hoc "
            "radiance agreement <=1e-4 nW/(cm^2 sr) within 1000 m of the target "
            "A1 cell centre. This is not the L2G pointer selection rule."
        ),
        "tail_summaries": summaries,
        "all_gt1_neighbor_match_count": len(matched),
        "all_gt1_neighbor_match_share": len(matched) / len(output_rows),
        "unmatched_gt1_count": len(output_rows) - len(matched),
        "limitations": [
            "The public LAADS archive endpoints tested did not expose the NPP_PTDN or NPP_DNBN intermediate files.",
            "The A1 Granule index identifies the selected L2G input granule; it does not expose the within-swath pixel index.",
            "A nearby matching L1B radiance is evidence of source-value lineage, not proof that this exact pixel was selected by L2G.",
            "The 3x3-neighbourhood radiance match is post-hoc and must not be used as an operational selection rule or calibration correction.",
        ],
        "rows": output_rows,
    }
    OUT_JSON.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with OUT_CSV.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output_rows[0]))
        writer.writeheader()
        writer.writerows(output_rows)

    lines = [
        "# L1B neighbour-pixel radiance-match forensics — 17–20 October 2026",
        "",
        "**Status: COMPLETED_DIAGNOSTIC — not an L2G selection reconstruction**",
        "",
        f"- A1 files checked: {len(a1_files)}.",
        f"- GEO/L2G/PTDN pointer-list alignment: {len(alignment_rows)}/{len(a1_files)} PASS.",
        f"- V7 unique Syria cells reproduced: {total_v7_cells:,}.",
        f"- V7 nearest-centre residuals >1: {total_tail_cells:,}.",
        f"- Neighbourhood matches >1: {len(matched):,}/{len(output_rows):,} ({len(matched) / len(output_rows):.3%}).",
        "",
        "| V7 residual threshold | Cells | Neighbour radiance matches | Match share | Same centre cell | Adjacent centre cell |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for threshold in (1.0, 10.0, 100.0):
        item = summaries[str(threshold)]
        lines.append(
            f"| >{threshold:g} | {item['n']:,} | {item['neighbor_radiance_matches']:,} | "
            f"{item['neighbor_match_share']:.3%} | {item['same_center_cell_matches']:,} | "
            f"{item['adjacent_center_cell_matches']:,} |"
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "A radiance match in a neighbouring cell supports a spatial-support or pixel-footprint explanation for some V7 residuals. It does not prove that the matched L1B pixel is the one selected by the L2G gridding algorithm. The official Black Marble guide describes selection using quality, cloud contamination, and off-nadir geometry; the exact per-pixel source index remains in the NPP_PTDN intermediate pointer product, which was not available through the public LAADS paths tested.",
        "",
        "No radiance correction, platform correction, or production-data modification is applied.",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": payload["status"],
                "a1_files": len(a1_files),
                "pointer_alignment": len(alignment_rows),
                "v7_cells": total_v7_cells,
                "gt1_cells": total_tail_cells,
                "gt1_matches": len(matched),
                "gt1_match_share": len(matched) / len(output_rows),
                "gt10_cells": total_tail_by_threshold[10.0],
                "gt100_cells": total_tail_by_threshold[100.0],
                "json": str(OUT_JSON.relative_to(ROOT)),
                "csv": str(OUT_CSV.relative_to(ROOT)),
                "markdown": str(OUT_MD.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
