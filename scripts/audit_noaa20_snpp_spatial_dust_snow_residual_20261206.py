#!/usr/bin/env python3
"""Spatially collocate monthly NOAA-20/SNPP residuals with MOD10A1F snow and MCD19A2 aerosol.
Read-only science audit. Raw and production data are never modified.
"""

from __future__ import annotations
import csv
import datetime as dt
import hashlib
import json
import math
import re
import statistics
from pathlib import Path
import h5py
import numpy as np
from pyhdf.SD import SD, SDC
from pyproj import CRS, Transformer
import geopandas as gpd
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.ops import unary_union
from scipy.stats import pearsonr, spearmanr

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PAIR_DIR = CLOSURE / "noaa20_syria_polygon_subsets_2023_01_2025_05_2026_12_05"
SNPP_DIR = ROOT / "data/raw/rasters"
SNOW_DIR = ROOT / "data/raw/snow/mod10a1f_daily_2023_2025"
AOD_DIR = ROOT / "data/raw/aerosol/mcd19a2_8day_sample_2023_2025"
OUT = CLOSURE / "noaa20_snpp_spatial_dust_snow_residual_2026_12_06_adm1_complete"
TILES = ("h21v05", "h22v05")
MODIS_TILES = ("h20v05", "h21v05")
STRICT_EXCLUDE_BITS = (1 << 1) | (1 << 2) | (1 << 5) | (1 << 7)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_ymd_from_doy(value: str) -> dt.date:
    return dt.datetime.strptime(value, "%Y%j").date()


def parse_grid_metadata(hdf: SD) -> dict:
    raw = hdf.attributes().get("StructMetadata.0", "")
    if isinstance(raw, bytes):
        raw = raw.decode("ascii", "replace")

    def pair(name: str) -> tuple[float, float]:
        m = re.search(rf"{name}=\(([^,]+),([^\)]+)\)", raw)
        if not m:
            raise ValueError(f"Missing {name} in HDF4 grid metadata")
        return float(m.group(1)), float(m.group(2))

    ulx, uly = pair("UpperLeftPointMtrs")
    lrx, lry = pair("LowerRightMtrs")
    xd = int(re.search(r"XDim=(\d+)", raw).group(1))
    yd = int(re.search(r"YDim=(\d+)", raw).group(1))
    if "GCTP_SNSOID" not in raw or xd <= 0 or yd <= 0:
        raise ValueError("Expected a valid MODIS sinusoidal grid")
    return {
        "ulx": ulx,
        "uly": uly,
        "lrx": lrx,
        "lry": lry,
        "x_dim": xd,
        "y_dim": yd,
        "x_res": (lrx - ulx) / xd,
        "y_res": (uly - lry) / yd,
    }


def decode_aod(qa: np.ndarray, aod: np.ndarray, qa_attrs: dict, aod_attrs: dict):
    qfill = int(qa_attrs.get("_FillValue", 0))
    qmin, qmax = map(int, qa_attrs.get("valid_range", [1, 65535]))
    fill = int(aod_attrs.get("_FillValue", -28672))
    amin, amax = map(int, aod_attrs.get("valid_range", [-100, 6000]))
    q = qa.astype(np.uint16, copy=False)
    cloud = q & 7
    surface = (q >> 3) & 3
    adjacency = (q >> 5) & 7
    aod_qa = (q >> 8) & 15
    glint = (q >> 12) & 1
    model = (q >> 13) & 3
    qvalid = (q != qfill) & (q >= qmin) & (q <= qmax)
    av = (aod != fill) & (aod >= amin) & (aod <= amax)
    strict = (
        qvalid
        & (aod_qa == 0)
        & (cloud == 1)
        & (surface == 0)
        & (adjacency == 0)
        & (glint == 0)
        & av
    )
    return strict, model == 2, float(aod_attrs.get("scale_factor", 0.001))


def snow_masks(current, persistence, basic_qa, flags):
    direct = (
        (persistence == 0) & (current <= 100) & (basic_qa <= 2) & ((flags & 1) == 0)
    )
    strict = direct & ((flags & STRICT_EXCLUDE_BITS) == 0)
    return direct, strict, (current > 0)


def metric(values: np.ndarray) -> dict:
    x = np.asarray(values, dtype=np.float64)
    x = x[np.isfinite(x)]
    if not x.size:
        return {"n": 0, "bias": None, "mae": None, "rmse": None, "median": None}
    return {
        "n": int(x.size),
        "bias": float(x.mean()),
        "mae": float(np.abs(x).mean()),
        "rmse": float(np.sqrt(np.mean(x * x))),
        "median": float(np.median(x)),
    }


def build_maps(lat: np.ndarray, lon: np.ndarray, target_tile: str, modis_grid: dict):
    lon2, lat2 = np.meshgrid(lon, lat)
    x, y = TRANSFORMER.transform(lon2, lat2)
    maps = {}
    for mt in MODIS_TILES:
        g = modis_grid[mt]
        row = np.floor((g["uly"] - y) / g["y_res"]).astype(np.int32)
        col = np.floor((x - g["ulx"]) / g["x_res"]).astype(np.int32)
        mask = (row >= 0) & (row < g["y_dim"]) & (col >= 0) & (col < g["x_dim"])
        maps[mt] = {
            "row": row,
            "col": col,
            "mask": mask,
            "flat": np.flatnonzero(mask),
            "rows": row[mask],
            "cols": col[mask],
        }
    covered = sum(int(v["mask"].sum()) for v in maps.values())
    if covered != lat2.size:
        raise ValueError(
            f"{target_tile}: MODIS mapping covers {covered}/{lat2.size} target pixels"
        )
    if np.any(maps[MODIS_TILES[0]]["mask"] & maps[MODIS_TILES[1]]["mask"]):
        raise ValueError("Overlapping MODIS source tile mappings")
    return maps


def crop_bounds(mapping: dict) -> tuple[int, int, int, int]:
    r, c = mapping["rows"], mapping["cols"]
    if not r.size:
        raise ValueError("Empty MODIS tile mapping")
    return int(r.min()), int(r.max()) + 1, int(c.min()), int(c.max()) + 1


