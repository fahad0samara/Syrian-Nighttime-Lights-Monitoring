"""Compare geometry-identified L2G source pixels with V7's nearest-centre proxy."""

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
INPUT_JSON = OUT / "A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.json"
V1_JSON = OUT / "A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.json"
OUT_JSON = OUT / "A1_L1B_SELECTED_VS_NEAREST_CENTER_OCT17_20_V1.json"
OUT_CSV = OUT / "A1_L1B_SELECTED_VS_NEAREST_CENTER_OCT17_20_V1.csv"
OUT_MD = OUT / "A1_L1B_SELECTED_VS_NEAREST_CENTER_OCT17_20_V1.md"
BASE = "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/"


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
    v1_by_key: dict[tuple, dict],
) -> list[dict]:
    with h5py.File(a1_index[a1_file], "r") as a1:
        lat_edges = a1[f"{BASE}lat"][:]
        lon_edges = a1[f"{BASE}lon"][:]
        a1_radiance = a1[f"{BASE}DNB_At_Sensor_Radiance"][:]
        a1_sensor_zenith = a1[f"{BASE}Sensor_Zenith"][:]
        a1_sensor_azimuth = a1[f"{BASE}Sensor_Azimuth"][:]
        granule = a1[f"{BASE}Granule"][:]

    lat_step = float(np.median(np.abs(np.diff(lat_edges))))
    lon_step = float(np.median(np.abs(np.diff(lon_edges))))
    tile_north = float(lat_edges[0])
    tile_south = float(lat_edges[-1] - lat_step)
    tile_west = float(lon_edges[0])
    tile_east = float(lon_edges[-1] + lon_step)
    lat_axis = lat_edges - lat_step / 2.0
    lon_axis = lon_edges + lon_step / 2.0

    with (
        h5py.File(geo_index[geo_file], "r") as geo,
        h5py.File(l1b_index[l1b_file], "r") as l1b,
    ):
        lat = geo["geolocation_data/latitude"][:]
        lon = geo["geolocation_data/longitude"][:]
        geo_zenith = geo["geolocation_data/sensor_zenith"][:]
        geo_azimuth = geo["geolocation_data/sensor_azimuth"][:]
        geo_quality = geo["geolocation_data/quality_flag"][:]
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
    # Keep float32 geolocation until after grid-cell assignment, matching V7.
    ys = lat[finite]
    xs = lon[finite]
    raw_values = raw[finite].astype(np.float64) * 1e9
    flags = qa[finite]
    geo_flags = geo_quality[finite]
    sensor_zenith = geo_zenith[finite]
    sensor_azimuth = geo_azimuth[finite]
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
    geo_flags = geo_flags[in_grid]
    sensor_zenith = sensor_zenith[in_grid]
    sensor_azimuth = sensor_azimuth[in_grid]
    grid_rows = grid_rows[in_grid]
    grid_cols = grid_cols[in_grid]

    output = []
    for row in rows:
        a1_row = int(row["a1_row"])
        a1_col = int(row["a1_col"])
        if int(granule[a1_row, a1_col]) != int(row["granule_index"]):
            raise RuntimeError(
                f"Granule mismatch for {a1_file} row={a1_row} col={a1_col}"
            )
        valid = (
            (grid_rows == a1_row)
            & (grid_cols == a1_col)
            & np.isfinite(raw_values)
            & (raw_values >= 0)
            & np.isfinite(a1_radiance[a1_row, a1_col])
            & (a1_radiance[a1_row, a1_col] != -999.9)
        )
        candidates = np.flatnonzero(valid)
        if not len(candidates):
            raise RuntimeError(
                f"V7 nearest-centre candidate missing for {a1_file} {a1_row},{a1_col}"
            )
        dlat = ys[candidates] - lat_axis[a1_row]
        dlon = (xs[candidates] - lon_axis[a1_col]) * np.cos(np.deg2rad(ys[candidates]))
        distance2 = dlat * dlat + dlon * dlon
        nearest_index = int(candidates[np.argmin(distance2)])

        geometry = row["geometry_match_candidate"]
        if not geometry:
            raise RuntimeError(f"geometry fingerprint missing for {a1_file}")
        selected_row = int(geometry["raw_row"])
        selected_col = int(geometry["raw_col"])
        selected_raw = float(raw[selected_row, selected_col]) * 1e9
        selected_qa = int(qa[selected_row, selected_col])
        selected_geo_quality = int(geo_quality[selected_row, selected_col])
        selected_zenith = float(geo_zenith[selected_row, selected_col])
        selected_azimuth = float(geo_azimuth[selected_row, selected_col])
        a1_zenith = float(a1_sensor_zenith[a1_row, a1_col])
        a1_azimuth = float(a1_sensor_azimuth[a1_row, a1_col])
        if (
            abs(selected_zenith - a1_zenith) > 0.5
            or abs(selected_azimuth - a1_azimuth) > 0.5
        ):
            raise RuntimeError(
                f"selected-pixel sensor geometry mismatch for {a1_file} {a1_row},{a1_col}"
            )
        nearest_row = int(local_rows[nearest_index])
        nearest_col = int(local_cols[nearest_index])
        nearest_zenith = float(sensor_zenith[nearest_index])
        nearest_azimuth = float(sensor_azimuth[nearest_index])
        nearest_radiance = float(raw_values[nearest_index])
        nearest_qa = int(flags[nearest_index])
        nearest_geo_quality = int(geo_flags[nearest_index])
        target_radiance = float(a1_radiance[a1_row, a1_col])
        nearest_error = abs(nearest_radiance - target_radiance)
        expected = v1_by_key[(a1_file, a1_row, a1_col)]
        if abs(nearest_error - float(expected["nearest_abs_error"])) > 1e-4:
            raise RuntimeError(
                f"V7 nearest residual does not reproduce for {a1_file} {a1_row},{a1_col}"
            )

        target_lat = float(lat_axis[a1_row])
        target_lon = float(lon_axis[a1_col])
        nearest_distance = float(
            np.hypot(
                (float(ys[nearest_index]) - target_lat) * 111320.0,
                (float(xs[nearest_index]) - target_lon)
                * 111320.0
                * np.cos(np.deg2rad(target_lat)),
            )
        )
        selected_distance = float(geometry["distance_m"])
        selected_grid_row = int(geometry["source_center_cell_row"])
        selected_grid_col = int(geometry["source_center_cell_col"])
        zenith_delta = (selected_zenith - nearest_zenith) * 0.01
        output.append(
            {
                "a1_file": a1_file,
                "geo_file": geo_file,
                "l1b_file": l1b_file,
                "granule_index": int(row["granule_index"]),
                "a1_row": a1_row,
                "a1_col": a1_col,
                "a1_radiance_nw": target_radiance,
                "v7_nearest_raw_row": nearest_row,
                "v7_nearest_raw_col": nearest_col,
                "v7_nearest_radiance_nw": nearest_radiance,
                "v7_nearest_abs_error_nw": nearest_error,
                "v7_nearest_distance_m": nearest_distance,
                "v7_nearest_l1b_qa": nearest_qa,
                "v7_nearest_geo_quality": nearest_geo_quality,
                "v7_nearest_sensor_zenith_raw": nearest_zenith,
                "v7_nearest_sensor_azimuth_raw": nearest_azimuth,
                "geometry_selected_raw_row": selected_row,
                "geometry_selected_raw_col": selected_col,
                "geometry_selected_radiance_nw": selected_raw,
                "geometry_selected_zero_floored_radiance_nw": max(selected_raw, 0.0),
                "geometry_selected_l1b_qa": selected_qa,
                "geometry_selected_geo_quality": selected_geo_quality,
                "geometry_selected_sensor_zenith_raw": selected_zenith,
                "geometry_selected_sensor_azimuth_raw": selected_azimuth,
                "geometry_selected_distance_m": selected_distance,
                "geometry_selected_cell_row_offset": selected_grid_row - a1_row,
                "geometry_selected_cell_col_offset": selected_grid_col - a1_col,
                "selected_minus_nearest_sensor_zenith_deg": zenith_delta,
                "selected_minus_nearest_distance_m": selected_distance
                - nearest_distance,
                "same_raw_pixel": selected_row == nearest_row
                and selected_col == nearest_col,
            }
        )
    return output


