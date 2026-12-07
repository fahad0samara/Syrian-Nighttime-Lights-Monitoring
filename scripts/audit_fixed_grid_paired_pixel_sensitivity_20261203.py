"""Read-only paired-pixel fixed-grid sensitivity screen for 2024 VIIRS event months."""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "rasters"
BOUNDARY = ROOT / "data" / "processed" / "boundaries" / "syria_adm.gpkg"
OUT = ROOT / "data" / "readiness" / "project_closure_2026_11"
CROSSTAB = OUT / "lwm_radiance_qa_crosstab_2026_12_03.csv"
EVENT_MONTHS = (
    "2024_01",
    "2024_05",
    "2024_06",
    "2024_07",
    "2024_08",
    "2024_09",
    "2024_10",
    "2024_11",
)
REFERENCE_MONTHS = {m: m.replace("2024", "2023") for m in EVENT_MONTHS}
TILES = {"h21v05": (30.0, 30.0, 40.0, 40.0), "h22v05": (40.0, 30.0, 50.0, 40.0)}
SHAPE = (2400, 2400)
GRID_DEGREES = 0.5
MIN_COMMON_PIXELS = 100
LAYERS = {
    "snow_free": (
        "AllAngle_Composite_Snow_Free",
        "AllAngle_Composite_Snow_Free_Quality",
    ),
    "snow_covered": (
        "AllAngle_Composite_Snow_Covered",
        "AllAngle_Composite_Snow_Covered_Quality",
    ),
}
OUTPUTS = {
    "csv": OUT / "fixed_grid_paired_pixel_sensitivity_2026_12_03.csv",
    "json": OUT / "fixed_grid_paired_pixel_sensitivity_2026_12_03.json",
    "md": OUT / "fixed_grid_paired_pixel_sensitivity_2026_12_03.md",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def month_from_name(name: str) -> str | None:
    match = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", name)
    if not match:
        return None
    return datetime.strptime(match.group(1) + match.group(2), "%Y%j").strftime("%Y_%m")


def locate_granules() -> dict[str, dict[str, Path]]:
    required = set(EVENT_MONTHS) | set(REFERENCE_MONTHS.values())
    found: dict[str, dict[str, Path]] = defaultdict(dict)
    for path in RAW.glob("VNP46A3.A*.h5"):
        month = month_from_name(path.name)
        if month not in required:
            continue
        match = re.search(r"\.(h2[12]v05)\.002\.", path.name)
        if not match:
            continue
        tile = match.group(1)
        if tile in found[month]:
            raise ValueError(f"Duplicate granule for {month}/{tile}")
        found[month][tile] = path
    missing = {
        month: sorted(set(TILES) - set(found.get(month, {})))
        for month in sorted(required)
        if set(found.get(month, {})) != set(TILES)
    }
    if missing:
        raise FileNotFoundError(f"Missing monthly tile pairs: {missing}")
    return found


def grid_keys(tile: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    west, south, east, north = TILES[tile]
    height, width = SHAPE
    xres = (east - west) / width
    yres = (north - south) / height
    # HDF lat/lon vectors locate the upper/left grid edges; use pixel centres.
    lat_centres = north - (np.arange(height, dtype=np.float64) + 0.5) * yres
    lon_centres = west + (np.arange(width, dtype=np.float64) + 0.5) * xres
    grid_y = np.floor(lat_centres / GRID_DEGREES).astype(np.int32)
    grid_x = np.floor(lon_centres / GRID_DEGREES).astype(np.int32)
    key = grid_y[:, None] * 1000 + grid_x[None, :]
    return lat_centres, lon_centres, key


def raster_masks() -> dict[str, np.ndarray]:
    import geopandas as gpd
    import rasterio.features
    from rasterio.transform import from_bounds

    gdf = gpd.read_file(BOUNDARY, layer="adm1_governorates").to_crs("EPSG:4326")
    if len(gdf) != 14 or gdf.adm1_pcode.duplicated().any():
        raise ValueError("Expected 14 unique Syria ADM1 polygons")
    shapes = [
        (geom, 1) for geom in gdf.geometry if geom is not None and not geom.is_empty
    ]
    result = {}
    for tile, bounds in TILES.items():
        transform = from_bounds(*bounds, SHAPE[1], SHAPE[0])
        result[tile] = rasterio.features.rasterize(
            shapes, out_shape=SHAPE, transform=transform, all_touched=False
        ).astype(bool)
    return result


def read_month_tile(path: Path, tile: str) -> dict:
    import h5py

    with h5py.File(path, "r") as handle:
        fields = handle["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
        lat = fields["lat"][:]
        lon = fields["lon"][:]
        west, south, east, north = TILES[tile]
        expected_lat = north - np.arange(SHAPE[0]) * ((north - south) / SHAPE[0])
        expected_lon = west + np.arange(SHAPE[1]) * ((east - west) / SHAPE[1])
        if lat.shape != (SHAPE[0],) or lon.shape != (SHAPE[1],):
            raise ValueError(f"Unexpected geolocation coordinate shape in {path.name}")
        if not np.allclose(lat, expected_lat, atol=1e-8, rtol=0) or not np.allclose(
            lon, expected_lon, atol=1e-8, rtol=0
        ):
            raise ValueError(
                f"Unexpected 15-arc-second linear lat/lon grid in {path.name}"
            )
        arrays = {}
        for layer, (rad_name, qa_name) in LAYERS.items():
            arrays[layer] = (fields[rad_name][:], fields[qa_name][:])
        lwm = fields["Land_Water_Mask"][:]
        attrs = {
            "platform": handle.attrs.get("PlatformShortName", b"").decode(
                errors="replace"
            ),
            "product": handle.attrs.get("ShortName", b"").decode(errors="replace"),
            "version": handle.attrs.get("VersionID", b"").decode(errors="replace"),
            "production_time": handle.attrs.get("ProductionTime", b"").decode(
                errors="replace"
            ),
        }
        if (attrs["platform"], attrs["product"], attrs["version"]) != (
            "SUOMI-NPP",
            "VNP46A3",
            "002",
        ):
            raise ValueError(
                f"Unexpected platform/product/version in {path.name}: {attrs}"
            )
    for layer, (rad, qa) in arrays.items():
        if rad.shape != SHAPE or qa.shape != SHAPE:
            raise ValueError(f"Unexpected raster shape in {path.name}/{layer}")
    if lwm.shape != SHAPE:
        raise ValueError(f"Unexpected LWM shape in {path.name}")
    return {"layers": arrays, "lwm": lwm, "attrs": attrs}


def _cell_accumulate(
    key: np.ndarray,
    footprint: np.ndarray,
    event_rad: np.ndarray,
    event_qa: np.ndarray,
    ref_rad: np.ndarray,
    ref_qa: np.ndarray,
    event_lwm: np.ndarray,
    ref_lwm: np.ndarray,
) -> dict[int, dict]:
    cell_ids, inverse_all = np.unique(key[footprint], return_inverse=True)
    event_values = event_rad[footprint].astype(np.float64, copy=False)
    reference_values = ref_rad[footprint].astype(np.float64, copy=False)
    event_quality = event_qa[footprint]
    reference_quality = ref_qa[footprint]
    event_lwm_values = event_lwm[footprint]
    reference_lwm_values = ref_lwm[footprint]
    event_land = np.isin(event_lwm_values, (0, 1))
    reference_land = np.isin(reference_lwm_values, (0, 1))
    land = event_land & reference_land
    lwm_changed = event_lwm_values != reference_lwm_values
    event_valid = np.isfinite(event_values) & (event_values >= 0)
    reference_valid = np.isfinite(reference_values) & (reference_values >= 0)
    common = land & event_valid & reference_valid
    common_qa0 = common & (event_quality == 0) & (reference_quality == 0)
    n = len(cell_ids)

    def counts(mask: np.ndarray) -> np.ndarray:
        return np.bincount(inverse_all[mask], minlength=n)

    def sums(mask: np.ndarray, values: np.ndarray) -> np.ndarray:
        return np.bincount(inverse_all[mask], weights=values[mask], minlength=n)

    event_land_counts = counts(event_land)
    reference_land_counts = counts(reference_land)
    event_land_valid_counts = counts(event_land & event_valid)
    reference_land_valid_counts = counts(reference_land & reference_valid)
    event_land_qa0_counts = counts(event_land & event_valid & (event_quality == 0))
    reference_land_qa0_counts = counts(
        reference_land & reference_valid & (reference_quality == 0)
    )
    event_land_only_counts = counts(event_land & ~reference_land)
    reference_land_only_counts = counts(reference_land & ~event_land)
    land_subclass_change_counts = counts(
        ((event_lwm_values == 0) & (reference_lwm_values == 1))
        | ((event_lwm_values == 1) & (reference_lwm_values == 0))
    )
    land_to_coastal_counts = counts(event_land & (reference_lwm_values == 5))
    coastal_to_land_counts = counts((event_lwm_values == 5) & reference_land)
    land_to_water_counts = counts(event_land & np.isin(reference_lwm_values, (2, 3)))
    water_to_land_counts = counts(np.isin(event_lwm_values, (2, 3)) & reference_land)
    land_to_unknown_counts = counts(
        event_land & ~reference_land & ~np.isin(reference_lwm_values, (2, 3, 5))
    )
    unknown_to_land_counts = counts(
        ~event_land & ~np.isin(event_lwm_values, (2, 3, 5)) & reference_land
    )
    lwm_changed_counts = counts(lwm_changed)
    land_counts = counts(land)
    event_counts = counts(land & event_valid)
    reference_counts = counts(land & reference_valid)
    event_qa0_counts = counts(land & event_valid & (event_quality == 0))
    reference_qa0_counts = counts(land & reference_valid & (reference_quality == 0))
    common_counts = counts(common)
    common_qa0_counts = counts(common_qa0)
    event_qa2_counts = counts(land & event_valid & (event_quality == 2))
    reference_qa2_counts = counts(land & reference_valid & (reference_quality == 2))
    event_sums = sums(common, event_values)
    reference_sums = sums(common, reference_values)
    event_qa0_sums = sums(common_qa0, event_values)
    reference_qa0_sums = sums(common_qa0, reference_values)

    common_cells = inverse_all[common]
    sort_order = np.argsort(common_cells, kind="stable")
    sorted_event = event_values[common][sort_order]
    sorted_reference = reference_values[common][sort_order]
    boundaries = np.concatenate(([0], np.cumsum(common_counts)))
    med_event = np.full(n, np.nan)
    med_reference = np.full(n, np.nan)
    p90_event = np.full(n, np.nan)
    p90_reference = np.full(n, np.nan)
    for idx in np.flatnonzero(common_counts):
        start, end = int(boundaries[idx]), int(boundaries[idx + 1])
        e = sorted_event[start:end]
        r = sorted_reference[start:end]
        med_event[idx] = np.median(e)
        med_reference[idx] = np.median(r)
        p90_event[idx] = np.percentile(e, 90)
        p90_reference[idx] = np.percentile(r, 90)

    result = {}
    for idx, cell in enumerate(cell_ids):
        count = int(common_counts[idx])
        result[int(cell)] = {
            "event_land_footprint_pixels": int(event_land_counts[idx]),
            "reference_land_footprint_pixels": int(reference_land_counts[idx]),
            "event_land_valid_pixels": int(event_land_valid_counts[idx]),
            "reference_land_valid_pixels": int(reference_land_valid_counts[idx]),
            "event_land_qa0_pixels": int(event_land_qa0_counts[idx]),
            "reference_land_qa0_pixels": int(reference_land_qa0_counts[idx]),
            "event_land_only_pixels": int(event_land_only_counts[idx]),
            "reference_land_only_pixels": int(reference_land_only_counts[idx]),
            "land_subclass_0_1_changes": int(land_subclass_change_counts[idx]),
            "land_to_coastal_pixels": int(land_to_coastal_counts[idx]),
            "coastal_to_land_pixels": int(coastal_to_land_counts[idx]),
            "land_to_water_pixels": int(land_to_water_counts[idx]),
            "water_to_land_pixels": int(water_to_land_counts[idx]),
            "land_to_unknown_pixels": int(land_to_unknown_counts[idx]),
            "unknown_to_land_pixels": int(unknown_to_land_counts[idx]),
            "lwm_changed_pixels": int(lwm_changed_counts[idx]),
            "land_footprint_pixels": int(land_counts[idx]),
            "event_valid_pixels": int(event_counts[idx]),
            "reference_valid_pixels": int(reference_counts[idx]),
            "event_qa0_pixels": int(event_qa0_counts[idx]),
            "reference_qa0_pixels": int(reference_qa0_counts[idx]),
            "common_valid_pixels": count,
            "common_qa0_pixels": int(common_qa0_counts[idx]),
            "event_common_mean": float(event_sums[idx] / count) if count else None,
            "reference_common_mean": float(reference_sums[idx] / count)
            if count
            else None,
            "event_common_median": float(med_event[idx]) if count else None,
            "reference_common_median": float(med_reference[idx]) if count else None,
            "event_common_p90": float(p90_event[idx]) if count else None,
            "reference_common_p90": float(p90_reference[idx]) if count else None,
            "event_qa0_common_mean": float(event_qa0_sums[idx] / common_qa0_counts[idx])
            if common_qa0_counts[idx]
            else None,
            "reference_qa0_common_mean": float(
                reference_qa0_sums[idx] / common_qa0_counts[idx]
            )
            if common_qa0_counts[idx]
            else None,
            "event_qa2_valid_pixels": int(event_qa2_counts[idx]),
            "reference_qa2_valid_pixels": int(reference_qa2_counts[idx]),
        }
    return result


def _pct_change(event: float | None, reference: float | None) -> float | None:
    if event is None or reference is None or reference <= 0:
        return None
    return (event / reference - 1.0) * 100.0


def build_screen() -> tuple[pd.DataFrame, dict]:
    import h5py  # noqa: F401

    granules = locate_granules()
    masks = raster_masks()
    coordinate_cache = {tile: grid_keys(tile) for tile in TILES}
    all_rows = []
    input_inventory = []
    platform_values = set()
    for event_month in EVENT_MONTHS:
        ref_month = REFERENCE_MONTHS[event_month]
        month_tile_data = {}
        for month in (event_month, ref_month):
            month_tile_data[month] = {}
            for tile in TILES:
                path = granules[month][tile]
                item = read_month_tile(path, tile)
                platform_values.add(item["attrs"]["platform"])
                input_inventory.append(
                    {
                        "month": month,
                        "tile": tile,
                        "path": str(path.relative_to(ROOT)),
                        "size_bytes": path.stat().st_size,
                        "sha256": sha256(path),
                        **item["attrs"],
                    }
                )
                month_tile_data[month][tile] = item
        for tile in TILES:
            event_data = month_tile_data[event_month][tile]
            ref_data = month_tile_data[ref_month][tile]
            _, _, key = coordinate_cache[tile]
            footprint = masks[tile]
            for layer in LAYERS:
                event_rad, event_qa = event_data["layers"][layer]
                ref_rad, ref_qa = ref_data["layers"][layer]
                cell_stats = _cell_accumulate(
                    key,
                    footprint,
                    event_rad,
                    event_qa,
                    ref_rad,
                    ref_qa,
                    event_data["lwm"],
                    ref_data["lwm"],
                )
                for cell, stats in cell_stats.items():
                    grid_y, grid_x = divmod(cell, 1000)
                    centre_lat = (grid_y + 0.5) * GRID_DEGREES
                    centre_lon = (grid_x + 0.5) * GRID_DEGREES
                    if (
                        stats["event_land_footprint_pixels"] == 0
                        and stats["reference_land_footprint_pixels"] == 0
                    ):
                        continue
                    row = {
                        "event_month": event_month,
                        "reference_month": ref_month,
                        "layer": layer,
                        "grid_id": f"{grid_y:+04d}_{grid_x:+04d}",
                        "grid_center_lat": centre_lat,
                        "grid_center_lon": centre_lon,
                        **stats,
                    }
                    row["common_mean_delta"] = (
                        stats["event_common_mean"] - stats["reference_common_mean"]
                        if stats["event_common_mean"] is not None
                        and stats["reference_common_mean"] is not None
                        else None
                    )
                    row["common_median_delta"] = (
                        stats["event_common_median"] - stats["reference_common_median"]
                        if stats["event_common_median"] is not None
                        and stats["reference_common_median"] is not None
                        else None
                    )
                    row["common_p90_delta"] = (
                        stats["event_common_p90"] - stats["reference_common_p90"]
                        if stats["event_common_p90"] is not None
                        and stats["reference_common_p90"] is not None
                        else None
                    )
                    row["common_qa0_mean_delta"] = (
                        stats["event_qa0_common_mean"]
                        - stats["reference_qa0_common_mean"]
                        if stats["event_qa0_common_mean"] is not None
                        and stats["reference_qa0_common_mean"] is not None
                        else None
                    )
                    row["common_support_threshold_met"] = (
                        stats["common_valid_pixels"] >= MIN_COMMON_PIXELS
                    )
                    row["common_mean_change_pct"] = (
                        _pct_change(
                            stats["event_common_mean"], stats["reference_common_mean"]
                        )
                        if row["common_support_threshold_met"]
                        else None
                    )
                    row["common_median_change_pct"] = (
                        _pct_change(
                            stats["event_common_median"],
                            stats["reference_common_median"],
                        )
                        if row["common_support_threshold_met"]
                        else None
                    )
                    row["common_p90_change_pct"] = (
                        _pct_change(
                            stats["event_common_p90"], stats["reference_common_p90"]
                        )
                        if row["common_support_threshold_met"]
                        else None
                    )
                    row["common_qa0_mean_change_pct"] = (
                        _pct_change(
                            stats["event_qa0_common_mean"],
                            stats["reference_qa0_common_mean"],
                        )
                        if row["common_support_threshold_met"]
                        else None
                    )
                    row["common_valid_pct_of_land"] = (
                        stats["common_valid_pixels"]
                        * 100
                        / stats["land_footprint_pixels"]
                        if stats["land_footprint_pixels"]
                        else None
                    )
                    row["event_valid_pct_of_land"] = (
                        stats["event_valid_pixels"]
                        * 100
                        / stats["land_footprint_pixels"]
                        if stats["land_footprint_pixels"]
                        else None
                    )
                    row["reference_valid_pct_of_land"] = (
                        stats["reference_valid_pixels"]
                        * 100
                        / stats["land_footprint_pixels"]
                        if stats["land_footprint_pixels"]
                        else None
                    )
                    all_rows.append(row)
                del event_rad, event_qa, ref_rad, ref_qa, cell_stats
            del event_data, ref_data
        del month_tile_data
    frame = pd.DataFrame(all_rows)
    if frame.empty:
        raise ValueError("No fixed-grid cells met the paired-pixel support threshold")
    frame = frame.sort_values(["event_month", "layer", "grid_id"]).reset_index(
        drop=True
    )
    paired_summary = []
    for (month, layer), group in frame.groupby(["event_month", "layer"], sort=True):
        stable = group.loc[group.common_valid_pixels >= MIN_COMMON_PIXELS]
        changes = stable.common_mean_change_pct.dropna()
        qa_changes = stable.common_qa0_mean_change_pct.dropna()
        deltas = stable.common_mean_delta.dropna()
        qa0_share = (
            (stable.common_qa0_pixels / stable.common_valid_pixels * 100)
            .replace([np.inf, -np.inf], np.nan)
            .dropna()
        )
        paired_summary.append(
            {
                "event_month": month,
                "reference_month": REFERENCE_MONTHS[month],
                "layer": layer,
                "grid_cells_with_common_support": int(len(stable)),
                "cells_with_estimable_mean_pct_change": int(len(changes)),
                "cells_reference_mean_le_0_1": int(
                    (stable.reference_common_mean <= 0.1).sum()
                ),
                "median_event_common_mean": float(stable.event_common_mean.median()),
                "median_reference_common_mean": float(
                    stable.reference_common_mean.median()
                ),
                "median_cell_mean_delta": float(deltas.median())
                if len(deltas)
                else None,
                "p10_cell_mean_delta": float(deltas.quantile(0.1))
                if len(deltas)
                else None,
                "p90_cell_mean_delta": float(deltas.quantile(0.9))
                if len(deltas)
                else None,
                "p10_cell_mean_change_pct": float(changes.quantile(0.1))
                if len(changes)
                else None,
                "p90_cell_mean_change_pct": float(changes.quantile(0.9))
                if len(changes)
                else None,
                "median_common_qa0_pixels": int(stable.common_qa0_pixels.median()),
                "median_common_qa0_share_pct": float(qa0_share.median())
                if len(qa0_share)
                else None,
                "cells_with_estimable_qa0_pct_change": int(len(qa_changes)),
                "median_cell_mean_change_pct": float(changes.median())
                if len(changes)
                else None,
                "cells_positive": int((changes > 0).sum()),
                "cells_negative": int((changes < 0).sum()),
                "cells_zero": int((changes == 0).sum()),
                "median_cell_qa0_mean_change_pct": float(qa_changes.median())
                if len(qa_changes)
                else None,
                "median_common_valid_coverage_pct": float(
                    stable.common_valid_pct_of_land.median()
                ),
                "median_event_valid_coverage_pct": float(
                    stable.event_valid_pct_of_land.median()
                ),
                "median_reference_valid_coverage_pct": float(
                    stable.reference_valid_pct_of_land.median()
                ),
                "median_common_pixel_count": int(stable.common_valid_pixels.median()),
                "cells_with_qa2_gapfill_event": int(
                    (stable.event_qa2_valid_pixels > 0).sum()
                ),
                "cells_with_qa2_gapfill_reference": int(
                    (stable.reference_qa2_valid_pixels > 0).sum()
                ),
            }
        )
    if not CROSSTAB.is_file():
        raise FileNotFoundError(CROSSTAB)
    cross_tab = pd.read_csv(CROSSTAB)
    lwm_support_summary = []
    for month in EVENT_MONTHS:
        ref_month = REFERENCE_MONTHS[month]
        grid_month = frame[(frame.event_month == month) & (frame.layer == "snow_free")]
        event_expected = (
            cross_tab[(cross_tab.month == month) & (cross_tab.lwm_group == "land")]
            .groupby("adm1_pcode", as_index=False)[
                ["class_pixels", "valid_radiance_pixels", "qa0_valid_pixels"]
            ]
            .sum()
        )
        reference_expected = (
            cross_tab[(cross_tab.month == ref_month) & (cross_tab.lwm_group == "land")]
            .groupby("adm1_pcode", as_index=False)[
                ["class_pixels", "valid_radiance_pixels", "qa0_valid_pixels"]
            ]
            .sum()
        )
        if len(event_expected) != 14 or len(reference_expected) != 14:
            raise ValueError(
                f"Missing land-class cross-tab reference rows for {month}/{ref_month}"
            )
        actual = {
            "event_land_footprint_pixels": int(
                grid_month.event_land_footprint_pixels.sum()
            ),
            "reference_land_footprint_pixels": int(
                grid_month.reference_land_footprint_pixels.sum()
            ),
            "event_land_valid_pixels": int(grid_month.event_land_valid_pixels.sum()),
            "reference_land_valid_pixels": int(
                grid_month.reference_land_valid_pixels.sum()
            ),
            "event_land_qa0_pixels": int(grid_month.event_land_qa0_pixels.sum()),
            "reference_land_qa0_pixels": int(
                grid_month.reference_land_qa0_pixels.sum()
            ),
            "common_land_pixels": int(grid_month.land_footprint_pixels.sum()),
            "event_land_only_pixels": int(grid_month.event_land_only_pixels.sum()),
            "reference_land_only_pixels": int(
                grid_month.reference_land_only_pixels.sum()
            ),
            "land_subclass_0_1_changes": int(
                grid_month.land_subclass_0_1_changes.sum()
            ),
            "land_to_coastal_pixels": int(grid_month.land_to_coastal_pixels.sum()),
            "coastal_to_land_pixels": int(grid_month.coastal_to_land_pixels.sum()),
            "land_to_water_pixels": int(grid_month.land_to_water_pixels.sum()),
            "water_to_land_pixels": int(grid_month.water_to_land_pixels.sum()),
            "land_to_unknown_pixels": int(grid_month.land_to_unknown_pixels.sum()),
            "unknown_to_land_pixels": int(grid_month.unknown_to_land_pixels.sum()),
            "lwm_changed_pixels": int(grid_month.lwm_changed_pixels.sum()),
        }
        expected = {
            "event_land_footprint_pixels": int(event_expected.class_pixels.sum()),
            "reference_land_footprint_pixels": int(
                reference_expected.class_pixels.sum()
            ),
            "event_land_valid_pixels": int(event_expected.valid_radiance_pixels.sum()),
            "reference_land_valid_pixels": int(
                reference_expected.valid_radiance_pixels.sum()
            ),
            "event_land_qa0_pixels": int(event_expected.qa0_valid_pixels.sum()),
            "reference_land_qa0_pixels": int(reference_expected.qa0_valid_pixels.sum()),
        }
        checks = {key: actual[key] == value for key, value in expected.items()}
        if not all(checks.values()):
            raise ValueError(
                f"Fixed-grid to governorate cross-tab reconciliation failed for {month}: {actual} vs {expected}"
            )
        lwm_support_summary.append(
            {
                "event_month": month,
                "reference_month": ref_month,
                **actual,
                "expected_governorate_sum": expected,
                "reconciliation_checks": checks,
                "reconciliation_pass": all(checks.values()),
            }
        )
    summary = {
        "audit_date": "2026-12-03",
        "event_months": list(EVENT_MONTHS),
        "reference_months": REFERENCE_MONTHS,
        "grid_degrees": GRID_DEGREES,
        "grid_cell_size_note": "0.5 degree fixed geographic grid; cell dimensions vary with latitude",
        "minimum_common_pixels_per_cell": MIN_COMMON_PIXELS,
        "layers": list(LAYERS),
        "platforms_observed": sorted(platform_values),
        "granules_processed": len(input_inventory),
        "input_inventory": input_inventory,
        "input_granule_count_expected": len(EVENT_MONTHS) * 2 * len(TILES),
        "grid_rows": len(frame),
        "grid_cells_by_month_layer": paired_summary,
        "lwm_support_by_month": lwm_support_summary,
        "governorate_cross_tab_reconciliation": {
            "source": str(CROSSTAB.relative_to(ROOT)),
            "source_sha256": sha256(CROSSTAB),
            "checks": 8 * 6,
            "passed": sum(
                sum(item["reconciliation_checks"].values())
                for item in lwm_support_summary
            ),
            "failed": sum(
                len(item["reconciliation_checks"])
                - sum(item["reconciliation_checks"].values())
                for item in lwm_support_summary
            ),
        },
        "method": {
            "spatial_reference": "VNP46A3 embedded 1-D latitude/longitude coordinates verified against tile bounds and 15 arc-second spacing; pixel centres used for fixed grid assignment",
            "syria_mask": "ADM1 polygon union rasterized on each tile's EPSG:4326 linear lat/lon grid, all_touched=False",
            "surface_mask": "Only pixels classified Land & Desert (0) or Land no Desert (1) in BOTH event and reference months; water and Coastal excluded",
            "paired_support": "A cell's event and reference means are calculated over exactly the same pixel locations valid (finite, >=0) in both monthly rasters; QA0 sensitivity further requires QA=0 in BOTH months",
            "snow_layers": "Snow-Free and Snow-Covered radiance and QA remain separate; no substitution between layers",
            "statistics": "Mean, median and p90 of paired pixel radiance; percent change is undefined where reference statistic <=0",
            "coverage": "Reports event, reference and common valid pixel coverage against common known-land footprint",
        },
        "limitations": [
            "The 0.5-degree cells are descriptive spatial bins, not administrative units or calibrated ground footprints.",
            "Relative percentage changes are unstable when the 2023 cell mean is near zero; the report includes absolute mean deltas, the number of cells with reference mean <= 0.1 nW/(cm^2 sr), and p10-p90 ranges so extreme percentages are not mistaken for broad radiance shifts.",
            "Pairing on common valid pixels controls support changes but can omit locations that are valid in only one year; one-sided coverage is reported separately.",
            "Common land mask requires LWM codes 0 or 1 in both months; Coastal (5), inland water (2), sea water (3), fill and unknown classes are excluded.",
            "LWM code changes include 0-to-1 and 1-to-0 land-subclass changes, which do not change binary land eligibility; transitions into or out of Coastal/water/unknown classes are reported separately and are not assumed to represent physical land-cover change.",
            "Snow-Covered QA2 pixels are gap-filled; the Snow-Covered series is shown separately and is not interpreted as independent snow truth.",
            "The comparison is 2024 versus same-calendar-month 2023, not a causal counterfactual and not proof of calibration-event impact.",
            "Governorate-scale summaries and this grid screen cannot validate radiometric calibration or independent dust/snow residuals.",
        ],
        "safeguards": {
            "raw_hdf5_modified": False,
            "production_outputs_modified": False,
            "network_access": False,
            "downloads": False,
            "license_terms_accepted": False,
        },
        "sources": {
            "boundary": {
                "path": str(BOUNDARY.relative_to(ROOT)),
                "size_bytes": BOUNDARY.stat().st_size,
                "sha256": sha256(BOUNDARY),
            },
        },
    }
    return frame, summary


def write_outputs(frame: pd.DataFrame, summary: dict, report: str) -> str:
    """Publish the fixed-grid paired-pixel CSV/JSON/Markdown set transactionally."""

    def build(stage: Path) -> None:
        frame.to_csv(stage / OUTPUTS["csv"].name, index=False)
        (stage / OUTPUTS["json"].name).write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (stage / OUTPUTS["md"].name).write_text(report, encoding="utf-8")

    return run_staged_output_set(
        OUT,
        "fixed_grid_paired_pixel_sensitivity_2026_12_03",
        [path.name for path in OUTPUTS.values()],
        build,
    )


def main() -> None:
    collisions = [str(path) for path in OUTPUTS.values() if path.exists()]
    if collisions:
        raise FileExistsError(
            "Refusing to overwrite fixed-grid evidence: " + ", ".join(collisions)
        )
    if not BOUNDARY.is_file():
        raise FileNotFoundError(BOUNDARY)
    OUT.mkdir(parents=True, exist_ok=True)
    frame, summary = build_screen()
    lines = [
        "# Fixed-grid paired-pixel sensitivity screen — 2024 event months",
        "",
        "Date: 3 December 2026",
        "",
        "## Design",
        "",
        "A fixed 0.5-degree grid was applied to the same pixel locations in 2024 and the same calendar month of 2023. Only Syria ADM1 footprint pixels classified as Land & Desert (0) or Land no Desert (1) in both years were retained. Event/reference means use the exact common pixel support; QA0 sensitivity additionally requires QA0 in both years. Snow-Free and Snow-Covered are kept separate.",
        "",
        "## Monthly paired-grid summary",
        "",
        "| Month | Layer | Cells | Estimable % cells | Low-baseline cells | Median mean delta | Median mean % change (p10–p90) | Positive / negative | QA0 median % change | Median common QA0 pixels | QA0 share | Common coverage |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for item in summary["grid_cells_by_month_layer"]:
        change = item["median_cell_mean_change_pct"]
        qa_change = item["median_cell_qa0_mean_change_pct"]
        delta = item["median_cell_mean_delta"]
        p10 = item["p10_cell_mean_change_pct"]
        p90 = item["p90_cell_mean_change_pct"]
        change_text = (
            f"{change:.1f}% ({p10:.1f} to {p90:.1f})"
            if change is not None
            else "not estimable"
        )
        qa_text = f"{qa_change:.1f}%" if qa_change is not None else "not estimable"
        qa0_pixels_text = f"{item['median_common_qa0_pixels']:,}"
        qa0_share = item["median_common_qa0_share_pct"]
        qa0_share_text = (
            f"{qa0_share:.2f}%" if qa0_share is not None else "not estimable"
        )
        delta_text = f"{delta:.3f}" if delta is not None else "not estimable"
        lines.append(
            f"| {item['event_month']} | {item['layer']} | "
            f"{item['grid_cells_with_common_support']} | "
            f"{item['cells_with_estimable_mean_pct_change']} | "
            f"{item['cells_reference_mean_le_0_1']} | {delta_text} | "
            f"{change_text} | {item['cells_positive']} / {item['cells_negative']} | "
            f"{qa_text} | {qa0_pixels_text} | {qa0_share_text} | "
            f"{item['median_common_valid_coverage_pct']:.1f}% |"
        )
    lines += [
        "",
        "## Land-mask support and independent reconciliation",
        "",
        "| 2024 month | 2023 reference | 2024 land | 2023 land | Common land | 2024-only land | 2023-only land | LWM code changes | 0↔1 land subtype changes | Land→Coastal | Coastal→Land | Reconciliation |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for item in summary["lwm_support_by_month"]:
        lines.append(
            f"| {item['event_month']} | {item['reference_month']} | "
            f"{item['event_land_footprint_pixels']:,} | "
            f"{item['reference_land_footprint_pixels']:,} | "
            f"{item['common_land_pixels']:,} | "
            f"{item['event_land_only_pixels']:,} | "
            f"{item['reference_land_only_pixels']:,} | "
            f"{item['lwm_changed_pixels']:,} | "
            f"{item['land_subclass_0_1_changes']:,} | "
            f"{item['land_to_coastal_pixels']:,} | "
            f"{item['coastal_to_land_pixels']:,} | "
            f"{'PASS' if item['reconciliation_pass'] else 'FAIL'} |"
        )
    reconciliation = summary["governorate_cross_tab_reconciliation"]
    lines += [
        "",
        f"Year-specific land footprints, valid-radiance counts and QA0 counts reconcile to the existing governorate cross-tab: {reconciliation['passed']}/{reconciliation['checks']} checks passed.",
        "The paired radiance comparison uses only the common land footprint in both years; year-specific land-only pixels are reported separately and are not silently included in paired radiance deltas.",
        "",
        "## Limitations",
        "",
    ] + [f"- {value}" for value in summary["limitations"]]
    lines += [
        "",
        "## Integrity",
        "",
        f"- Raw HDF5 granules: {summary['granules_processed']} (expected {summary['input_granule_count_expected']})",
        f"- Grid output rows: {len(frame)}",
        f"- Boundary SHA-256: {summary['sources']['boundary']['sha256']}",
        "- No raw HDF5 or production output was modified.",
    ]
    publication = write_outputs(frame, summary, "\n".join(lines) + "\n")
    print(json.dumps({"publication": publication}, ensure_ascii=False))


if __name__ == "__main__":
    main()