def read_2d_crop(hdf: SD, name: str, bounds: tuple[int, int, int, int]) -> np.ndarray:
    r0, r1, c0, c1 = bounds
    return hdf.select(name).get(start=(r0, c0), count=(r1 - r0, c1 - c0))


def load_pair(rec: dict, windows: dict, snpp_inventory: dict):
    npz_path = ROOT / rec["path"]
    if sha256(npz_path) != rec["sha256"]:
        raise ValueError(f"NOAA-20 NPZ hash mismatch: {npz_path.name}")
    with np.load(npz_path, allow_pickle=False) as z:
        noaa = {k: z[k] for k in z.files}
    snpp_path = SNPP_DIR / rec["snpp_comparison_granule_id"]
    expected_size = snpp_inventory[snpp_path.name]
    if not snpp_path.is_file() or snpp_path.stat().st_size != expected_size:
        raise ValueError(f"SNPP HDF5 missing or size mismatch: {snpp_path.name}")
    w = windows[rec["tile"]]
    sl = (
        slice(w["row_start"], w["row_end"] + 1),
        slice(w["col_start"], w["col_end"] + 1),
    )
    with h5py.File(snpp_path, "r") as h:
        g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
        snpp = {
            k: g[k][sl]
            for k in (
                "AllAngle_Composite_Snow_Free",
                "AllAngle_Composite_Snow_Free_Quality",
                "Land_Water_Mask",
                "DNB_Platform",
            )
        }
    shape = noaa["AllAngle_Composite_Snow_Free"].shape
    if any(v.shape != shape for v in snpp.values()) or any(
        v.shape != shape for v in noaa.values()
    ):
        raise ValueError(f"Paired shape mismatch: {rec['month']} {rec['tile']}")
    if not np.all(noaa["DNB_Platform"] == 1) or not np.all(snpp["DNB_Platform"] == 0):
        raise ValueError(f"Platform code mismatch: {rec['month']} {rec['tile']}")
    nr = noaa["AllAngle_Composite_Snow_Free"]
    sr = snpp["AllAngle_Composite_Snow_Free"]
    valid = (
        np.isfinite(nr)
        & (nr >= 0)
        & (nr != -999.9)
        & np.isfinite(sr)
        & (sr >= 0)
        & (sr != -999.9)
    )
    qa0 = (
        valid
        & (noaa["AllAngle_Composite_Snow_Free_Quality"] == 0)
        & (snpp["AllAngle_Composite_Snow_Free_Quality"] == 0)
    )
    lwm = (noaa["Land_Water_Mask"] == snpp["Land_Water_Mask"]) & np.isin(
        noaa["Land_Water_Mask"], [0, 1, 2, 3, 5]
    )
    strict = qa0 & lwm
    return {
        "diff": nr.astype(np.float32) - sr.astype(np.float32),
        "valid": valid,
        "qa0": qa0,
        "strict": strict,
        "shape": shape,
        "valid_n": int(valid.sum()),
        "qa0_n": int(qa0.sum()),
        "strict_n": int(strict.sum()),
    }


def rasterize_adm1_mask(geometries, tile: str, window: dict, shape: tuple[int, int]):
    """Use the project-standard ADM1 pixel-center rasterization on the VIIRS lat/lon grid."""
    step = 10.0 / 2400.0
    longitude_origin = 30.0 if tile == "h21v05" else 40.0
    transform = from_origin(
        longitude_origin + window["col_start"] * step,
        40.0 - window["row_start"] * step,
        step,
        step,
    )
    shapes = [(geometry, 1) for geometry in geometries]
    return rasterize(
        shapes,
        out_shape=shape,
        transform=transform,
        fill=0,
        dtype="uint8",
        all_touched=False,
    ).astype(bool)


def load_syria_adm1_masks(windows: dict, shapes: dict):
    boundary = ROOT / "data/processed/boundaries/syria_adm.gpkg"
    adm0 = gpd.read_file(boundary, layer="adm0_national")
    adm1 = gpd.read_file(boundary, layer="adm1_governorates")
    if len(adm0) != 1 or len(adm1) != 14:
        raise ValueError("Syria ADM0/ADM1 boundary feature counts are not 1/14")
    if str(adm0.crs).upper() != "EPSG:4326" or str(adm1.crs).upper() != "EPSG:4326":
        raise ValueError("Syria ADM boundary CRS must be EPSG:4326")
    if not adm0.geometry.is_valid.all() or not adm1.geometry.is_valid.all():
        raise ValueError("Invalid Syria ADM boundary geometry")
    union = unary_union(adm1.geometry)
    delta = float(union.symmetric_difference(adm0.geometry.iloc[0]).area)
    if delta > 1e-10:
        raise ValueError(f"ADM1 union does not reconcile to ADM0: {delta}")
    masks = {}
    mask_hashes = {}
    for tile in TILES:
        mask = rasterize_adm1_mask(adm1.geometry, tile, windows[tile], shapes[tile])
        saved_path = PAIR_DIR / "masks" / f"governorate_mask_{tile}.npy"
        saved = np.load(saved_path, allow_pickle=False)
        if saved.shape != shapes[tile] or not np.array_equal(saved > 0, mask):
            raise ValueError(
                f"Acquisition-time ADM1 mask does not match independent rasterization: {tile}"
            )
        masks[tile] = mask
        mask_hashes[tile] = sha256(saved_path)
    total = int(sum(mask.sum() for mask in masks.values()))
    if total != 1_070_304:
        raise ValueError(f"Unexpected complete Syria ADM1 pixel-center count: {total}")
    return masks, sha256(boundary), total, mask_hashes


def snow_exposure_bins(
    fraction: np.ndarray, strict_valid: np.ndarray, min_valid: int = 2
):
    """Return stable four-bin snow exposure masks; require >=2 valid sample dates."""
    eligible = (strict_valid >= min_valid) & np.isfinite(fraction)
    return {
        "zero": eligible & (fraction == 0),
        "occasional": eligible & (fraction > 0) & (fraction <= 0.25),
        "recurrent": eligible & (fraction > 0.25) & (fraction <= 0.5),
        "frequent": eligible & (fraction > 0.5),
    }


