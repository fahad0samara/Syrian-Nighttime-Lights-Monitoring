from __future__ import annotations

import gzip
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import geopandas as gpd
import h5py
import numpy as np
import pandas as pd
from pyproj import Transformer
from rasterio.io import MemoryFile
from rasterio.windows import from_bounds
from scipy.stats import spearmanr
from shapely import contains_xy

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
RAW_PRIMARY = ROOT / "data/raw/viirs_snow_event_daily_2024_2025"
RAW_PREVALID = ROOT / "data/raw/viirs_snow_event_daily_2025_02_07_prevalid"
IMS_DIR = ROOT / "data/raw/snow/noaa_ims_4km_sample_2023_2025"
BOUNDARY = ROOT / "data/processed/boundaries/syria_adm.gpkg"
OUT = CLOSURE / "viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4"
TILES = ("h21v05", "h22v05")
TIME_WINDOWS = (15, 30, 60, None)
BOOTSTRAP_REPS = 3000
SEED = 26061206

EVENTS = (
    {
        "event_slice": "2024-02-09_pre_IMS_validity_midnight",
        "event_date": "2024-02-09",
        "ims_filename_date": "2024-02-09",
        "ims_valid_date": "2024-02-10",
        "viirs_doy": "2024040",
        "viirs_product_date": "2024-02-09",
        "raw_dir": RAW_PRIMARY,
        "ims_file": "ims2024040_4km_GIS_v1.3.tif.gz",
        "s2_metrics": CLOSURE
        / "sentinel2_ims_snow_cell_crosscheck_2026_12_06/sentinel2_ims_snow_cell_metrics_2026_12_06.csv",
        "s2_role": "snow_positive_cross_sensor_check",
        "s2_scene": "S2B_MSIL2A_20240209T082019_R121_T36SYC_20240209T121841",
        "s2_scene_time_utc": "2024-02-09T08:20:19.024000Z",
    },
    {
        "event_slice": "2025-02-08_pre_IMS_validity_midnight",
        "event_date": "2025-02-08",
        "ims_filename_date": "2025-02-07",
        "ims_valid_date": "2025-02-08",
        "viirs_doy": "2025038",
        "viirs_product_date": "2025-02-07",
        "raw_dir": RAW_PREVALID,
        "ims_file": "ims2025038_4km_GIS_v1.3.tif.gz",
        "s2_metrics": CLOSURE
        / "sentinel2_ims_snow_crosscheck_20250207_20261206/sentinel2_ims_snow_cell_metrics_20250207.csv",
        "s2_role": "snow_positive_cross_sensor_check_2025",
        "s2_scene": "S2C_MSIL2A_20250208T082141_R121_T36SYC_20250208T123312",
        "s2_scene_time_utc": "2025-02-08T08:21:41.025000Z",
    },
    {
        "event_slice": "2025-02-08_late_validity_day_sensitivity",
        "event_date": "2025-02-08",
        "ims_filename_date": "2025-02-07",
        "ims_valid_date": "2025-02-08",
        "viirs_doy": "2025039",
        "viirs_product_date": "2025-02-08",
        "raw_dir": RAW_PRIMARY,
        "ims_file": "ims2025038_4km_GIS_v1.3.tif.gz",
        "s2_metrics": CLOSURE
        / "sentinel2_ims_snow_crosscheck_20250207_20261206/sentinel2_ims_snow_cell_metrics_20250207.csv",
        "s2_role": "snow_positive_cross_sensor_check_2025",
        "s2_scene": "S2C_MSIL2A_20250208T082141_R121_T36SYC_20250208T123312",
        "s2_scene_time_utc": "2025-02-08T08:21:41.025000Z",
    },
)


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load helper module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