def main() -> None:
    source = json.loads(INPUT_JSON.read_text(encoding="utf-8"))
    v1 = json.loads(V1_JSON.read_text(encoding="utf-8"))
    rows = source["rows"]
    v1_by_key = {
        (row["a1_file"], row["a1_row"], row["a1_col"]): row for row in v1["rows"]
    }
    a1_index = index_files(RAW / "upstream_a1_daily")
    geo_index = index_files(RAW / "upstream_geolocation_swaths")
    l1b_index = index_files(RAW / "upstream_l1b_dnb_swaths")
    grouped = {}
    for row in rows:
        key = (row["a1_file"], row["geo_file"], row["l1b_file"])
        grouped.setdefault(key, []).append(row)

    output = []
    for key, group in grouped.items():
        output.extend(
            process_group(*key, group, a1_index, geo_index, l1b_index, v1_by_key)
        )

    zenith = [row["selected_minus_nearest_sensor_zenith_deg"] for row in output]
    distance_delta = [row["selected_minus_nearest_distance_m"] for row in output]
    offsets = Counter(
        f"{row['geometry_selected_cell_row_offset']},"
        f"{row['geometry_selected_cell_col_offset']}"
        for row in output
    )
    summary = {
        "residual_tail_cells": len(output),
        "selected_source_pixel_differs_from_v7_nearest": sum(
            not row["same_raw_pixel"] for row in output
        ),
        "selected_source_same_as_v7_nearest": sum(
            row["same_raw_pixel"] for row in output
        ),
        "selected_source_l1b_qa0": sum(
            row["geometry_selected_l1b_qa"] == 0 for row in output
        ),
        "v7_nearest_l1b_qa0": sum(row["v7_nearest_l1b_qa"] == 0 for row in output),
        "selected_source_negative_radiance": sum(
            row["geometry_selected_radiance_nw"] < 0 for row in output
        ),
        "selected_sensor_zenith_lower_than_v7_nearest": sum(
            value < 0 for value in zenith
        ),
        "selected_sensor_zenith_equal_to_v7_nearest": sum(
            value == 0 for value in zenith
        ),
        "selected_sensor_zenith_higher_than_v7_nearest": sum(
            value > 0 for value in zenith
        ),
        "selected_minus_nearest_sensor_zenith_deg_min_median_max": [
            float(np.min(zenith)),
            float(np.median(zenith)),
            float(np.max(zenith)),
        ],
        "selected_pixel_farther_than_v7_nearest": sum(
            value > 0 for value in distance_delta
        ),
        "selected_pixel_closer_than_v7_nearest": sum(
            value < 0 for value in distance_delta
        ),
        "selected_pixel_equal_distance_to_v7_nearest": sum(
            value == 0 for value in distance_delta
        ),
        "selected_minus_nearest_distance_m_min_median_max": [
            float(np.min(distance_delta)),
            float(np.median(distance_delta)),
            float(np.max(distance_delta)),
        ],
        "selected_source_center_cell_offsets": dict(sorted(offsets.items())),
    }
    payload = {
        "period": "2026-10-17_to_2026-10-20",
        "status": "COMPLETED_SELECTED_VS_NEAREST_DIAGNOSTIC",
        "method": (
            "For each geometry-fingerprinted source pixel, reproduce the V7 "
            "nearest-centre candidate within the same A1 grid cell and compare "
            "source pixel identity, radiance, QA, and sensor geometry."
        ),
        "summary": summary,
        "rows": output,
        "interpretation": [
            "The geometry-fingerprinted pixel is the source candidate whose eight geolocation fields uniquely match the A1 geometry layers.",
            "The V7 nearest-centre pixel is a diagnostic proxy restricted to pixel centres falling inside the A1 cell; it is not the L2G selection rule.",
            "Sensor-zenith differences test whether the selected pixel is systematically more nadir-viewed than the nearest-centre proxy, but cannot alone recover the full cloud/quality selection logic.",
        ],
    }
    OUT_JSON.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with OUT_CSV.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]))
        writer.writeheader()
        writer.writerows(output)
    lines = [
        "# Geometry-identified source pixel versus V7 nearest-centre proxy",
        "",
        f"- Residual-tail cells compared: {len(output):,}.",
        f"- Geometry-selected source differs from V7 nearest-centre pixel: {summary['selected_source_pixel_differs_from_v7_nearest']:,}.",
        f"- Selected view zenith lower/equal/higher: "
        f"{summary['selected_sensor_zenith_lower_than_v7_nearest']}/"
        f"{summary['selected_sensor_zenith_equal_to_v7_nearest']}/"
        f"{summary['selected_sensor_zenith_higher_than_v7_nearest']}.",
        f"- Median selected-minus-nearest view zenith: "
        f"{summary['selected_minus_nearest_sensor_zenith_deg_min_median_max'][1]:.3f} degrees.",
        "",
        "This comparison tests the nearest-centre proxy against the independently identified source pixel. It does not reconstruct the full L2G cloud/quality ranking.",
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