def mapping_coverage(grid_rows: list[dict]):
    """Combine source-tile pieces per VIIRS tile/product; partial pieces are expected."""
    totals = {}
    for row in grid_rows:
        key = (row["viirs_tile"], row["source_product"])
        acc = totals.setdefault(key, {"target": int(row["target_pixels"]), "mapped": 0})
        if acc["target"] != int(row["target_pixels"]):
            raise ValueError(f"Inconsistent target shape for mapping group {key}")
        acc["mapped"] += int(row["mapped_pixels"])
    return all(v["mapped"] == v["target"] for v in totals.values()), {
        f"{k[0]}:{k[1]}": v for k, v in totals.items()
    }


def aggregate_aod_cells(
    vtile: str,
    month: str,
    maps: dict,
    pair: dict,
    mcd_index: dict,
    syria_mask: np.ndarray,
):
    vectors = {
        "aod": [],
        "residual": [],
        "dust": [],
        "dust_n": [],
        "aod_n": [],
        "resid_n": [],
    }
    total_orbits = total_strict = total_dust = 0
    sample_dates = sorted(
        {
            datekey
            for (datekey, _tile) in mcd_index
            if parse_ymd_from_doy(datekey).strftime("%Y-%m") == month
        }
    )
    if len(sample_dates) != 4:
        raise ValueError(
            f"Expected four MCD19A2 sample dates for {month}; found {len(sample_dates)}"
        )
    for mt in MODIS_TILES:
        mp = maps[mt]
        if not mp["flat"].size:
            continue
        cell_ids, inverse = np.unique(
            mp["rows"] * 1200 + mp["cols"], return_inverse=True
        )
        cell_rows, cell_cols = cell_ids // 1200, cell_ids % 1200
        target_flat = mp["flat"]
        diff = pair["diff"].ravel()[target_flat]
        strict_pixel = (
            pair["strict"].ravel()[target_flat] & syria_mask.ravel()[target_flat]
        )
        resid_sum = np.bincount(
            inverse[strict_pixel], weights=diff[strict_pixel], minlength=cell_ids.size
        )
        resid_n = np.bincount(inverse[strict_pixel], minlength=cell_ids.size).astype(
            np.int32
        )
        aod_sum = np.zeros(cell_ids.size, dtype=np.float64)
        aod_n = np.zeros(cell_ids.size, dtype=np.uint16)
        dust_n = np.zeros(cell_ids.size, dtype=np.uint16)
        r0, r1 = int(cell_rows.min()), int(cell_rows.max()) + 1
        c0, c1 = int(cell_cols.min()), int(cell_cols.max()) + 1
        for datekey in sample_dates:
            path = mcd_index[(datekey, mt)]
            h = SD(str(path), SDC.READ)
            ad = h.select("Optical_Depth_055")
            qd = h.select("AOD_QA")
            n_orbits = int(ad.info()[2][0])
            if tuple(qd.info()[2]) != tuple(ad.info()[2]):
                h.end()
                raise ValueError(f"AOD/QA shape mismatch: {path.name}")
            aod_crop = ad.get(start=(0, r0, c0), count=(n_orbits, r1 - r0, c1 - c0))
            qa_crop = qd.get(start=(0, r0, c0), count=(n_orbits, r1 - r0, c1 - c0))
            aa, qa_attrs = ad.attributes(), qd.attributes()
            h.end()
            rr, cc = cell_rows - r0, cell_cols - c0
            for orbit in range(n_orbits):
                av = aod_crop[orbit, rr, cc]
                qv = qa_crop[orbit, rr, cc]
                strict_aod, dust_model, scale = decode_aod(qv, av, qa_attrs, aa)
                aod_sum[strict_aod] += av[strict_aod].astype(np.float64) * scale
                aod_n[strict_aod] += 1
                dust_n[strict_aod & dust_model] += 1
                total_orbits += 1
                total_strict += int(strict_aod.sum())
                total_dust += int((strict_aod & dust_model).sum())
        good = (resid_n >= 2) & (aod_n >= 2)
        if good.any():
            vectors["aod"].append(aod_sum[good] / aod_n[good])
            vectors["residual"].append(resid_sum[good] / resid_n[good])
            vectors["dust"].append(dust_n[good] > 0)
            vectors["dust_n"].append(dust_n[good])
            vectors["aod_n"].append(aod_n[good])
            vectors["resid_n"].append(resid_n[good])
    if not vectors["aod"]:
        return {
            "month": month,
            "tile": vtile,
            "mcd_sample_dates": len(sample_dates),
            "valid_cells": 0,
            "spearman_rho": None,
            "pearson_r": None,
            "dust_cells": 0,
            "dust_bias": None,
            "non_dust_bias": None,
            "strict_aod_orbit_records": total_strict,
            "dust_model_records": total_dust,
            "orbit_layers_examined": total_orbits,
        }
    aod = np.concatenate(vectors["aod"])
    residual = np.concatenate(vectors["residual"])
    dust = np.concatenate(vectors["dust"])
    an = np.concatenate(vectors["aod_n"])
    rn = np.concatenate(vectors["resid_n"])
    n = aod.size
    take = np.linspace(0, n - 1, min(n, 50000), dtype=np.int64)
    rho = (
        float(spearmanr(aod[take], residual[take]).statistic) if take.size > 2 else None
    )
    pearson = (
        float(pearsonr(aod[take], residual[take]).statistic) if take.size > 2 else None
    )
    dust_bias = float(residual[dust].mean()) if dust.any() else None
    non_dust_bias = float(residual[~dust].mean()) if (~dust).any() else None
    return {
        "month": month,
        "tile": vtile,
        "mcd_sample_dates": len(sample_dates),
        "valid_cells": int(n),
        "correlation_sample_n": int(take.size),
        "spearman_rho": rho,
        "pearson_r": pearson,
        "mean_aod055": float(aod.mean()),
        "mean_cell_residual": float(residual.mean()),
        "dust_cells": int(dust.sum()),
        "non_dust_cells": int((~dust).sum()),
        "dust_bias": dust_bias,
        "non_dust_bias": non_dust_bias,
        "dust_minus_non_dust_bias": (dust_bias - non_dust_bias)
        if dust_bias is not None and non_dust_bias is not None
        else None,
        "strict_aod_orbit_records": total_strict,
        "dust_model_records": total_dust,
        "dust_model_record_share_pct": 100 * total_dust / total_strict
        if total_strict
        else None,
        "median_aod_observations_per_cell": float(np.median(an)),
        "median_residual_500m_pixels_per_cell": float(np.median(rn)),
        "orbit_layers_examined": total_orbits,
    }


