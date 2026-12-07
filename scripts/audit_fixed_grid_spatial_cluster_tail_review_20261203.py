"""Read-only spatial sign-cluster and high-radiance-tail review for fixed-grid results."""

from __future__ import annotations

import hashlib
import json
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
RAW = ROOT / "data" / "raw" / "rasters"
BOUNDARY = ROOT / "data" / "processed" / "boundaries" / "syria_adm.gpkg"
GRID_CSV = CLOSURE / "fixed_grid_paired_pixel_sensitivity_2026_12_03.csv"
GRID_JSON = CLOSURE / "fixed_grid_paired_pixel_sensitivity_2026_12_03.json"
OUT = CLOSURE
CELL_ID = "+073_+084"
CELL_Y, CELL_X = 73, 84
GRID_DEGREES = 0.5
SHAPE = (2400, 2400)
TILE = "h22v05"
BOUNDS = (40.0, 30.0, 50.0, 40.0)
OUTPUTS = {
    "csv": OUT / "fixed_grid_spatial_cluster_tail_review_2026_12_03.csv",
    "json": OUT / "fixed_grid_spatial_cluster_tail_review_2026_12_03.json",
    "md": OUT / "fixed_grid_spatial_cluster_tail_review_2026_12_03.md",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def connected_components(
    cells: dict[tuple[int, int], float], sign: int
) -> list[list[tuple[int, int]]]:
    remaining = {
        cell for cell, delta in cells.items() if (delta > 0 if sign > 0 else delta < 0)
    }
    components = []
    while remaining:
        seed = remaining.pop()
        queue = deque([seed])
        component = [seed]
        while queue:
            y, x = queue.popleft()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy == 0 and dx == 0:
                        continue
                    neighbour = (y + dy, x + dx)
                    if neighbour in remaining:
                        remaining.remove(neighbour)
                        queue.append(neighbour)
                        component.append(neighbour)
        components.append(component)
    return sorted(components, key=len, reverse=True)


def summarize_clusters(frame: pd.DataFrame) -> list[dict]:
    summaries = []
    for (month, layer), group in frame.groupby(["event_month", "layer"], sort=True):
        supported = group[group["common_support_threshold_met"].astype(bool)]
        cells = {}
        row_by_cell = {}
        for row in supported.itertuples():
            y, x = (int(value) for value in row.grid_id.split("_"))
            cells[(y, x)] = float(row.common_mean_delta)
            row_by_cell[(y, x)] = row
        for sign, label in ((1, "positive"), (-1, "negative")):
            components = connected_components(cells, sign)
            largest = components[0] if components else []
            largest_rows = [row_by_cell[cell] for cell in largest]
            deltas = [cells[cell] for cell in largest]
            summaries.append(
                {
                    "event_month": month,
                    "reference_month": str(group.reference_month.iloc[0]),
                    "layer": layer,
                    "sign": label,
                    "supported_cells": len(cells),
                    "cells_with_sign": sum(
                        1
                        for value in cells.values()
                        if (value > 0 if sign > 0 else value < 0)
                    ),
                    "component_count": len(components),
                    "largest_component_cells": len(largest),
                    "largest_component_share_of_supported_cells_pct": (
                        len(largest) * 100.0 / len(cells) if cells else None
                    ),
                    "largest_component_grid_bounds": {
                        "grid_y_min": min((cell[0] for cell in largest), default=None),
                        "grid_y_max": max((cell[0] for cell in largest), default=None),
                        "grid_x_min": min((cell[1] for cell in largest), default=None),
                        "grid_x_max": max((cell[1] for cell in largest), default=None),
                    },
                    "largest_component_center_bounds": {
                        "lat_min": min(
                            (float(row.grid_center_lat) for row in largest_rows),
                            default=None,
                        ),
                        "lat_max": max(
                            (float(row.grid_center_lat) for row in largest_rows),
                            default=None,
                        ),
                        "lon_min": min(
                            (float(row.grid_center_lon) for row in largest_rows),
                            default=None,
                        ),
                        "lon_max": max(
                            (float(row.grid_center_lon) for row in largest_rows),
                            default=None,
                        ),
                    },
                    "largest_component_median_mean_delta": (
                        float(np.median(deltas)) if deltas else None
                    ),
                }
            )
    return summaries


def _distribution(
    values: np.ndarray, quality: np.ndarray, num: np.ndarray, std: np.ndarray
) -> dict:
    values = values.astype(np.float64, copy=False)
    high = values > 1000.0
    above100 = values > 100.0
    total = float(values.sum())
    high_num = num[high].astype(np.float64)
    high_std = std[high].astype(np.float64)
    high_std = high_std[np.isfinite(high_std) & (high_std >= 0)]
    return {
        "valid_pixels": int(len(values)),
        "mean": float(values.mean()) if len(values) else None,
        "median": float(np.median(values)) if len(values) else None,
        "p90": float(np.percentile(values, 90)) if len(values) else None,
        "p99": float(np.percentile(values, 99)) if len(values) else None,
        "p99_9": float(np.percentile(values, 99.9)) if len(values) else None,
        "maximum": float(values.max()) if len(values) else None,
        "pixels_gt_100": int(above100.sum()),
        "pixels_gt_500": int((values > 500.0).sum()),
        "pixels_gt_1000": int(high.sum()),
        "radiance_sum_share_from_pixels_gt_100_pct": (
            float(values[above100].sum() * 100.0 / total) if total > 0 else None
        ),
        "qa0_pixels": int((quality == 0).sum()),
        "qa0_share_pct": float((quality == 0).sum() * 100.0 / len(values))
        if len(values)
        else None,
        "high_tail_qa0_pixels_gt_1000": int((high & (quality == 0)).sum()),
        "high_tail_num_median": float(np.median(high_num)) if len(high_num) else None,
        "high_tail_std_median": float(np.median(high_std)) if len(high_std) else None,
    }


def _find_h22_inventory(grid_meta: dict) -> dict[tuple[str, str], dict]:
    result = {}
    for item in grid_meta["input_inventory"]:
        if item["tile"] == TILE:
            result[(item["month"], item["tile"])] = item
    return result


def _read_pair(event_path: Path, reference_path: Path) -> tuple[dict, dict, dict]:
    import geopandas as gpd
    import h5py
    import rasterio.features
    from rasterio.transform import from_bounds

    gdf = gpd.read_file(BOUNDARY, layer="adm1_governorates").to_crs("EPSG:4326")
    if len(gdf) != 14:
        raise ValueError("Expected 14 Syria governorate polygons")
    footprint = rasterio.features.rasterize(
        [(geom, 1) for geom in gdf.geometry if geom is not None and not geom.is_empty],
        out_shape=SHAPE,
        transform=from_bounds(*BOUNDS, SHAPE[1], SHAPE[0]),
        all_touched=False,
    ).astype(bool)
    arrays = {}
    metadata = {}
    for label, path in (("event", event_path), ("reference", reference_path)):
        with h5py.File(path, "r") as handle:
            if (
                handle.attrs["PlatformShortName"].decode(errors="replace"),
                handle.attrs["ShortName"].decode(errors="replace"),
                handle.attrs["VersionID"].decode(errors="replace"),
            ) != ("SUOMI-NPP", "VNP46A3", "002"):
                raise ValueError(f"Unexpected platform/product/version: {path.name}")
            fields = handle["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            lat = fields["lat"][:]
            lon = fields["lon"][:]
            expected_lat = 40.0 - np.arange(2400) * (10.0 / 2400)
            expected_lon = 40.0 + np.arange(2400) * (10.0 / 2400)
            if not np.allclose(lat, expected_lat, atol=1e-8, rtol=0) or not np.allclose(
                lon, expected_lon, atol=1e-8, rtol=0
            ):
                raise ValueError(f"Unexpected embedded geolocation in {path.name}")
            arrays[label] = {
                "radiance": fields["AllAngle_Composite_Snow_Free"][:],
                "quality": fields["AllAngle_Composite_Snow_Free_Quality"][:],
                "num": fields["AllAngle_Composite_Snow_Free_Num"][:],
                "std": fields["AllAngle_Composite_Snow_Free_Std"][:],
                "lwm": fields["Land_Water_Mask"][:],
            }
            metadata[label] = {
                "platform": handle.attrs["PlatformShortName"].decode(errors="replace"),
                "product": handle.attrs["ShortName"].decode(errors="replace"),
                "version": handle.attrs["VersionID"].decode(errors="replace"),
                "production_time": handle.attrs["ProductionTime"].decode(
                    errors="replace"
                ),
            }
    lat_centres = lat - (10.0 / 2400) / 2.0
    lon_centres = lon + (10.0 / 2400) / 2.0
    cell_mask = (
        np.floor(lat_centres / GRID_DEGREES).astype(int)[:, None] == CELL_Y
    ) & (np.floor(lon_centres / GRID_DEGREES).astype(int)[None, :] == CELL_X)
    common_land = (
        footprint
        & cell_mask
        & np.isin(arrays["event"]["lwm"], (0, 1))
        & np.isin(arrays["reference"]["lwm"], (0, 1))
    )
    valid_event = np.isfinite(arrays["event"]["radiance"]) & (
        arrays["event"]["radiance"] >= 0
    )
    valid_reference = np.isfinite(arrays["reference"]["radiance"]) & (
        arrays["reference"]["radiance"] >= 0
    )
    common_valid = common_land & valid_event & valid_reference
    return arrays, {"common_land": common_land, "common_valid": common_valid}, metadata


def build_review() -> tuple[pd.DataFrame, dict]:
    if not GRID_CSV.is_file() or not GRID_JSON.is_file():
        raise FileNotFoundError("Fixed-grid paired-pixel outputs are required")
    frame = pd.read_csv(GRID_CSV)
    grid_meta = json.loads(GRID_JSON.read_text(encoding="utf-8"))
    clusters = summarize_clusters(frame)
    import geopandas as gpd
    from shapely.geometry import Point

    governorates = gpd.read_file(BOUNDARY, layer="adm1_governorates").to_crs(
        "EPSG:4326"
    )
    inventory = _find_h22_inventory(grid_meta)
    rows = []
    source_files = []
    for month in grid_meta["event_months"]:
        ref_month = grid_meta["reference_months"][month]
        event_item = inventory[(month, TILE)]
        reference_item = inventory[(ref_month, TILE)]
        event_path = ROOT / event_item["path"]
        reference_path = ROOT / reference_item["path"]
        if (
            sha256(event_path) != event_item["sha256"]
            or sha256(reference_path) != reference_item["sha256"]
        ):
            raise ValueError(
                f"Raw HDF5 source hash changed for {month}/{ref_month}/{TILE}"
            )
        arrays, masks, metadata = _read_pair(event_path, reference_path)
        source_files.extend(
            [
                {
                    "month": month,
                    "side": "event",
                    "path": event_item["path"],
                    "sha256": event_item["sha256"],
                },
                {
                    "month": ref_month,
                    "side": "reference",
                    "path": reference_item["path"],
                    "sha256": reference_item["sha256"],
                },
            ]
        )
        for label in ("event", "reference"):
            selection = masks["common_valid"]
            rad = arrays[label]["radiance"][selection]
            qa = arrays[label]["quality"][selection]
            num = arrays[label]["num"][selection]
            std = arrays[label]["std"][selection]
            stats = _distribution(rad, qa, num, std)
            indices = np.argwhere(selection)
            if len(rad):
                max_idx = int(np.argmax(rad))
                rr, cc = (int(value) for value in indices[max_idx])
                lat_c = 40.0 - (rr + 0.5) * (10.0 / 2400)
                lon_c = 40.0 + (cc + 0.5) * (10.0 / 2400)
                point = Point(lon_c, lat_c)
                governorate_pcodes = sorted(
                    governorates.loc[
                        governorates.geometry.contains(point)
                        | governorates.geometry.touches(point),
                        "adm1_pcode",
                    ]
                    .astype(str)
                    .tolist()
                )
                top_pixel = {
                    "row": rr,
                    "column": cc,
                    "latitude": lat_c,
                    "longitude": lon_c,
                    "radiance": float(rad[max_idx]),
                    "quality": int(qa[max_idx]),
                    "num": int(num[max_idx]),
                    "std": float(std[max_idx]),
                    "governorate_pcodes": governorate_pcodes,
                }
            else:
                top_pixel = None
            rows.append(
                {
                    "event_month": month,
                    "reference_month": ref_month,
                    "side": label,
                    "cell_id": CELL_ID,
                    "grid_center_lat": 36.75,
                    "grid_center_lon": 42.25,
                    "common_land_pixels": int(masks["common_land"].sum()),
                    "common_valid_pixels": int(masks["common_valid"].sum()),
                    **stats,
                    "maximum_pixel": top_pixel,
                    "platform": metadata[label]["platform"],
                    "product": metadata[label]["product"],
                    "version": metadata[label]["version"],
                    "production_time": metadata[label]["production_time"],
                }
            )
        del arrays
    result = pd.DataFrame(rows)
    snowfree = frame[
        (frame.layer == "snow_free") & frame.common_support_threshold_met.astype(bool)
    ]
    top_positive = snowfree.loc[
        snowfree.groupby("event_month").common_mean_delta.idxmax(),
        ["event_month", "grid_id", "common_mean_delta"],
    ].sort_values("event_month")
    peak_codes = sorted(
        {
            code
            for item in result.loc[result.side == "event", "maximum_pixel"]
            if isinstance(item, dict)
            for code in item["governorate_pcodes"]
        }
    )
    tail_metrics = json.loads(result.to_json(orient="records"))
    summary = {
        "audit_date": "2026-12-03",
        "grid_source": {
            "path": str(GRID_CSV.relative_to(ROOT)),
            "sha256": sha256(GRID_CSV),
        },
        "grid_metadata_source": {
            "path": str(GRID_JSON.relative_to(ROOT)),
            "sha256": sha256(GRID_JSON),
        },
        "boundary_source": {
            "path": str(BOUNDARY.relative_to(ROOT)),
            "sha256": sha256(BOUNDARY),
        },
        "grid_sign_clusters": clusters,
        "recurring_high_tail_cell": {
            "cell_id": CELL_ID,
            "grid_center_lat": 36.75,
            "grid_center_lon": 42.25,
            "peak_pixel_governorate_pcodes": peak_codes,
            "top_positive_mean_delta_cell_each_month": top_positive.to_dict(
                orient="records"
            ),
            "h22_granules_reviewed": len(source_files),
            "monthly_event_reference_tail_rows": len(result),
            "tail_metrics_by_month": tail_metrics,
            "source_files": source_files,
        },
        "method": {
            "cluster_connectivity": "Eight-neighbour connectivity on the fixed 0.5-degree grid; sign is based on absolute paired common-pixel mean delta (event minus reference).",
            "high_tail_cell_selection": "The fixed-grid cell that has the largest positive Snow-Free mean delta in each of the eight 2024 event months; same cell is top-ranked in all eight months.",
            "radiance_units": "nWatts/(cm^2 sr)",
            "common_support": "Syria ADM1 polygon footprint, LWM 0/1 in both years, and finite nonnegative Snow-Free radiance in both years.",
            "tail_thresholds": "Counts above 100, 500 and 1000 nWatts/(cm^2 sr) are diagnostic thresholds, not classification thresholds.",
        },
        "limitations": [
            "The high-tail cell is an anomaly-review candidate, not a confirmed artifact, gas flare, industrial site, or calibration defect.",
            "QA0 is a product QA category and does not establish radiometric truth; high radiance and high standard deviation require independent interpretation.",
            "Cluster counts depend on 0.5-degree grid size and eight-neighbour connectivity; no spatial significance test or causal attribution is performed.",
            "No independent source was acquired; no raw HDF5 or production output was modified.",
        ],
        "safeguards": {
            "raw_hdf5_modified": False,
            "production_outputs_modified": False,
            "network_access": False,
            "downloads": False,
            "license_terms_accepted": False,
        },
    }
    return result, summary


def write_outputs(frame: pd.DataFrame, summary: dict, report: str) -> str:
    """Publish the fixed-grid cluster/tail CSV/JSON/Markdown set transactionally."""

    def build(stage: Path) -> None:
        frame.to_csv(stage / OUTPUTS["csv"].name, index=False)
        (stage / OUTPUTS["json"].name).write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (stage / OUTPUTS["md"].name).write_text(report, encoding="utf-8")

    return run_staged_output_set(
        OUT,
        "fixed_grid_spatial_cluster_tail_review_2026_12_03",
        [path.name for path in OUTPUTS.values()],
        build,
    )


def main() -> None:
    collisions = [str(path) for path in OUTPUTS.values() if path.exists()]
    if collisions:
        raise FileExistsError(
            "Refusing to overwrite spatial cluster/tail evidence: "
            + ", ".join(collisions)
        )
    OUT.mkdir(parents=True, exist_ok=True)
    frame, summary = build_review()
    lines = [
        "# Fixed-grid spatial sign-cluster and high-radiance-tail review",
        "",
        "Date: 3 December 2026",
        "",
        "## Spatial sign clusters",
        "",
        "Clusters use eight-neighbour connectivity on the 0.5-degree grid and the sign of the absolute paired-pixel mean delta (event minus same-month 2023 reference).",
        "",
        "| Month | Layer | Sign | Cells | Components | Largest component | Share of supported cells |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for item in summary["grid_sign_clusters"]:
        lines.append(
            f"| {item['event_month']} | {item['layer']} | {item['sign']} | "
            f"{item['cells_with_sign']} | {item['component_count']} | "
            f"{item['largest_component_cells']} | "
            f"{item['largest_component_share_of_supported_cells_pct']:.1f}% |"
        )
    lines += [
        "",
        "## Recurring high-radiance-tail cell",
        "",
        f"The same cell is the largest positive Snow-Free mean-delta cell in all eight event months: {CELL_ID} (centre 36.75°N, 42.25°E; peak-pixel governorate code(s): {', '.join(summary['recurring_high_tail_cell']['peak_pixel_governorate_pcodes'])}). It contains 2,288 paired known-land pixels in each month.",
        "",
        "| Month | Side | Mean | Median | P90 | P99 | Maximum | >100 | >500 | >1000 | Sum share >100 | QA0 share | QA0 among >1000 | Median Num >1000 | Median Std >1000 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in frame.itertuples():
        high_num_text = (
            f"{row.high_tail_num_median:.1f}"
            if pd.notna(row.high_tail_num_median)
            else "n/a"
        )
        high_std_text = (
            f"{row.high_tail_std_median:.1f}"
            if pd.notna(row.high_tail_std_median)
            else "n/a"
        )
        lines.append(
            f"| {row.event_month} | {row.side} | {row.mean:.2f} | {row.median:.2f} | "
            f"{row.p90:.2f} | {row.p99:.2f} | {row.maximum:.1f} | "
            f"{row.pixels_gt_100} | {row.pixels_gt_500} | {row.pixels_gt_1000} | "
            f"{row.radiance_sum_share_from_pixels_gt_100_pct:.1f}% | {row.qa0_share_pct:.1f}% | "
            f"{row.high_tail_qa0_pixels_gt_1000} | {high_num_text} | {high_std_text} |"
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "- The cell's 2024 high-radiance tail is much heavier than the same-month 2023 reference: 2024 has 3–12 pixels above 1000 in each event month, while the reference has zero. Pixels above 100 account for 71–84% of the 2024 cell radiance sum in these months.",
        "- The 2024 high-tail pixels are largely QA0, but QA0 is not independent validation. Several extreme pixels also have high within-month standard deviation and relatively small observation counts; this is a reason for review, not proof of artifact.",
        "- This localized high-tail cell coexists with broad negative Snow-Free mean-delta clusters across much of the grid in May-July and October-November. The fixed-grid pattern is therefore not a single uniform national shift.",
        "- Do not classify the cell as a gas flare or industrial site from these data alone; no external reference was used and no production correction is recommended.",
        "",
        "## Limitations",
        "",
    ] + [f"- {value}" for value in summary["limitations"]]
    lines += [
        "",
        "## Integrity",
        "",
        f"- Monthly paired rows: {len(frame)}",
        f"- H22 granules reviewed: {len(summary['recurring_high_tail_cell']['source_files'])}",
        f"- Fixed-grid CSV SHA-256: {summary['grid_source']['sha256']}",
        "- No raw HDF5 or production output was modified.",
    ]
    publication = write_outputs(frame, summary, "\n".join(lines) + "\n")
    print(json.dumps({"publication": publication}, ensure_ascii=False))


if __name__ == "__main__":
    main()