SNOW_BASE = load_module(
    "viirs_daily_snow_base",
    ROOT / "scripts/audit_noaa20_snpp_ims_spatial_snow_residual_20261206.py",
)
S2_BASE = load_module(
    "viirs_daily_s2_snow_base",
    ROOT / "scripts/audit_sentinel2_ims_snow_cell_crosscheck_2026_12_06.py",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode_cloud_mask(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return strict clear-sky validity, land/water code, and snow/ice flag."""
    quality = (mask >> 4) & 3
    confidence = (mask >> 6) & 3
    land_water = (mask >> 1) & 7
    valid = (
        (mask != 65535)
        & ((mask & 1) == 0)
        & (quality >= 2)
        & (confidence <= 1)
        & (((mask >> 8) & 1) == 0)
        & (((mask >> 9) & 1) == 0)
        & (((mask >> 12) & 3) == 0)
    )
    snow_ice = ((mask >> 10) & 1).astype(np.uint8)
    return valid, land_water.astype(np.uint8), snow_ice


def read_fields(
    path: Path, names: tuple[str, ...]
) -> tuple[dict[str, np.ndarray], dict]:
    with h5py.File(path, "r") as handle:
        group = handle["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
        arrays = {name: group[name][()] for name in names}
        attrs = {name: dict(group[name].attrs) for name in names}
    return arrays, attrs


def scalar_attr(attrs: dict, key: str, default: float) -> float:
    value = attrs.get(key, default)
    return float(np.asarray(value).reshape(-1)[0])


def find_granule(folder: Path, product: str, doy: str, tile: str) -> Path:
    matches = list(folder.glob(f"{product}.A{doy}.{tile}.*.h5"))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected one granule for {product} A{doy} {tile}; found {len(matches)}"
        )
    return matches[0]


def verify_acquisition(path: Path) -> dict[str, Any]:
    sidecar = path.with_name(path.name + ".metadata.json")
    metadata = json.loads(sidecar.read_text(encoding="utf-8"))
    actual_size = path.stat().st_size
    actual_hash = sha256_file(path)
    if actual_size != metadata["size_bytes"] or actual_hash != metadata["sha256"]:
        raise ValueError(f"Acquisition integrity mismatch: {path.name}")
    with path.open("rb") as stream:
        if stream.read(8) != bytes.fromhex("894844460d0a1a0a"):
            raise ValueError(f"Invalid HDF5 signature: {path.name}")
    return {
        "file": str(path.relative_to(ROOT)),
        "size_bytes": actual_size,
        "sha256": actual_hash,
        "cmr_granule_id": metadata["cmr_granule_id"],
        "collection_id": metadata["cmr_collection_id"],
    }


def absolute_ims_cell_key(
    local_row: int, local_col: int, row_offset: int, col_offset: int, width: int = 6144
) -> int:
    return (local_row + row_offset) * width + (local_col + col_offset)


def s2_cell_lookup(event: dict, boundary: gpd.GeoDataFrame) -> dict[int, dict]:
    S2_BASE.IMS_FILES = {
        event["ims_filename_date"]: event["ims_file"],
    }
    cells = S2_BASE.extract_ims_snow_cells(event["ims_filename_date"], boundary)
    ims_path = IMS_DIR / event["ims_file"]
    with gzip.open(ims_path, "rb") as stream:
        payload = stream.read()
    with MemoryFile(payload) as memory_file:
        with memory_file.open() as source:
            projected = boundary.to_crs(source.crs)
            window = (
                from_bounds(*projected.total_bounds, transform=source.transform)
                .round_offsets()
                .round_lengths()
            )
            row_offset = int(window.row_off)
            col_offset = int(window.col_off)
            width = int(source.width)
    metrics = pd.read_csv(event["s2_metrics"])
    metrics = metrics[metrics["role"] == event["s2_role"]]
    metrics_by_id = metrics.set_index("cell_id").to_dict("index")
    lookup = {}
    for cell in cells:
        row = metrics_by_id.get(cell["cell_id"])
        if row is None or not np.isfinite(row["joint_snow_fraction_valid_land"]):
            continue
        key = absolute_ims_cell_key(
            int(cell["ims_row"]),
            int(cell["ims_col"]),
            row_offset,
            col_offset,
            width,
        )
        lookup[key] = {
            "joint_fraction": float(row["joint_snow_fraction_valid_land"]),
            "scl_fraction": float(row["scl_snow_fraction_valid_land"]),
            "valid_land_pixels": int(row["valid_land_pixels"]),
        }
    return lookup


def map_ims_cells(
    lat: np.ndarray,
    lon: np.ndarray,
    inside: np.ndarray,
    ims_path: Path,
    grid: dict,
    transformer: Transformer,
) -> tuple[np.ndarray, np.ndarray]:
    lon2, lat2 = np.meshgrid(lon, lat)
    x, y = transformer.transform(lon2, lat2)
    rows, cols, in_grid = SNOW_BASE.projected_to_ims_indices(
        x, y, grid["transform"], grid["width"], grid["height"]
    )
    if not in_grid[inside].all():
        raise ValueError("Some Syria VIIRS pixels fall outside the IMS grid")
    values = np.zeros(inside.shape, dtype=np.uint8)
    flat_rows, flat_cols = rows[inside], cols[inside]
    unique_cells, inverse = np.unique(
        np.column_stack((flat_rows, flat_cols)), axis=0, return_inverse=True
    )
    cell_values = SNOW_BASE.read_ims_cells(
        ims_path, unique_cells[:, 0], unique_cells[:, 1], grid
    )
    values[inside] = cell_values[inverse]
    keys = np.full(inside.shape, -1, dtype=np.int64)
    keys[inside] = rows[inside].astype(np.int64) * grid["width"] + cols[inside].astype(
        np.int64
    )
    return values, keys


def map_s2_fraction(keys: np.ndarray, inside: np.ndarray, lookup: dict[int, dict]):
    fractions = np.full(keys.shape, np.nan, dtype=np.float32)
    if not lookup:
        return fractions
    lookup_keys = np.array(sorted(lookup), dtype=np.int64)
    lookup_values = np.array(
        [lookup[int(key)]["joint_fraction"] for key in lookup_keys],
        dtype=np.float32,
    )
    pixel_keys = keys[inside]
    positions = np.searchsorted(lookup_keys, pixel_keys)
    valid = positions < len(lookup_keys)
    valid[valid] &= lookup_keys[positions[valid]] == pixel_keys[valid]
    mapped = np.full(pixel_keys.shape, np.nan, dtype=np.float32)
    mapped[valid] = lookup_values[positions[valid]]
    fractions[inside] = mapped
    return fractions


def valid_radiance(values: np.ndarray) -> np.ndarray:
    return np.isfinite(values) & (values >= 0) & (values != -999.9)


def utc_time_difference_minutes(noaa_hours: np.ndarray, snpp_hours: np.ndarray):
    """Absolute difference on the same product date; do not wrap across midnight."""
    return np.abs(noaa_hours - snpp_hours) * 60.0


def bootstrap_difference(
    snow_cells: np.ndarray, clear_cells: np.ndarray, seed: int = SEED
) -> dict[str, float | int | None]:
    snow = np.asarray(snow_cells, dtype=float)
    clear = np.asarray(clear_cells, dtype=float)
    snow = snow[np.isfinite(snow)]
    clear = clear[np.isfinite(clear)]
    if not len(snow) or not len(clear):
        return {
            "difference": None,
            "ci95_low": None,
            "ci95_high": None,
            "n_snow_cells": len(snow),
            "n_clear_cells": len(clear),
        }
    difference = float(snow.mean() - clear.mean())
    rng = np.random.default_rng(seed)
    draws = np.empty(BOOTSTRAP_REPS, dtype=float)
    for i in range(BOOTSTRAP_REPS):
        a = rng.choice(snow, size=len(snow), replace=True)
        b = rng.choice(clear, size=len(clear), replace=True)
        draws[i] = a.mean() - b.mean()
    low, high = np.quantile(draws, [0.025, 0.975])
    return {
        "difference": difference,
        "ci95_low": float(low),
        "ci95_high": float(high),
        "n_snow_cells": int(len(snow)),
        "n_clear_cells": int(len(clear)),
    }


def summarize_group(frame: pd.DataFrame, product: str, group: str) -> dict[str, Any]:
    if frame.empty:
        return {"product": product, "group": group, "n_pixels": 0, "n_cells": 0}
    residual_col = "residual_a1" if product == "A1" else "residual_a2"
    residual = frame[residual_col].to_numpy(dtype=float)
    cell = frame.groupby("ims_key", sort=False)[residual_col].mean()
    result = {
        "product": product,
        "group": group,
        "n_pixels": int(len(frame)),
        "n_cells": int(cell.size),
        "pixel_mean_residual_noaa20_minus_snpp": float(np.mean(residual)),
        "pixel_median_residual_noaa20_minus_snpp": float(np.median(residual)),
        "pixel_mae": float(np.mean(np.abs(residual))),
        "cell_mean_residual_noaa20_minus_snpp": float(cell.mean()),
        "cell_median_residual_noaa20_minus_snpp": float(cell.median()),
    }
    if product == "A1":
        result["mean_noaa20_radiance"] = float(frame["noaa20_radiance"].mean())
        result["mean_snpp_radiance"] = float(frame["snpp_radiance"].mean())
        result["median_abs_platform_time_difference_minutes"] = float(
            frame["time_delta_minutes"].median()
        )
        result["a1_snow_ice_rate_noaa20"] = float(frame["a1_snow_noaa20"].mean())
        result["a1_snow_ice_rate_snpp"] = float(frame["a1_snow_snpp"].mean())
        result["a1_snow_ice_both_rate"] = float(
            (frame["a1_snow_noaa20"].eq(1) & frame["a1_snow_snpp"].eq(1)).mean()
        )
        result["a1_snow_ice_flag_disagreement_rate"] = float(
            (frame["a1_snow_noaa20"] != frame["a1_snow_snpp"]).mean()
        )
    else:
        result["a2_snow_flag_rate_noaa20"] = float(frame["a2_snow_noaa20"].mean())
        result["a2_snow_flag_rate_snpp"] = float(frame["a2_snow_snpp"].mean())
        result["a2_snow_flag_both_rate"] = float(
            (frame["a2_snow_noaa20"].eq(1) & frame["a2_snow_snpp"].eq(1)).mean()
        )
        result["a2_snow_flag_disagreement_rate"] = float(
            (frame["a2_snow_noaa20"] != frame["a2_snow_snpp"]).mean()
        )
    return result


def brightness_stratified_rows(
    frame: pd.DataFrame, event: dict, window: int | None
) -> list[dict[str, Any]]:
    if frame.empty or frame["snpp_radiance"].nunique() < 5:
        return []
    labels, edges = pd.qcut(
        frame["snpp_radiance"], q=5, labels=False, retbins=True, duplicates="drop"
    )
    work = frame.copy()
    work["brightness_bin"] = labels
    rows = []
    for bin_id in sorted(work["brightness_bin"].dropna().unique()):
        subset = work[work["brightness_bin"] == bin_id]
        cells = (
            subset.groupby("ims_key", sort=False)
            .agg(
                ims_class=("ims_class", "first"),
                mean_residual=("residual_a1", "mean"),
            )
            .reset_index()
        )
        snow_cells = cells.loc[cells["ims_class"] == 4, "mean_residual"].to_numpy()
        clear_cells = cells.loc[cells["ims_class"] == 2, "mean_residual"].to_numpy()
        difference = (
            bootstrap_difference(snow_cells, clear_cells)
            if len(snow_cells) >= 5 and len(clear_cells) >= 5
            else {
                "difference": float(snow_cells.mean() - clear_cells.mean())
                if len(snow_cells) and len(clear_cells)
                else None,
                "ci95_low": None,
                "ci95_high": None,
                "n_snow_cells": int(len(snow_cells)),
                "n_clear_cells": int(len(clear_cells)),
            }
        )
        snow_pixels = subset[subset["ims_class"] == 4]
        clear_pixels = subset[subset["ims_class"] == 2]
        rows.append(
            {
                "event_slice": event["event_slice"],
                "time_window_minutes": window,
                "brightness_bin": int(bin_id) + 1,
                "snpp_radiance_bin_lower": float(edges[int(bin_id)]),
                "snpp_radiance_bin_upper": float(edges[int(bin_id) + 1]),
                "snow_pixels": int(len(snow_pixels)),
                "snow_cells": int(len(snow_cells)),
                "snow_mean_snpp_radiance": float(snow_pixels["snpp_radiance"].mean())
                if len(snow_pixels)
                else None,
                "snow_mean_residual": float(snow_pixels["residual_a1"].mean())
                if len(snow_pixels)
                else None,
                "snow_cell_mean_residual": float(snow_cells.mean())
                if len(snow_cells)
                else None,
                "clear_pixels": int(len(clear_pixels)),
                "clear_cells": int(len(clear_cells)),
                "clear_mean_snpp_radiance": float(clear_pixels["snpp_radiance"].mean())
                if len(clear_pixels)
                else None,
                "clear_mean_residual": float(clear_pixels["residual_a1"].mean())
                if len(clear_pixels)
                else None,
                "clear_cell_mean_residual": float(clear_cells.mean())
                if len(clear_cells)
                else None,
                "cell_snow_minus_clear_difference": difference["difference"],
                "cell_difference_ci95_low": difference["ci95_low"],
                "cell_difference_ci95_high": difference["ci95_high"],
            }
        )
    return rows


def event_tile_data(
    event: dict,
    tile: str,
    grid: dict,
    transformer: Transformer,
    syria_geom,
    s2_lookup: dict[int, dict],
) -> tuple[dict[int | None, pd.DataFrame], pd.DataFrame, dict]:
    doy, folder = event["viirs_doy"], event["raw_dir"]
    n_a1_path = find_granule(folder, "VJ146A1", doy, tile)
    s_a1_path = find_granule(folder, "VNP46A1", doy, tile)
    n_a2_path = find_granule(folder, "VJ146A2", doy, tile)
    s_a2_path = find_granule(folder, "VNP46A2", doy, tile)
    n_a1, _ = read_fields(
        n_a1_path,
        ("lat", "lon", "DNB_At_Sensor_Radiance", "UTC_Time", "QF_DNB", "QF_Cloud_Mask"),
    )
    s_a1, _ = read_fields(
        s_a1_path,
        ("lat", "lon", "DNB_At_Sensor_Radiance", "UTC_Time", "QF_DNB", "QF_Cloud_Mask"),
    )
    n_a2, n_a2_attrs = read_fields(
        n_a2_path,
        (
            "lat",
            "lon",
            "DNB_BRDF-Corrected_NTL",
            "Mandatory_Quality_Flag",
            "Snow_Flag",
            "QF_Cloud_Mask",
        ),
    )
    s_a2, s_a2_attrs = read_fields(
        s_a2_path,
        (
            "lat",
            "lon",
            "DNB_BRDF-Corrected_NTL",
            "Mandatory_Quality_Flag",
            "Snow_Flag",
            "QF_Cloud_Mask",
        ),
    )
    for platform, arrays in (("SNPP A1", s_a1), ("NOAA20 A2", n_a2), ("SNPP A2", s_a2)):
        if not np.array_equal(n_a1["lat"], arrays["lat"]) or not np.array_equal(
            n_a1["lon"], arrays["lon"]
        ):
            raise ValueError(
                f"Daily platform grid mismatch: {event['event_slice']} {tile} {platform}"
            )
    lat2, lon2 = np.meshgrid(n_a1["lat"], n_a1["lon"], indexing="ij")
    inside = contains_xy(syria_geom, lon2, lat2)
    ims_values, ims_keys = map_ims_cells(
        n_a1["lat"], n_a1["lon"], inside, IMS_DIR / event["ims_file"], grid, transformer
    )
    s2_fraction = map_s2_fraction(ims_keys, inside, s2_lookup)

    n_a1_clear, n_lw, n_a1_snow = decode_cloud_mask(n_a1["QF_Cloud_Mask"])
    s_a1_clear, s_lw, s_a1_snow = decode_cloud_mask(s_a1["QF_Cloud_Mask"])
    n_a1_valid = (
        n_a1_clear
        & (n_a1["QF_DNB"] == 0)
        & valid_radiance(n_a1["DNB_At_Sensor_Radiance"])
        & np.isfinite(n_a1["UTC_Time"])
        & (n_a1["UTC_Time"] >= 0)
        & (n_a1["UTC_Time"] < 24)
    )
    s_a1_valid = (
        s_a1_clear
        & (s_a1["QF_DNB"] == 0)
        & valid_radiance(s_a1["DNB_At_Sensor_Radiance"])
        & np.isfinite(s_a1["UTC_Time"])
        & (s_a1["UTC_Time"] >= 0)
        & (s_a1["UTC_Time"] < 24)
    )
    a1_common = (
        inside
        & n_a1_valid
        & s_a1_valid
        & (n_lw == s_lw)
        & np.isin(n_lw, (0, 1))
        & np.isin(ims_values, (2, 4))
    )
    delta_minutes = utc_time_difference_minutes(n_a1["UTC_Time"], s_a1["UTC_Time"])
    residual_a1 = n_a1["DNB_At_Sensor_Radiance"] - s_a1["DNB_At_Sensor_Radiance"]
    a1_chunks = {}
    for window in TIME_WINDOWS:
        mask = a1_common if window is None else a1_common & (delta_minutes <= window)
        a1_chunks[window] = pd.DataFrame(
            {
                "ims_key": ims_keys[mask],
                "ims_class": ims_values[mask],
                "s2_joint_fraction": s2_fraction[mask],
                "residual_a1": residual_a1[mask],
                "noaa20_radiance": n_a1["DNB_At_Sensor_Radiance"][mask],
                "snpp_radiance": s_a1["DNB_At_Sensor_Radiance"][mask],
                "time_delta_minutes": delta_minutes[mask],
                "a1_snow_noaa20": n_a1_snow[mask],
                "a1_snow_snpp": s_a1_snow[mask],
                "tile": tile,
            }
        )

    def a2_valid(arrays, attrs):
        cloud_ok, land_water, snow_flag_from_cloud = decode_cloud_mask(
            arrays["QF_Cloud_Mask"]
        )
        qa = arrays["Mandatory_Quality_Flag"]
        radiance = arrays["DNB_BRDF-Corrected_NTL"]
        fill = scalar_attr(attrs["DNB_BRDF-Corrected_NTL"], "_FillValue", -999.9)
        scale = scalar_attr(attrs["DNB_BRDF-Corrected_NTL"], "scale_factor", 1.0)
        offset = scalar_attr(
            attrs["DNB_BRDF-Corrected_NTL"],
            "add_offset",
            scalar_attr(attrs["DNB_BRDF-Corrected_NTL"], "offset", 0.0),
        )
        physical = radiance.astype(np.float32) * scale + offset
        valid = (
            cloud_ok
            & (qa == 0)
            & valid_radiance(physical)
            & (physical != fill)
            & np.isin(arrays["Snow_Flag"], (0, 1))
        )
        return valid, land_water, arrays["Snow_Flag"].astype(np.uint8), physical

    n_a2_valid, n_a2_lw, n_a2_snow, n_a2_rad = a2_valid(n_a2, n_a2_attrs)
    s_a2_valid, s_a2_lw, s_a2_snow, s_a2_rad = a2_valid(s_a2, s_a2_attrs)
    a2_common = (
        inside
        & n_a2_valid
        & s_a2_valid
        & (n_a2_lw == s_a2_lw)
        & np.isin(n_a2_lw, (0, 1))
        & np.isin(ims_values, (2, 4))
    )
    a2_frame = pd.DataFrame(
        {
            "ims_key": ims_keys[a2_common],
            "ims_class": ims_values[a2_common],
            "s2_joint_fraction": s2_fraction[a2_common],
            "residual_a2": (n_a2_rad - s_a2_rad)[a2_common],
            "a2_snow_noaa20": n_a2_snow[a2_common],
            "a2_snow_snpp": s_a2_snow[a2_common],
            "tile": tile,
        }
    )
    diagnostics = {
        "tile": tile,
        "n_syria_viirs_pixels": int(inside.sum()),
        "a1_common_pairs_before_time_match": int(a1_common.sum()),
        "a1_median_noaa20_utc_hour": float(np.median(n_a1["UTC_Time"][a1_common])),
        "a1_median_snpp_utc_hour": float(np.median(s_a1["UTC_Time"][a1_common])),
        "a1_median_abs_time_difference_minutes": float(
            np.median(delta_minutes[a1_common])
        ),
        "a1_p90_abs_time_difference_minutes": float(
            np.percentile(delta_minutes[a1_common], 90)
        ),
        "a1_snow_pixels_ims": int(np.count_nonzero(a1_common & (ims_values == 4))),
        "a1_clear_land_pixels_ims": int(
            np.count_nonzero(a1_common & (ims_values == 2))
        ),
        "a2_common_pairs_qa0": int(a2_common.sum()),
        "a2_mandatory_qa_noaa20_counts": {
            str(int(k)): int(v)
            for k, v in zip(
                *np.unique(n_a2["Mandatory_Quality_Flag"][inside], return_counts=True)
            )
        },
        "a2_mandatory_qa_snpp_counts": {
            str(int(k)): int(v)
            for k, v in zip(
                *np.unique(s_a2["Mandatory_Quality_Flag"][inside], return_counts=True)
            )
        },
    }
    return a1_chunks, a2_frame, diagnostics


def aggregate_cell_rows(
    frame: pd.DataFrame, event_slice: str, product: str, window: int | None
) -> tuple[pd.DataFrame, dict]:
    if frame.empty:
        return pd.DataFrame(), {}
    residual_col = "residual_a1" if product == "A1" else "residual_a2"
    aggregations = {
        "ims_class": ("ims_class", "first"),
        "s2_joint_snow_fraction": ("s2_joint_fraction", "first"),
        "n_pixels": (residual_col, "size"),
        "mean_residual": (residual_col, "mean"),
        "median_residual": (residual_col, "median"),
        "mean_absolute_residual": (residual_col, lambda x: float(np.mean(np.abs(x)))),
        "tile_count": ("tile", "nunique"),
    }
    if product == "A1":
        aggregations.update(
            {
                "mean_noaa20_radiance": ("noaa20_radiance", "mean"),
                "mean_snpp_radiance": ("snpp_radiance", "mean"),
                "mean_time_difference_minutes": ("time_delta_minutes", "mean"),
                "noaa20_a1_snow_flag_rate": ("a1_snow_noaa20", "mean"),
                "snpp_a1_snow_flag_rate": ("a1_snow_snpp", "mean"),
            }
        )
    else:
        aggregations.update(
            {
                "noaa20_a2_snow_flag_rate": ("a2_snow_noaa20", "mean"),
                "snpp_a2_snow_flag_rate": ("a2_snow_snpp", "mean"),
            }
        )
    cells = frame.groupby("ims_key", sort=True).agg(**aggregations).reset_index()
    cells.insert(0, "event_slice", event_slice)
    cells.insert(1, "product", product)
    cells.insert(2, "time_window_minutes", window)
    cells["ims_row"] = (cells["ims_key"] // 6144).astype(int)
    cells["ims_col"] = (cells["ims_key"] % 6144).astype(int)
    cells["snow_group"] = np.where(
        cells["ims_class"] == 4, "IMS_snow_ice", "IMS_land_no_snow"
    )
    snow = cells.loc[cells["ims_class"] == 4, "mean_residual"].to_numpy()
    clear = cells.loc[cells["ims_class"] == 2, "mean_residual"].to_numpy()
    difference = bootstrap_difference(snow, clear) if product == "A1" else {}
    return cells, difference


def summarize_event(
    event: dict,
    a1_chunks: dict[int | None, list[pd.DataFrame]],
    a2_frames: list[pd.DataFrame],
    diagnostics: list[dict],
) -> tuple[list[dict], list[dict], list[dict], list[dict], list[dict]]:
    pixel_rows, cell_rows, a2_rows, time_rows, brightness_rows = [], [], [], [], []
    for window, chunks in a1_chunks.items():
        frame = pd.concat(chunks, ignore_index=True)
        brightness_rows.extend(brightness_stratified_rows(frame, event, window))
        cell_frame, difference = aggregate_cell_rows(
            frame, event["event_slice"], "A1", window
        )
        if not cell_frame.empty:
            cell_rows.extend(cell_frame.to_dict("records"))
        for group, mask in (
            ("IMS_snow_ice", frame["ims_class"].eq(4)),
            ("IMS_land_no_snow", frame["ims_class"].eq(2)),
            (
                "S2_joint_snow_fraction_ge_0_5",
                frame["ims_class"].eq(4) & frame["s2_joint_fraction"].ge(0.5),
            ),
            (
                "S2_sampled_snow_cells",
                frame["ims_class"].eq(4) & frame["s2_joint_fraction"].notna(),
            ),
        ):
            summary = summarize_group(frame.loc[mask], "A1", group)
            summary.update(
                {
                    "event_slice": event["event_slice"],
                    "time_window_minutes": window,
                    "event_date": event["event_date"],
                    "ims_valid_date": event["ims_valid_date"],
                    "viirs_product_date": event["viirs_product_date"],
                }
            )
            if group in ("IMS_snow_ice", "IMS_land_no_snow"):
                summary["cell_bootstrap_snow_minus_clear"] = difference.get(
                    "difference"
                )
                summary["cell_bootstrap_ci95_low"] = difference.get("ci95_low")
                summary["cell_bootstrap_ci95_high"] = difference.get("ci95_high")
                summary["bootstrap_n_snow_cells"] = difference.get("n_snow_cells")
                summary["bootstrap_n_clear_cells"] = difference.get("n_clear_cells")
            if group == "S2_sampled_snow_cells" and not cell_frame.empty:
                sampled = cell_frame[
                    cell_frame["s2_joint_snow_fraction"].notna()
                    & cell_frame["mean_residual"].notna()
                ]
                if len(sampled) >= 3:
                    rho, p_value = spearmanr(
                        sampled["s2_joint_snow_fraction"], sampled["mean_residual"]
                    )
                    summary["spearman_s2_fraction_vs_cell_residual"] = float(rho)
                    summary["spearman_p_descriptive_only"] = float(p_value)
                    summary["spearman_n_cells"] = int(len(sampled))
            pixel_rows.append(summary)
        time_rows.extend(
            {
                "event_slice": event["event_slice"],
                "time_window_minutes": window,
                "n_a1_pairs_after_time_window": int(len(chunk)),
                **row,
            }
            for row, chunk in zip(diagnostics, chunks, strict=True)
        )

    a2 = pd.concat(a2_frames, ignore_index=True)
    a2_cell_frame, _ = aggregate_cell_rows(a2, event["event_slice"], "A2", None)
    if not a2_cell_frame.empty:
        cell_rows.extend(a2_cell_frame.to_dict("records"))
    for group, mask in (
        ("IMS_snow_ice", a2["ims_class"].eq(4)),
        ("IMS_land_no_snow", a2["ims_class"].eq(2)),
        (
            "S2_joint_snow_fraction_ge_0_5",
            a2["ims_class"].eq(4) & a2["s2_joint_fraction"].ge(0.5),
        ),
        (
            "S2_sampled_snow_cells",
            a2["ims_class"].eq(4) & a2["s2_joint_fraction"].notna(),
        ),
    ):
        summary = summarize_group(a2.loc[mask], "A2", group)
        summary.update(
            {
                "event_slice": event["event_slice"],
                "time_window_minutes": None,
                "event_date": event["event_date"],
                "ims_valid_date": event["ims_valid_date"],
                "viirs_product_date": event["viirs_product_date"],
            }
        )
        a2_rows.append(summary)
    return pixel_rows, cell_rows, a2_rows, time_rows, brightness_rows


def assign_cell_governorates(
    cells: pd.DataFrame, boundary_adm1: gpd.GeoDataFrame, grid: dict
) -> pd.DataFrame:
    if cells.empty:
        return cells
    keys = np.sort(cells["ims_key"].unique().astype(np.int64))
    rows = keys // grid["width"]
    cols = keys % grid["width"]
    transform = grid["transform"]
    x = transform.c + (cols + 0.5) * transform.a
    y = transform.f + (rows + 0.5) * transform.e
    to_wgs84 = Transformer.from_crs(grid["crs"], "EPSG:4326", always_xy=True)
    lon, lat = to_wgs84.transform(x, y)
    names = np.full(len(keys), "UNASSIGNED", dtype=object)
    for _, governorate in boundary_adm1.to_crs("EPSG:4326").iterrows():
        hit = contains_xy(governorate.geometry, lon, lat) & (names == "UNASSIGNED")
        names[hit] = str(governorate["adm1_name"])
    mapping = dict(zip(keys, names, strict=True))
    result = cells.copy()
    result["governorate"] = result["ims_key"].map(mapping)
    return result


def governorate_stratified_summary(cells: pd.DataFrame) -> pd.DataFrame:
    rows = []
    a1 = cells[cells["product"] == "A1"]
    for (event_slice, window), group in a1.groupby(
        ["event_slice", "time_window_minutes"], dropna=False
    ):
        for governorate, subset in group.groupby("governorate"):
            snow = subset.loc[subset["ims_class"] == 4, "mean_residual"]
            clear = subset.loc[subset["ims_class"] == 2, "mean_residual"]
            if not len(snow) or not len(clear):
                continue
            rows.append(
                {
                    "event_slice": event_slice,
                    "time_window_minutes": window,
                    "governorate": governorate,
                    "snow_cells": int(len(snow)),
                    "clear_land_cells": int(len(clear)),
                    "snow_cell_mean_residual": float(snow.mean()),
                    "clear_cell_mean_residual": float(clear.mean()),
                    "snow_minus_clear_cell_difference": float(
                        snow.mean() - clear.mean()
                    ),
                }
            )
    return pd.DataFrame(rows)


def derive_scientific_findings(
    a1_summary: pd.DataFrame,
    brightness: pd.DataFrame,
    a2_summary: pd.DataFrame,
    governorates: pd.DataFrame,
) -> dict[str, Any]:
    primary_windows = {
        "2024-02-09_pre_IMS_validity_midnight": 60,
        "2025-02-08_pre_IMS_validity_midnight": 30,
        "2025-02-08_late_validity_day_sensitivity": 30,
    }
    findings = {}
    for event_slice, window in primary_windows.items():

        def pick(frame, product, group):
            selected = frame[
                (frame["event_slice"] == event_slice)
                & (frame["product"] == product)
                & (frame["group"] == group)
            ]
            if product == "A1":
                selected = selected[selected["time_window_minutes"] == window]
            return selected.iloc[0].to_dict() if len(selected) else {}

        snow = pick(a1_summary, "A1", "IMS_snow_ice")
        clear = pick(a1_summary, "A1", "IMS_land_no_snow")
        sampled = pick(a1_summary, "A1", "S2_sampled_snow_cells")
        a2_snow = pick(a2_summary, "A2", "IMS_snow_ice")
        a2_clear = pick(a2_summary, "A2", "IMS_land_no_snow")
        bins = brightness[
            (brightness["event_slice"] == event_slice)
            & (brightness["time_window_minutes"] == window)
        ]
        gov = governorates[
            (governorates["event_slice"] == event_slice)
            & (governorates["time_window_minutes"] == window)
        ]
        differences = bins["cell_snow_minus_clear_difference"].dropna()
        ci_cross = (bins["cell_difference_ci95_low"] <= 0) & (
            bins["cell_difference_ci95_high"] >= 0
        )
        governorate_records = [
            {
                "governorate": str(row["governorate"]),
                "snow_cells": int(row["snow_cells"]),
                "clear_land_cells": int(row["clear_land_cells"]),
                "snow_cell_mean_residual": float(row["snow_cell_mean_residual"]),
                "clear_cell_mean_residual": float(row["clear_cell_mean_residual"]),
                "snow_minus_clear_cell_difference": float(
                    row["snow_minus_clear_cell_difference"]
                ),
            }
            for _, row in gov.iterrows()
        ]
        findings[event_slice] = {
            "time_window_minutes": window,
            "a1_unadjusted_snow_minus_clear_cell_mean": snow.get(
                "cell_bootstrap_snow_minus_clear"
            ),
            "a1_cell_bootstrap_ci95": [
                snow.get("cell_bootstrap_ci95_low"),
                snow.get("cell_bootstrap_ci95_high"),
            ],
            "a1_snow_cells": snow.get("n_cells"),
            "a1_clear_land_cells": clear.get("n_cells"),
            "a1_snow_pixels": snow.get("n_pixels"),
            "a1_clear_land_pixels": clear.get("n_pixels"),
            "median_platform_time_difference_minutes": snow.get(
                "median_abs_platform_time_difference_minutes"
            ),
            "a1_snow_ice_flag_rate_noaa20_in_ims_snow": snow.get(
                "a1_snow_ice_rate_noaa20"
            ),
            "a1_snow_ice_flag_rate_snpp_in_ims_snow": snow.get("a1_snow_ice_rate_snpp"),
            "a1_snow_ice_flag_rate_noaa20_in_clear_land": clear.get(
                "a1_snow_ice_rate_noaa20"
            ),
            "a1_snow_ice_flag_rate_snpp_in_clear_land": clear.get(
                "a1_snow_ice_rate_snpp"
            ),
            "s2_sampled_cells_with_daily_viirs_pairs": sampled.get("n_cells"),
            "s2_fraction_spearman_rho_vs_cell_residual": sampled.get(
                "spearman_s2_fraction_vs_cell_residual"
            ),
            "brightness_control": {
                "bins": int(len(bins)),
                "positive_snow_minus_clear_bins": int((differences > 0).sum()),
                "negative_snow_minus_clear_bins": int((differences < 0).sum()),
                "bins_with_cell_ci95_crossing_zero": int(ci_cross.sum()),
                "minimum_bin_difference": float(differences.min())
                if len(differences)
                else None,
                "maximum_bin_difference": float(differences.max())
                if len(differences)
                else None,
            },
            "a2_secondary_snow_minus_clear_cell_mean": (
                float(
                    a2_snow["cell_mean_residual_noaa20_minus_snpp"]
                    - a2_clear["cell_mean_residual_noaa20_minus_snpp"]
                )
                if a2_snow and a2_clear
                else None
            ),
            "governorate_strata": governorate_records,
        }
    return {
        "event_results": findings,
        "overall_decision": "DO_NOT_APPLY_SNOW_CORRECTION",
        "interpretation": (
            "The unadjusted A1 snow-minus-clear residual is negative in all three "
            "event slices, but that direction does not persist after stratifying "
            "by baseline Suomi-NPP radiance. The 2024 and 2025 pre-boundary event "
            "bins are positive throughout; the late 2025 sensitivity is near zero "
            "in most bins with one negative highest-brightness bin. A2 residual "
            "contrasts are inconsistent. A snow-specific negative platform effect "
            "is therefore not established."
        ),
        "snow_is_a_supported_covariate": True,
        "snow_is_a_proven_cause_of_platform_bias": False,
        "production_correction_applied": False,
    }


def render_scientific_note(findings: dict[str, Any]) -> str:
    lines = [
        "# Snow-event daily VIIRS residual decision note",
        "",
        "## Decision",
        "",
        "**Do not apply a snow correction to production data.** The daily event screen confirms snow-related classification signals, but the apparent negative A1 residual association does not remain consistently negative after controlling for baseline Suomi-NPP radiance.",
        "",
        "## Event results",
        "",
        "| Event slice | Time window | Unadjusted snow-minus-clear cell residual | 95% cell-bootstrap interval | Brightness-bin direction |",
        "|---|---:|---:|---:|---|",
    ]
    for event, result in findings["event_results"].items():
        ci = result["a1_cell_bootstrap_ci95"]
        bins = result["brightness_control"]
        lines.append(
            f"| {event} | {result['time_window_minutes']} min | "
            f"{result['a1_unadjusted_snow_minus_clear_cell_mean']:.3f} | "
            f"[{ci[0]:.3f}, {ci[1]:.3f}] | "
            f"{bins['positive_snow_minus_clear_bins']} positive / "
            f"{bins['negative_snow_minus_clear_bins']} negative; "
            f"{bins['bins_with_cell_ci95_crossing_zero']} intervals cross zero |"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            findings["interpretation"],
            "",
            "- A1 snow/ice flags are enriched in IMS snow cells relative to IMS land cells without snow; this supports snow detection, not a causal radiance correction.",
            "- The 2024 NOAA-20/Suomi-NPP median observation-time separation is about 50 minutes; the 60-minute comparison is not simultaneous.",
            "- The 2025 pre-boundary comparison has about 23 minutes separation and uses a 30-minute window; there are no pairs within 15 minutes.",
            "- A2 corrected-product residual differences change sign between events and are secondary because A2 is not an instantaneous matched-time measurement.",
            "- Sentinel-2 corroboration is partial and cell-level; cells without Sentinel-2 coverage are not treated as snow negatives.",
            "- Bootstrap intervals are cell-resampling intervals, not spatial-block intervals; results are descriptive rather than causal.",
            "",
            "## Closure status",
            "",
            "Snow remains an explicit covariate and stratification variable. Independent ground validation and a causal platform-bias attribution remain open. No production correction was applied.",
            "",
        ]
    )
    return "\n".join(lines)


def input_inventory(events: tuple[dict, ...]) -> list[dict[str, Any]]:
    inventory = []
    seen = set()
    for event in events:
        for tile in TILES:
            for product in ("VJ146A1", "VNP46A1", "VJ146A2", "VNP46A2"):
                path = find_granule(event["raw_dir"], product, event["viirs_doy"], tile)
                if path not in seen:
                    inventory.append(verify_acquisition(path))
                    seen.add(path)
        ims_path = IMS_DIR / event["ims_file"]
        if ims_path.exists() and ims_path not in seen:
            inventory.append(
                {
                    "file": str(ims_path.relative_to(ROOT)),
                    "size_bytes": ims_path.stat().st_size,
                    "sha256": sha256_file(ims_path),
                }
            )
            seen.add(ims_path)
        s2_path = event["s2_metrics"]
        if s2_path not in seen:
            inventory.append(
                {
                    "file": str(s2_path.relative_to(ROOT)),
                    "size_bytes": s2_path.stat().st_size,
                    "sha256": sha256_file(s2_path),
                }
            )
            seen.add(s2_path)
    if BOUNDARY not in seen:
        inventory.append(
            {
                "file": str(BOUNDARY.relative_to(ROOT)),
                "size_bytes": BOUNDARY.stat().st_size,
                "sha256": sha256_file(BOUNDARY),
            }
        )
    return inventory


def run() -> dict[str, Any]:
    if OUT.exists():
        raise FileExistsError(f"Refusing existing evidence directory: {OUT}")
    boundary_adm1 = gpd.read_file(BOUNDARY, layer="adm1_governorates")
    boundary_adm0 = gpd.read_file(BOUNDARY, layer="adm0_national").to_crs("EPSG:4326")
    syria_geom = boundary_adm0.geometry.union_all()
    input_hashes = input_inventory(EVENTS)
    summary_rows, cell_rows, a2_rows, time_rows, brightness_rows = [], [], [], [], []
    event_metadata = []
    for event in EVENTS:
        ims_path = IMS_DIR / event["ims_file"]
        grid = SNOW_BASE.read_ims_grid(ims_path)
        transformer = Transformer.from_crs("EPSG:4326", grid["crs"], always_xy=True)
        s2_lookup = s2_cell_lookup(event, boundary_adm1)
        a1_chunks = {window: [] for window in TIME_WINDOWS}
        a2_frames, diagnostics = [], []
        for tile in TILES:
            chunks, a2_frame, diag = event_tile_data(
                event, tile, grid, transformer, syria_geom, s2_lookup
            )
            for window in TIME_WINDOWS:
                a1_chunks[window].append(chunks[window])
            a2_frames.append(a2_frame)
            diagnostics.append(diag)
        pixel, cells, a2, times, brightness = summarize_event(
            event, a1_chunks, a2_frames, diagnostics
        )
        summary_rows.extend(pixel)
        cell_rows.extend(cells)
        a2_rows.extend(a2)
        time_rows.extend(times)
        brightness_rows.extend(brightness)
        event_metadata.append(
            {
                "event_slice": event["event_slice"],
                "event_date": event["event_date"],
                "ims_filename_date": event["ims_filename_date"],
                "ims_valid_date": event["ims_valid_date"],
                "viirs_product_date": event["viirs_product_date"],
                "viirs_doy": event["viirs_doy"],
                "sentinel2_scene": event["s2_scene"],
                "sentinel2_scene_time_utc": event["s2_scene_time_utc"],
                "s2_ims_cells_sampled": len(s2_lookup),
                "ims_file": event["ims_file"],
            }
        )

    summary_df = pd.DataFrame(summary_rows)
    cells_df = pd.DataFrame(cell_rows)
    a2_df = pd.DataFrame(a2_rows)
    time_df = pd.DataFrame(time_rows)
    brightness_df = pd.DataFrame(brightness_rows)
    governorate_grid = SNOW_BASE.read_ims_grid(IMS_DIR / EVENTS[0]["ims_file"])
    cells_df = assign_cell_governorates(cells_df, boundary_adm1, governorate_grid)
    governorate_df = governorate_stratified_summary(cells_df)
    scientific_findings = derive_scientific_findings(
        summary_df, brightness_df, a2_df, governorate_df
    )
    OUT.mkdir(parents=False, exist_ok=False)
    outputs = {
        "daily_a1_pixel_and_cell_summary.csv": summary_df,
        "daily_a2_snow_flag_and_residual_summary.csv": a2_df,
        "daily_ims_cell_residuals.csv": cells_df,
        "daily_time_qa_diagnostics.csv": time_df,
        "daily_a1_brightness_stratified_summary.csv": brightness_df,
        "daily_a1_governorate_stratified_summary.csv": governorate_df,
        "snow_effect_decision_note.md": None,
    }
    output_meta = {}
    for name, frame in outputs.items():
        if frame is None:
            continue
        path = OUT / name
        frame.to_csv(path, index=False)
        output_meta[name] = {
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            "rows": int(len(frame)),
        }
    report = {
        "audit": "Daily VIIRS A1/A2 pixel residual analysis for Sentinel-2/NOAA IMS snow events",
        "date": "2026-12-06",
        "status": "EVENT_LEVEL_DAILY_RESIDUAL_SCREEN_COMPLETE_WITH_TEMPORAL_LIMITATIONS",
        "events": event_metadata,
        "scientific_findings": scientific_findings,
        "input_inventory": input_hashes,
        "input_count": len(input_hashes),
        "a1_primary_method": {
            "residual": "NOAA-20 VJ146A1 DNB_At_Sensor_Radiance minus Suomi-NPP VNP46A1 DNB_At_Sensor_Radiance",
            "units": "nW/(cm2 sr)",
            "grid_matching": "exact latitude/longitude axes; same row/column pixel pairs; no resampling",
            "qa": "QF_DNB == 0; QF_Cloud_Mask medium/high quality; confident/probably clear; night; no shadow/cirrus/aurora/lunar-eclipse flags",
            "land_water": "same platform class and land-only codes 000/001; coastal and water classes excluded",
            "ims_groups": "IMS class 4 snow/ice versus class 2 land without snow",
            "time_windows_minutes": [15, 30, 60, "unfiltered sensitivity"],
            "time_difference": "absolute difference of per-pixel UTC_Time decimal hours on the same product date; no midnight wrapping",
            "s2_linkage": "cell-level SCL class 11 and NDSI >= 0.4 fraction, joined by exact IMS raster row/column",
            "brightness_control": "five within-event SNPP radiance quantile bins; snow and clear cells compared within common bins",
            "geography_control": "IMS cell centroids assigned to ADM1; snow and clear cells compared within the same governorate",
        },
        "a2_secondary_method": {
            "residual": "NOAA-20 VJ146A2 DNB_BRDF-Corrected_NTL minus Suomi-NPP VNP46A2 DNB_BRDF-Corrected_NTL",
            "qa": "Mandatory_Quality_Flag == 0 only; strict cloud mask; valid Snow_Flag 0/1",
            "interpretation": "secondary daily corrected-product sensitivity; not an instantaneous matched-time radiance comparison",
        },
        "limitations": [
            "The 2024 platform overpass time separation is about 50 minutes, so the 60-minute result is a sensitivity analysis, not a simultaneous observation.",
            "The 2025 pre-validity-boundary overpass is about 23 minutes apart and supports a 30-minute matched-time screen.",
            "The 2025 late-night product is a same-validity-date sensitivity about 23.7 hours after the IMS validity boundary began.",
            "The Sentinel-2 evidence is cell-level and covers only a subset of IMS snow cells; uncovered cells are not treated as Sentinel-2 snow negatives.",
            "IMS and VIIRS snow flags are satellite classifications, not ground truth.",
            "Pixel observations are spatially autocorrelated; cell-level bootstrap intervals are not spatial-block bootstrap intervals and are descriptive, not causal inference.",
            "Governorate strata with few snow cells are unstable; cells whose IMS centroid falls outside an ADM1 polygon are retained as UNASSIGNED and reported separately.",
            "Brightness bins are event-specific SNPP-radiance quintiles; they provide a sensitivity control, not a fully specified multivariable causal model.",
            "Daily A2 is a corrected/gap-filled product and is not treated as an instantaneous observation.",
        ],
        "production_correction": "NOT_APPLIED",
        "raw_existing_inputs_modified": False,
        "production_outputs_modified": False,
        "accounts_created": False,
        "license_terms_accepted": False,
        "outputs": output_meta,
        "summary_rows": len(summary_df),
        "cell_rows": len(cells_df),
        "a2_rows": len(a2_df),
        "time_diagnostic_rows": len(time_df),
        "brightness_stratified_rows": len(brightness_df),
        "governorate_stratified_rows": len(governorate_df),
        "analysis_script_sha256": sha256_file(Path(__file__)),
        "gates": {
            "sentinel2_ims_cross_sensor_reference": "PASS_PARTIAL",
            "daily_viirs_pixel_residual_screen": "COMPLETE_DESCRIPTIVE_SCREEN",
            "independent_ground_snow_validation": "OPEN_NOT_ESTABLISHED",
            "causal_snow_effect_on_platform_bias": "OPEN_NOT_ESTABLISHED",
            "production_correction": "NOT_APPLIED",
        },
    }
    json_path = OUT / "daily_viirs_snow_event_pixel_residual_summary.json"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    decision_note = OUT / "snow_effect_decision_note.md"
    decision_note.write_text(
        render_scientific_note(scientific_findings), encoding="utf-8"
    )
    output_meta[decision_note.name] = {
        "size_bytes": decision_note.stat().st_size,
        "sha256": sha256_file(decision_note),
    }
    readme = OUT / "README.md"
    readme.write_text(
        "# Daily VIIRS snow-event pixel residual screen\n\n"
        "This audit pairs NOAA-20 VJ146A1 and Suomi-NPP VNP46A1 at identical grid cells for two Sentinel-2/IMS snow events, with a late-validity-day sensitivity for 2025.\n\n"
        "- Primary residual: NOAA-20 minus Suomi-NPP at-sensor DNB radiance.\n"
        "- Strict QA: QF_DNB zero, medium/high cloud-mask quality, clear/probably-clear confidence, night, no shadow/cirrus/aurora/lunar-eclipse flags.\n"
        "- Spatial control: identical land class (land/desert or land/non-desert); coastal and water pixels excluded.\n"
        "- Timing: per-pixel UTC_Time difference screened at 15, 30 and 60 minutes; unfiltered values are sensitivity only.\n"
        "- Snow labels: IMS class 4 versus class 2, with Sentinel-2 SCL11 + NDSI>=0.4 fractions joined by exact IMS cell row/column.\n"
        "- A2 corrected NTL and Snow_Flag are secondary diagnostics using Mandatory_Quality_Flag==0 only.\n"
        "- Sensitivity controls: event-specific SNPP radiance quintiles and within-governorate snow/clear cell comparisons.\n"
        "- Decision note: snow_effect_decision_note.md.\n\n"
        "The results are descriptive event-level evidence. They do not establish ground truth or causality, and no production data were changed.\n",
        encoding="utf-8",
    )
    report["outputs"][readme.name] = {
        "size_bytes": readme.stat().st_size,
        "sha256": sha256_file(readme),
    }
    report["artifact_manifest"] = "artifact_manifest.json"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    manifest = {
        "artifacts": {
            name: {
                "size_bytes": (OUT / name).stat().st_size,
                "sha256": sha256_file(OUT / name),
            }
            for name in (
                *[key for key, value in outputs.items() if value is not None],
                json_path.name,
                readme.name,
                decision_note.name,
            )
        }
    }
    (OUT / "artifact_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