def main():
    if OUT.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing evidence directory: {OUT}"
        )
    pair_meta = json.loads(
        (PAIR_DIR / "noaa20_syria_monthly_subsets_2023_01_2025_05.json").read_text(
            encoding="utf-8"
        )
    )
    windows = pair_meta["coverage"]["tile_windows"]
    inventory_path = (
        CLOSURE
        / "black_marble_cross_platform_inventory_2026_12_05_v10/snpp_vnp46a3_local_file_inventory.csv"
    )
    with inventory_path.open(encoding="utf-8-sig", newline="") as f:
        inv = {Path(r["file"]).name: int(r["size_bytes"]) for r in csv.DictReader(f)}
    pair_records = pair_meta["acquisition"]["files"]
    if len(pair_records) != 58:
        raise ValueError(
            f"Expected 58 paired monthly subsets, found {len(pair_records)}"
        )
    pair_by = {(r["month"], r["tile"]): r for r in pair_records}
    # Index daily MOD10A1F and 8-day MCD19A2 granules by acquisition date and sinusoidal tile.
    snow_index, mcd_index = {}, {}
    for p in SNOW_DIR.glob("MOD10A1F.A*.hdf"):
        m = re.search(r"MOD10A1F\.A(\d{7})\.(h\d{2}v\d{2})\.", p.name)
        if m:
            snow_index[(m.group(1), m.group(2))] = p
    for p in AOD_DIR.glob("MCD19A2.A*.hdf"):
        m = re.search(r"MCD19A2\.A(\d{7})\.(h\d{2}v\d{2})\.", p.name)
        if m:
            mcd_index[(m.group(1), m.group(2))] = p
    snow_dates = sorted({k[0] for k in snow_index})
    mcd_dates = sorted({k[0] for k in mcd_index})
    if len(snow_dates) != 882 or len(mcd_dates) != 116:
        raise ValueError(
            f"Unexpected source date coverage: snow={len(snow_dates)}, MCD={len(mcd_dates)}"
        )
    mcd_integrity_path = (
        CLOSURE
        / "mcd19a2_8day_sample_2023_2025/mcd19a2_8day_sample_integrity_validation_2023_2025.json"
    )
    mcd_integrity = json.loads(mcd_integrity_path.read_text(encoding="utf-8"))
    if (
        mcd_integrity.get("size_hash_matches") != 232
        or mcd_integrity.get("failed") != 0
    ):
        raise ValueError("MCD19A2 retained source integrity gate is not PASS")
    mcd_hash_rows, snow_hash_rows = [], []
    for datekey in mcd_dates:
        for mt in MODIS_TILES:
            path = mcd_index[(datekey, mt)]
            sidecar = path.with_suffix(".metadata.json")
            if not sidecar.is_file():
                raise ValueError(f"Missing MCD19A2 source hash sidecar: {sidecar.name}")
            metadata = json.loads(sidecar.read_text(encoding="utf-8"))
            actual_size = path.stat().st_size
            actual_sha = sha256(path)
            if actual_size != int(metadata.get("downloaded_size_bytes", -1)):
                raise ValueError(
                    f"MCD19A2 source size differs from sidecar: {path.name}"
                )
            if actual_sha != metadata.get("sha256"):
                raise ValueError(
                    f"MCD19A2 source SHA-256 differs from sidecar: {path.name}"
                )
            mcd_hash_rows.append(
                {
                    "date": parse_ymd_from_doy(datekey).isoformat(),
                    "tile": mt,
                    "filename": path.name,
                    "size_bytes": actual_size,
                    "sha256": actual_sha,
                    "sidecar": sidecar.name,
                    "sha256_verified_against_sidecar": True,
                }
            )
    for datekey in mcd_dates:
        for mt in MODIS_TILES:
            path = snow_index[(datekey, mt)]
            snow_hash_rows.append(
                {
                    "date": parse_ymd_from_doy(datekey).isoformat(),
                    "tile": mt,
                    "filename": path.name,
                    "size_bytes": path.stat().st_size,
                    "sha256": sha256(path),
                    "sidecar": None,
                    "sha256_verified_against_sidecar": False,
                }
            )

    # Read authoritative sinusoidal grid origins/resolutions from the MODIS HDF4 metadata.
    snow_grid, mcd_grid = {}, {}
    for mt in MODIS_TILES:
        sf = snow_index[(snow_dates[0], mt)]
        mf = mcd_index[(mcd_dates[0], mt)]
        h = SD(str(sf), SDC.READ)
        snow_grid[mt] = parse_grid_metadata(h)
        h.end()
        h = SD(str(mf), SDC.READ)
        mcd_grid[mt] = parse_grid_metadata(h)
        h.end()
        if not math.isclose(
            snow_grid[mt]["x_res"], snow_grid[mt]["y_res"], rel_tol=0, abs_tol=1e-6
        ):
            raise ValueError("Non-square MOD10A1F pixels")
        if not math.isclose(
            mcd_grid[mt]["x_res"], mcd_grid[mt]["y_res"], rel_tol=0, abs_tol=1e-6
        ):
            raise ValueError("Non-square MCD19A2 pixels")
    global TRANSFORMER
    sinu = CRS.from_proj4(
        "+proj=sinu +R=6371007.181 +nadgrids=@null +wktext +units=m +no_defs"
    )
    TRANSFORMER = Transformer.from_crs("EPSG:4326", sinu, always_xy=True)
    maps_snow, maps_aod, shapes = {}, {}, {}
    grid_rows = []
    # Establish the geographic VIIRS target axes from VNP46A3 and transform target pixel centers.
    for vt in TILES:
        win = windows[vt]
        rec = pair_by[("2023-01", vt)]
        vpath = SNPP_DIR / rec["snpp_comparison_granule_id"]
        # The SNPP granule is the matching VNP46A3 file in the local cross-platform inventory.
        with h5py.File(vpath, "r") as h:
            g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            lat = g["lat"][win["row_start"] : win["row_end"] + 1]
            lon = g["lon"][win["col_start"] : win["col_end"] + 1]
        shapes[vt] = (lat.size, lon.size)
        maps_snow[vt] = build_maps(lat, lon, vt, snow_grid)
        maps_aod[vt] = build_maps(lat, lon, vt, mcd_grid)
    syria_masks, boundary_sha256, syria_pixels_per_month, mask_hashes = (
        load_syria_adm1_masks(windows, shapes)
    )
    if syria_pixels_per_month != pair_meta["coverage"].get(
        "syria_pixel_centers_per_month"
    ):
        raise ValueError(
            "Acquisition metadata and independently rebuilt Syria mask counts differ"
        )
    for vt in TILES:
        for mt in MODIS_TILES:
            for label, mapping, grid in (
                ("MOD10A1F", maps_snow[vt][mt], snow_grid[mt]),
                ("MCD19A2", maps_aod[vt][mt], mcd_grid[mt]),
            ):
                grid_rows.append(
                    {
                        "viirs_tile": vt,
                        "modis_source_tile": mt,
                        "source_product": label,
                        "target_pixels": int(mapping["mask"].size),
                        "mapped_pixels": int(mapping["mask"].sum()),
                        "mapped_fraction": float(mapping["mask"].mean()),
                        "row_min": int(mapping["rows"].min())
                        if mapping["rows"].size
                        else None,
                        "row_max": int(mapping["rows"].max())
                        if mapping["rows"].size
                        else None,
                        "col_min": int(mapping["cols"].min())
                        if mapping["cols"].size
                        else None,
                        "col_max": int(mapping["cols"].max())
                        if mapping["cols"].size
                        else None,
                        "source_pixel_size_m": grid["x_res"],
                        "source_ulx_m": grid["ulx"],
                        "source_uly_m": grid["uly"],
                    }
                )
    # Crop windows for daily 500m snow and 1km AOD reads.
    snow_bounds, aod_bounds = {}, {}
    for mt in MODIS_TILES:
        for target_maps, target_bounds, label in (
            (maps_snow, snow_bounds, "snow"),
            (maps_aod, aod_bounds, "aod"),
        ):
            rs = []
            cs = []
            for vt in TILES:
                mp = target_maps[vt][mt]
                if mp["rows"].size:
                    rs.extend([int(mp["rows"].min()), int(mp["rows"].max())])
                    cs.extend([int(mp["cols"].min()), int(mp["cols"].max())])
            target_bounds[mt] = (min(rs), max(rs) + 1, min(cs), max(cs) + 1)
    snow_rows, aod_rows, alignment_rows = [], [], []
    pooled_snow = {
        k: {"n": 0, "sum": 0.0, "abs_sum": 0.0, "sq_sum": 0.0}
        for k in ("zero", "occasional", "recurrent", "frequent")
    }
    total_pair_pixels = sum(int(np.prod(r["shape"])) for r in pair_records)
    total_valid_pairs = total_qa0_pairs = total_strict_pairs = 0
    syria_valid_pairs = syria_qa0_pairs = syria_strict_pairs = 0
    all_months = sorted({r["month"] for r in pair_records})
    for month in all_months:
        pairs = {vt: load_pair(pair_by[(month, vt)], windows, inv) for vt in TILES}
        total_valid_pairs += sum(pairs[vt]["valid_n"] for vt in TILES)
        total_qa0_pairs += sum(pairs[vt]["qa0_n"] for vt in TILES)
        total_strict_pairs += sum(pairs[vt]["strict_n"] for vt in TILES)
        for vt in TILES:
            sm = syria_masks[vt]
            syria_valid_pairs += int((pairs[vt]["valid"] & sm).sum())
            syria_qa0_pairs += int((pairs[vt]["qa0"] & sm).sum())
            syria_strict_pairs += int((pairs[vt]["strict"] & sm).sum())
        snow_acc = {
            vt: {
                k: np.zeros(shapes[vt], dtype=np.uint16)
                for k in ("valid", "snow", "strict_valid", "strict_snow")
            }
            for vt in TILES
        }
        # Co-sample MOD10A1F on the same four monthly dates as MCD19A2.
        dates = [
            d for d in mcd_dates if parse_ymd_from_doy(d).strftime("%Y-%m") == month
        ]
        if len(dates) != 4:
            raise ValueError(
                f"Expected four matched MOD10A1F sample dates for {month}: {len(dates)}"
            )
        for datekey in dates:
            for mt in MODIS_TILES:
                path = snow_index[(datekey, mt)]
                bounds = snow_bounds[mt]
                r0, r1, c0, c1 = bounds
                h = SD(str(path), SDC.READ)
                arrays = {
                    k: read_2d_crop(h, k, bounds)
                    for k in (
                        "MOD10A1_NDSI_Snow_Cover",
                        "Cloud_Persistence",
                        "Basic_QA",
                        "Algorithm_Flags_QA",
                    )
                }
                h.end()
                for vt in TILES:
                    mp = maps_snow[vt][mt]
                    if not mp["flat"].size:
                        continue
                    flat = mp["flat"]
                    rr = mp["rows"] - r0
                    cc = mp["cols"] - c0
                    current = arrays["MOD10A1_NDSI_Snow_Cover"][rr, cc]
                    persistence = arrays["Cloud_Persistence"][rr, cc]
                    qa = arrays["Basic_QA"][rr, cc]
                    flags = arrays["Algorithm_Flags_QA"][rr, cc]
                    direct, strict, snowpos = snow_masks(
                        current, persistence, qa, flags
                    )
                    ac = snow_acc[vt]
                    ac["valid"].ravel()[flat] += direct.astype(np.uint16)
                    ac["snow"].ravel()[flat] += (direct & snowpos).astype(np.uint16)
                    ac["strict_valid"].ravel()[flat] += strict.astype(np.uint16)
                    ac["strict_snow"].ravel()[flat] += (strict & snowpos).astype(
                        np.uint16
                    )
        # Pixel-level residual stratification by strict direct snow occurrence frequency.
        for vt in TILES:
            p = pairs[vt]
            ac = snow_acc[vt]
            frac = np.divide(
                ac["strict_snow"],
                ac["strict_valid"],
                out=np.full(shapes[vt], np.nan, dtype=np.float32),
                where=ac["strict_valid"] > 0,
            )
            bins = snow_exposure_bins(frac, ac["strict_valid"], min_valid=2)
            for label, bm in bins.items():
                mask = bm & p["strict"] & syria_masks[vt] & np.isfinite(frac)
                x = p["diff"][mask].astype(np.float64)
                st = metric(x)
                snow_rows.append(
                    {
                        "month": month,
                        "tile": vt,
                        "snow_exposure_bin": label,
                        "pixels": st["n"],
                        "bias_noaa20_minus_snpp": st["bias"],
                        "mae": st["mae"],
                        "rmse": st["rmse"],
                        "median_residual": st["median"],
                        "mean_snow_fraction": float(frac[mask].mean())
                        if mask.any()
                        else None,
                        "median_strict_snow_days": float(
                            np.median(ac["strict_snow"][mask])
                        )
                        if mask.any()
                        else None,
                        "median_strict_valid_sample_dates": float(
                            np.median(ac["strict_valid"][mask])
                        )
                        if mask.any()
                        else None,
                        "minimum_valid_sample_dates_required": 2,
                    }
                )
                if st["n"]:
                    q = pooled_snow[label]
                    q["n"] += st["n"]
                    q["sum"] += float(x.sum())
                    q["abs_sum"] += float(np.abs(x).sum())
                    q["sq_sum"] += float(np.square(x).sum())
            alignment_rows.append(
                {
                    "month": month,
                    "tile": vt,
                    "strict_residual_pixels_in_syria": int(
                        (p["strict"] & syria_masks[vt]).sum()
                    ),
                    "snow_sample_dates": len(dates),
                    "snow_pixels_with_any_strict_valid_day": int(
                        (ac["strict_valid"] > 0).sum()
                    ),
                    "snow_pixels_with_at_least_two_strict_valid_sample_dates": int(
                        (ac["strict_valid"] >= 2).sum()
                    ),
                    "snow_pixels_with_any_strict_positive_day": int(
                        (ac["strict_snow"] > 0).sum()
                    ),
                    "median_strict_valid_days": float(np.median(ac["strict_valid"])),
                }
            )
        # MCD19A2 1km spatial collocation: aggregate strict 500m residuals to unique sinusoidal 1km cells.
        aod_rows.extend(
            aggregate_aod_cells(
                vt, month, maps_aod[vt], pairs[vt], mcd_index, syria_masks[vt]
            )
            for vt in TILES
        )
    # Final outputs are new, versioned readiness evidence only.
    OUT.mkdir(parents=True, exist_ok=False)

    def write_csv(name, rows):
        if not rows:
            raise ValueError(f"No rows for {name}")
        fields = list(dict.fromkeys(k for row in rows for k in row))
        with (OUT / name).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    write_csv("monthly_snow_stratified_residual.csv", snow_rows)
    write_csv("monthly_aod_spatial_residual.csv", aod_rows)
    write_csv("spatial_mapping_validation.csv", grid_rows)
    write_csv("monthly_pair_snow_alignment.csv", alignment_rows)
    write_csv("mcd19a2_sampled_input_hashes.csv", mcd_hash_rows)
    write_csv("mod10a1f_sampled_input_hashes.csv", snow_hash_rows)
    snow_summary = {}
    for k, v in pooled_snow.items():
        n = v["n"]
        snow_summary[k] = {
            "pixels": n,
            "bias": v["sum"] / n if n else None,
            "mae": v["abs_sum"] / n if n else None,
            "rmse": math.sqrt(v["sq_sum"] / n) if n else None,
        }
    rhos = [r["spearman_rho"] for r in aod_rows if r.get("spearman_rho") is not None]
    dust_rows = [r for r in aod_rows if r.get("dust_cells", 0) > 0]
    dust_rows_robust = [r for r in aod_rows if r.get("dust_cells", 0) >= 30]
    dust_deltas_robust = [
        r["dust_minus_non_dust_bias"]
        for r in dust_rows_robust
        if r.get("dust_minus_non_dust_bias") is not None
    ]
    all_mapped, mapping_totals = mapping_coverage(grid_rows)
    mcd_h21_cells = {
        vt: set(
            (
                maps_aod[vt]["h21v05"]["rows"] * 1200 + maps_aod[vt]["h21v05"]["cols"]
            ).tolist()
        )
        for vt in TILES
    }
    shared_mcd_cells = len(mcd_h21_cells[TILES[0]] & mcd_h21_cells[TILES[1]])
    snow_lookup = {
        (r["month"], r["tile"], r["snow_exposure_bin"]): r for r in snow_rows
    }
    snow_contrasts = {}
    for label in ("occasional", "recurrent", "frequent"):
        bias_delta, mae_delta = [], []
        for row in snow_rows:
            if row["snow_exposure_bin"] != label or row["pixels"] < 50:
                continue
            zero = snow_lookup.get((row["month"], row["tile"], "zero"))
            if zero and zero["pixels"] >= 100:
                bias_delta.append(
                    row["bias_noaa20_minus_snpp"] - zero["bias_noaa20_minus_snpp"]
                )
                mae_delta.append(row["mae"] - zero["mae"])
        snow_contrasts[label] = {
            "tile_month_n": len(bias_delta),
            "median_bias_delta_vs_zero": float(statistics.median(bias_delta))
            if bias_delta
            else None,
            "negative_bias_delta_tile_months": sum(x < 0 for x in bias_delta),
            "positive_bias_delta_tile_months": sum(x > 0 for x in bias_delta),
            "median_mae_delta_vs_zero": float(statistics.median(mae_delta))
            if mae_delta
            else None,
        }
    snow_classified = sum(v["n"] for v in pooled_snow.values())
    snow_positive = snow_classified - pooled_snow["zero"]["n"]
    summary = {
        "audit": "Spatial residual screening of paired NOAA-20 VJ146A3 and Suomi-NPP VNP46A3 against MOD10A1F and MCD19A2",
        "date": "2026-12-06",
        "status": "PASS_SPATIAL_COLLOCATION_SCREEN; DUST_SNOW_CAUSAL_VALIDATION_OPEN",
        "pair_coverage": {
            "months": len(all_months),
            "tile_month_records": len(pair_records),
            "bounding_window_pixel_months": total_pair_pixels,
            "bounding_window_valid_radiance_pairs": total_valid_pairs,
            "bounding_window_qa0_pairs": total_qa0_pairs,
            "bounding_window_strict_qa0_common_lwm_pairs": total_strict_pairs,
            "syria_adm1_pixel_centers_per_month": syria_pixels_per_month,
            "syria_adm1_pixel_months": syria_pixels_per_month * len(all_months),
            "syria_valid_radiance_pairs": syria_valid_pairs,
            "syria_qa0_pairs": syria_qa0_pairs,
            "syria_strict_qa0_common_lwm_pairs": syria_strict_pairs,
            "note": "Bounding-window pixel pair counts are verified per tile-month; all snow and AOD residual strata are additionally clipped to the exact 14-governorate ADM1 pixel-center mask. Strict residuals require QA0 and matching valid Land/Water classes.",
        },
        "snow": {
            "source": "MOD10A1F V061 daily; four dates per month co-sampled with MCD19A2 (116 dates total). The retained daily archive contains 882 dates; spatial screening uses the matched 116-date subset. Source MODIS sinusoidal h20v05/h21v05 tiles are mapped to the VIIRS geographic grid by nearest pixel-center assignment.",
            "sample_dates": len(mcd_dates),
            "sample_dates_per_month": 4,
            "minimum_valid_sample_dates_per_pixel": 2,
            "full_daily_archive_dates_available": len(snow_dates),
            "pooled_strict_pixel_residual_by_exposure": snow_summary,
            "classified_pixel_month_observations": snow_classified,
            "classified_share_of_syria_strict_residual_pixel_months_pct": 100
            * snow_classified
            / syria_strict_pairs
            if syria_strict_pairs
            else None,
            "snow_positive_pixel_month_observations": snow_positive,
            "within_tile_month_bias_contrasts_vs_zero_exposure": snow_contrasts,
            "interpretation": "Descriptive pixel-level association only. MOD10A1F snow flags are a cross-sensor comparator, not ground truth; only pixels with at least two valid observations among the four matched dates are retained. Nearest-neighbor projection mapping and temporal sampling/compositing differences remain limitations.",
        },
        "aerosol": {
            "source": "MCD19A2 C6.1 8-day 1km; four sample dates per month, strict best-clear-land QA, 0.55um AOD and algorithmic aerosol-model bits.",
            "months": len(all_months),
            "tile_month_rows": len(aod_rows),
            "median_monthly_tile_spearman_rho_aod_vs_residual": float(
                statistics.median(rhos)
            )
            if rhos
            else None,
            "monthly_tile_rho_range": [float(min(rhos)), float(max(rhos))]
            if rhos
            else None,
            "tile_months_with_any_dust_model_cells": len(dust_rows),
            "shared_mcd19a2_1km_cells_between_adjacent_viirs_tile_windows": shared_mcd_cells,
            "tile_months_with_at_least_30_dust_cells": len(dust_rows_robust),
            "median_dust_minus_non_dust_bias_when_at_least_30_dust_cells": float(
                statistics.median(dust_deltas_robust)
            )
            if dust_deltas_robust
            else None,
            "negative_monthly_tile_rho_count": sum(r < 0 for r in rhos),
            "positive_monthly_tile_rho_count": sum(r > 0 for r in rhos),
            "dust_model_tile_mapped_records_sum": int(
                sum(r.get("dust_model_records", 0) for r in aod_rows)
            ),
            "strict_aod_tile_mapped_records_sum": int(
                sum(r.get("strict_aod_orbit_records", 0) for r in aod_rows)
            ),
            "note_on_record_sums": f"Sums are across VIIRS tile-month tables; {shared_mcd_cells} MCD19A2 1km cells are shared between the adjacent geographic VIIRS tile windows and may be counted in both tile-specific summaries. Tile-specific correlations are unaffected by this cross-tile sum.",
            "interpretation": "AOD is total aerosol loading, not dust-specific. Dust model is an algorithmic class, not measured mineral composition. The 8-day 1km sample is temporally sparse relative to monthly night-light composites.",
        },
        "grid_mapping": {
            "viirs_source": "VNP46A3 geolocation lat/lon coordinate axes, NOAA-20 paired subset uses matching tile row/column windows.",
            "modis_sources": "MOD10A1F 500m and MCD19A2 1km HDF4 StructMetadata sinusoidal origins/resolutions.",
            "method": "Transform VIIRS lon/lat pixel-center coordinates to MODIS sinusoidal CRS and assign nearest containing source cell; 1km AOD residuals aggregate all matched 500m residual pixels per unique MCD cell.",
            "source_modis_tiles": ["h20v05", "h21v05"],
            "target_viirs_tiles": ["h21v05", "h22v05"],
            "validation_records": len(grid_rows),
            "all_bounding_window_pixels_mapped": all_mapped,
            "syria_mask_method": "ADM1 polygon pixel-center rasterization on the exact VIIRS geographic grid; all_touched=False",
            "syria_mask_pixel_centers_per_month": syria_pixels_per_month,
            "syria_boundary_sha256": boundary_sha256,
            "acquisition_mask_sha256": mask_hashes,
            "mapping_totals": mapping_totals,
        },
        "source_integrity": {
            "noaa20_npz_sha256_verified": 58,
            "snpp_hdf5_size_verified": 58,
            "mcd19a2_existing_integrity_validation": "232/232 granules size/hash matched; ScienceQualityFlag=Not Investigated for all 232.",
            "mod10a1f_source_files_used": len(mcd_dates) * 2,
            "mod10a1f_sample_dates_used": len(mcd_dates),
            "mod10a1f_full_daily_archive_dates_available": len(snow_dates),
            "mod10a1f_sampled_input_sha256_recorded": len(snow_hash_rows),
            "mcd19a2_sampled_input_sha256_verified_against_sidecars": len(
                mcd_hash_rows
            ),
            "mcd19a2_integrity_audit_sha256": sha256(mcd_integrity_path),
            "mod10a1f_unique_sample_dates": len(mcd_dates),
            "syria_boundary_sha256": boundary_sha256,
            "acquisition_mask_sha256": mask_hashes,
            "polygon_subset_npz_sha256_verified": 58,
        },
        "raw_or_production_modified": False,
        "radiance_correction_applied": False,
        "limitations": [
            "This is a spatially resolved screening, not causal attribution.",
            f"The two adjacent VIIRS geographic windows map to {shared_mcd_cells} common MCD19A2 1km cells; tile-month record sums are not globally unique, so interpretation relies on tile-specific results and the reported overlap.",
            "MOD10A1F and MCD19A2 are MODIS products on a sinusoidal grid and are mapped to the VIIRS geographic grid by nearest pixel-center assignment.",
            "MCD19A2 has four 8-day sample dates per month and all granules have ScienceQualityFlag=Not Investigated.",
            "MCD19A2 dust model is sparse and algorithmic; AOD is not mineral-dust-specific.",
            "Snow presence from MOD10A1F is not ground truth; only four dates per month are co-sampled, and pixels with fewer than two valid observations are excluded from snow strata.",
            "EarthCARE ATLID and MERRA-2 independent reference data remain inaccessible without their respective authorized Earthdata/ESA sessions.",
        ],
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    readme = """# Spatial NOAA-20/SNPP dust and snow residual screen - 6 December 2026

This audit joins the newly reacquired, complete 29-month NOAA-20 VJ146A3 and Suomi-NPP VNP46A3 monthly radiance pairs to MOD10A1F daily snow and MCD19A2 8-day aerosol fields, restricted to the exact Syria ADM1 pixel-center mask. The source subset contains 58 authenticated OPeNDAP arrays and exactly 1,070,304 Syria pixel centers per month. Four MOD10A1F dates per month are co-sampled with the four MCD19A2 dates; the retained MOD10A1F archive contains 882 daily dates. It is read-only; no raw or production data are changed and no radiance correction is applied.

## Reproduction

Run `python scripts/audit_noaa20_snpp_spatial_dust_snow_residual_20261206.py`. The script verifies the 58 NOAA-20 NPZ SHA-256 hashes, SNPP source-file sizes, platform codes and paired array shapes. It independently rebuilds and byte-compares the acquisition-time governorate masks. It rasterizes the authoritative 14 ADM1 polygons onto the exact VIIRS lat/lon windows using the project's established `all_touched=False` pixel-center rule and confirms ADM1 union equals ADM0. It reads MODIS sinusoidal grid origins/resolutions from each HDF4 StructMetadata and maps VIIRS pixel-center coordinates into the correct source tiles (`h20v05` and `h21v05`) using nearest containing source-cell assignment.

## Outputs

- `monthly_snow_stratified_residual.csv`: QA0 + matching Land/Water residual statistics stratified by strict direct-snow occurrence across four matched monthly sample dates; pixels need at least two valid observations
- `monthly_aod_spatial_residual.csv`: 1km MCD19A2 AOD-vs-residual correlations and algorithmic dust-model cell comparisons after aggregating 500m residuals to unique 1km cells
- `monthly_pair_snow_alignment.csv`: per-month snow sample coverage
- `mcd19a2_sampled_input_hashes.csv`: per-granule SHA-256 independently rechecked against acquisition sidecars
- `mod10a1f_sampled_input_hashes.csv`: per-granule SHA-256 snapshot for the 232 daily snow files used
- `spatial_mapping_validation.csv`: source tile, grid resolution, mapping bounds and pixel coverage
- `summary.json`: pooled descriptive results and limitations

## Interpretation limits

This is spatially resolved screening, not proof of causality. MOD10A1F and MCD19A2 use MODIS sinusoidal grids, while VNP46A3/VJ146A3 use VIIRS geographic coordinate axes; cross-sensor mapping therefore uses nearest-cell assignment. MCD19A2 AOD measures total aerosol loading, and its dust class is an algorithmic classification rather than ground truth. All residual and exposure statistics are clipped to the Syria ADM1 mask; bounding-window pixels outside Syria are excluded. The 8-day aerosol sample is sparse relative to monthly night-light composites. All MCD19A2 granules in the retained sample have `ScienceQualityFlag=Not Investigated`. MOD10A1F is a cross-sensor snow comparator, not ground truth; four dates per month are not a complete daily snow climatology, and pixels with fewer than two valid sample dates are excluded. The separate national screen uses all 882 retained daily dates. Independent MERRA-2/EarthCARE validation and causal attribution remain open.
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "PASS",
                "output": str(OUT.relative_to(ROOT)),
                "snow_rows": len(snow_rows),
                "aod_rows": len(aod_rows),
                "mapping_rows": len(grid_rows),
                "all_bounding_window_pixels_mapped": summary["grid_mapping"][
                    "all_bounding_window_pixels_mapped"
                ],
                "syria_adm1_pixel_centers_per_month": syria_pixels_per_month,
                "pooled_snow": snow_summary,
                "median_aod_spearman": summary["aerosol"][
                    "median_monthly_tile_spearman_rho_aod_vs_residual"
                ],
                "dust_tile_months": len(dust_rows),
                "raw_or_production_modified": False,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
