"""Identify V7 residual-tail source pixels using A1-to-GEO geometry fingerprints.

The eight A1 geometry fields are compared with the corresponding L1B
geolocation fields. This is a source-pixel identity diagnostic, not a claim
that the private NPP_PTDN pointer product or the full L2G algorithm was decoded.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import h5py
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/new_study_2026"
OUT = ROOT / "outputs/new_study_2026"
INPUT_JSON = OUT / "A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.json"
OUT_JSON = OUT / "A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.json"
OUT_CSV = OUT / "A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.csv"
OUT_MD = OUT / "A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.md"
BASE = "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/"
GEOMETRY_FIELDS = {
    "Sensor_Zenith": "sensor_zenith",
    "Sensor_Azimuth": "sensor_azimuth",
    "Solar_Zenith": "solar_zenith",
    "Solar_Azimuth": "solar_azimuth",
    "Lunar_Zenith": "lunar_zenith",
    "Lunar_Azimuth": "lunar_azimuth",
    "Moon_Phase_Angle": "moon_phase_angle",
    "Moon_Illumination_Fraction": "moon_illumination_fraction",
}
GEOMETRY_TOLERANCE_RAW_UNITS = 0.5
RADIANCE_TOLERANCE = 1e-4
MAX_DISTANCE_M = 1000.0


def index_files(root: Path) -> dict[str, Path]:
    return {path.name: path for path in root.rglob("*") if path.is_file()}


def process_group(
    a1_file: str,
    geo_file: str,
    l1b_file: str,
    rows: list[dict],
    a1_index: dict[str, Path],
    geo_index: dict[str, Path],
    l1b_index: dict[str, Path],
) -> list[dict]:
    a1_path = a1_index[a1_file]
    geo_path = geo_index[geo_file]
    l1b_path = l1b_index[l1b_file]

    with h5py.File(a1_path, "r") as a1:
        lat_edges = a1[f"{BASE}lat"][:]
        lon_edges = a1[f"{BASE}lon"][:]
        a1_radiance = a1[f"{BASE}DNB_At_Sensor_Radiance"][:]
        a1_geometry = {field: a1[f"{BASE}{field}"][:] for field in GEOMETRY_FIELDS}
        a1_qf_dnb = a1[f"{BASE}QF_DNB"][:]
        a1_cloud_mask = a1[f"{BASE}QF_Cloud_Mask"][:]

    lat_step = float(np.median(np.abs(np.diff(lat_edges))))
    lon_step = float(np.median(np.abs(np.diff(lon_edges))))
    tile_north = float(lat_edges[0])
    tile_west = float(lon_edges[0])
    lat_axis = lat_edges - lat_step / 2.0
    lon_axis = lon_edges + lon_step / 2.0

    with h5py.File(geo_path, "r") as geo, h5py.File(l1b_path, "r") as l1b:
        lat = geo["geolocation_data/latitude"][:]
        lon = geo["geolocation_data/longitude"][:]
        geo_quality = geo["geolocation_data/quality_flag"][:]
        raw_radiance = (
            l1b["observation_data/DNB_observations"][:].astype(np.float64) * 1e9
        )
        l1b_quality = l1b["observation_data/DNB_quality_flags"][:]
        finite = (
            np.isfinite(lat)
            & np.isfinite(lon)
            & (lat > -90)
            & (lat < 90)
            & (lon > -180)
            & (lon < 180)
            & (l1b_quality == 0)
            & (geo_quality == 0)
            & np.isfinite(raw_radiance)
        )
        local_rows, local_cols = np.where(finite)
        ys = lat[finite]
        xs = lon[finite]
        raw_values = raw_radiance[finite]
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
        grid_rows = grid_rows[in_grid]
        grid_cols = grid_cols[in_grid]

        geo_values = {}
        for a1_field, geo_field in GEOMETRY_FIELDS.items():
            geo_values[a1_field] = geo[f"geolocation_data/{geo_field}"][:][
                local_rows, local_cols
            ]

    output = []
    for row in rows:
        a1_row = int(row["a1_row"])
        a1_col = int(row["a1_col"])
        target_radiance = float(a1_radiance[a1_row, a1_col])
        target_lat = float(lat_axis[a1_row])
        target_lon = float(lon_axis[a1_col])
        target_geometry = {
            field: float(a1_geometry[field][a1_row, a1_col])
            for field in GEOMETRY_FIELDS
        }

        distance = np.hypot(
            (ys.astype(np.float64) - target_lat) * 111320.0,
            (xs.astype(np.float64) - target_lon)
            * 111320.0
            * np.cos(np.deg2rad(target_lat)),
        )
        cell_offset_row = grid_rows - a1_row
        cell_offset_col = grid_cols - a1_col
        nearby = (
            (np.abs(cell_offset_row) <= 1)
            & (np.abs(cell_offset_col) <= 1)
            & (distance <= MAX_DISTANCE_M)
        )
        candidate_indices = np.flatnonzero(nearby)
        if len(candidate_indices):
            geometry_match = np.ones(len(candidate_indices), dtype=bool)
            field_differences = {}
            for field in GEOMETRY_FIELDS:
                differences = np.abs(
                    geo_values[field][candidate_indices] - target_geometry[field]
                )
                field_differences[field] = differences
                geometry_match &= np.isfinite(differences) & (
                    differences <= GEOMETRY_TOLERANCE_RAW_UNITS
                )
            matched_indices = candidate_indices[geometry_match]
        else:
            field_differences = {}
            matched_indices = np.empty(0, dtype=np.int64)

        match_candidates = []
        for candidate in matched_indices:
            raw_value = float(raw_values[candidate])
            clipped_value = max(raw_value, 0.0)
            match_candidates.append(
                {
                    "raw_row": int(local_rows[candidate]),
                    "raw_col": int(local_cols[candidate]),
                    "source_center_cell_row": int(grid_rows[candidate]),
                    "source_center_cell_col": int(grid_cols[candidate]),
                    "cell_row_offset": int(cell_offset_row[candidate]),
                    "cell_col_offset": int(cell_offset_col[candidate]),
                    "distance_m": float(distance[candidate]),
                    "l1b_radiance_nw": raw_value,
                    "l1b_radiance_zero_floored_nw": clipped_value,
                    "raw_radiance_abs_error": abs(raw_value - target_radiance),
                    "zero_floored_radiance_abs_error": abs(
                        clipped_value - target_radiance
                    ),
                    "l1b_qa": 0,
                    "geolocation_quality": 0,
                    "geometry_max_abs_difference_raw_units": max(
                        float(
                            field_differences[field][
                                np.where(candidate_indices == candidate)[0][0]
                            ]
                        )
                        for field in GEOMETRY_FIELDS
                    ),
                }
            )
        match_candidates.sort(key=lambda item: item["distance_m"])
        selected = match_candidates[0] if match_candidates else None
        output.append(
            {
                "a1_file": a1_file,
                "geo_file": geo_file,
                "l1b_file": l1b_file,
                "granule_index": int(row["granule_index"]),
                "a1_row": a1_row,
                "a1_col": a1_col,
                "a1_radiance_nw": target_radiance,
                "a1_qf_dnb": int(a1_qf_dnb[a1_row, a1_col]),
                "a1_qf_cloud_mask": int(a1_cloud_mask[a1_row, a1_col]),
                "geometry_match_count": len(match_candidates),
                "geometry_match_unique": len(match_candidates) == 1,
                "geometry_fields_compared": len(GEOMETRY_FIELDS),
                "geometry_match_candidate": selected,
                "geometry_match_candidates": match_candidates,
            }
        )
    return output


def main() -> None:
    source = json.loads(INPUT_JSON.read_text(encoding="utf-8"))
    rows = source["rows"]
    if len(rows) != 452:
        raise RuntimeError(f"expected 452 V7 residual-tail rows, found {len(rows)}")

    a1_index = index_files(RAW / "upstream_a1_daily")
    geo_index = index_files(RAW / "upstream_geolocation_swaths")
    l1b_index = index_files(RAW / "upstream_l1b_dnb_swaths")
    grouped = {}
    for row in rows:
        key = (row["a1_file"], row["geo_file"], row["l1b_file"])
        grouped.setdefault(key, []).append(row)

    output = []
    for key, group in grouped.items():
        output.extend(process_group(*key, group, a1_index, geo_index, l1b_index))

    geometry_matched = [row for row in output if row["geometry_match_count"] > 0]
    unique = [row for row in output if row["geometry_match_unique"]]
    selected = [
        row["geometry_match_candidate"]
        for row in output
        if row["geometry_match_candidate"] is not None
    ]
    raw_radiance_matches = [
        item
        for item in selected
        if item["raw_radiance_abs_error"] <= RADIANCE_TOLERANCE
    ]
    zero_floor_matches = [
        item
        for item in selected
        if item["zero_floored_radiance_abs_error"] <= RADIANCE_TOLERANCE
    ]
    negative_selected = [item for item in selected if item["l1b_radiance_nw"] < 0]
    offsets = Counter(
        f"{item['cell_row_offset']},{item['cell_col_offset']}" for item in selected
    )
    distances = [item["distance_m"] for item in selected]
    zero_floor_errors = [item["zero_floored_radiance_abs_error"] for item in selected]
    summary = {
        "residual_tail_cells_gt_1": len(output),
        "geometry_match_cells": len(geometry_matched),
        "geometry_match_share": len(geometry_matched) / len(output),
        "unique_geometry_match_cells": len(unique),
        "multiple_geometry_match_cells": sum(
            row["geometry_match_count"] > 1 for row in output
        ),
        "no_geometry_match_cells": sum(
            row["geometry_match_count"] == 0 for row in output
        ),
        "raw_radiance_matches_within_1e-4": len(raw_radiance_matches),
        "zero_floored_radiance_matches_within_1e-4": len(zero_floor_matches),
        "negative_l1b_source_pixels": len(negative_selected),
        "source_center_cell_offset_counts": dict(sorted(offsets.items())),
        "source_distance_m_min_median_max": (
            [
                float(np.min(distances)),
                float(np.median(distances)),
                float(np.max(distances)),
            ]
            if distances
            else None
        ),
        "zero_floored_radiance_error_max": (
            float(np.max(zero_floor_errors)) if zero_floor_errors else None
        ),
    }
    payload = {
        "period": "2026-10-17_to_2026-10-20",
        "status": "COMPLETED_GEOMETRY_FINGERPRINT_DIAGNOSTIC",
        "source_rows": len(rows),
        "geometry_fields": list(GEOMETRY_FIELDS),
        "geometry_tolerance_raw_units": GEOMETRY_TOLERANCE_RAW_UNITS,
        "max_candidate_distance_m": MAX_DISTANCE_M,
        "summary": summary,
        "interpretation": [
            "The A1 geometry fields are compared with the corresponding per-pixel geolocation fields in the exact L1B source swath referenced by the A1 granule pointer.",
            "A unique match across eight geometry fields is strong evidence identifying the L1B source pixel for that A1 cell, independent of radiance matching.",
            "Where the identified L1B radiance is negative but A1 radiance is zero, the pair is consistent with a non-negative output floor. The current User Guide documents valid_min >= 0 but does not explicitly document the internal clipping operation; therefore the floor mechanism remains an inference until confirmed by NASA algorithm documentation or source code.",
            "This does not reconstruct every internal L2G rule or decode the unavailable NPP_PTDN pointer file.",
        ],
        "rows": output,
    }
    OUT_JSON.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    flat_rows = []
    for row in output:
        candidate = row["geometry_match_candidate"] or {}
        flat_rows.append(
            {
                "a1_file": row["a1_file"],
                "geo_file": row["geo_file"],
                "l1b_file": row["l1b_file"],
                "granule_index": row["granule_index"],
                "a1_row": row["a1_row"],
                "a1_col": row["a1_col"],
                "a1_radiance_nw": row["a1_radiance_nw"],
                "a1_qf_dnb": row["a1_qf_dnb"],
                "a1_qf_cloud_mask": row["a1_qf_cloud_mask"],
                "geometry_match_count": row["geometry_match_count"],
                "geometry_match_unique": row["geometry_match_unique"],
                **candidate,
            }
        )
    with OUT_CSV.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(flat_rows[0]))
        writer.writeheader()
        writer.writerows(flat_rows)

    lines = [
        "# A1-to-L1B source-pixel geometry fingerprint — 17–20 October 2026",
        "",
        "**Status: COMPLETED_GEOMETRY_FINGERPRINT_DIAGNOSTIC**",
        "",
        f"- Residual-tail cells (>1 nW/(cm²·sr)): {len(output):,}.",
        f"- Cells with an eight-field geometry match: {len(geometry_matched):,} ({len(geometry_matched) / len(output):.3%}).",
        f"- Unique geometry matches: {len(unique):,}.",
        f"- Raw radiance matches: {len(raw_radiance_matches):,}.",
        f"- Matches after a zero floor on negative L1B radiance: {len(zero_floor_matches):,}.",
        f"- Identified negative L1B source pixels: {len(negative_selected):,}.",
        "",
        "## Interpretation",
        "",
        "The eight geometry layers provide an independent source-pixel fingerprint. A unique match across all eight fields identifies the L1B source pixel much more directly than a nearest-centre spatial match. If its negative radiance corresponds to zero in A1, that supports a non-negative floor, but the floor operation itself is not explicitly described in the current User Guide.",
        "",
        "No production radiance values are modified and no correction factor is applied.",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": payload["status"],
                "summary": summary,
                "json": str(OUT_JSON.relative_to(ROOT)),
                "csv": str(OUT_CSV.relative_to(ROOT)),
                "markdown": str(OUT_MD.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
