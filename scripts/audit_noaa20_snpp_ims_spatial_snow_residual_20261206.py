from __future__ import annotations
import csv
import datetime as dt
import gzip
import importlib.util
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from pyproj import CRS, Transformer
from rasterio.io import MemoryFile
from rasterio.windows import Window

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
IMS_DIR = ROOT / "data/raw/snow/noaa_ims_4km_sample_2023_2025"
MOD10_DIR = ROOT / "data/raw/snow/mod10a1f_daily_2023_2025"
OUT = CLOSURE / "noaa20_snpp_ims_spatial_snow_residual_2026_12_06_adm1_complete"
BASE_SCRIPT = ROOT / "scripts/audit_noaa20_snpp_spatial_dust_snow_residual_20261206.py"
MIN_PIXELS = 8
FRACTION_THRESHOLD = 0.5
MIN_SENSITIVITY = (4, 8, 16)
THRESHOLD_SENSITIVITY = (0.25, 0.5, 0.75)

spec = importlib.util.spec_from_file_location("noaa20_spatial_base", BASE_SCRIPT)
if spec is None or spec.loader is None:
    raise RuntimeError("Cannot load spatial audit helpers")
BASE = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = BASE
spec.loader.exec_module(BASE)


def ims_valid_date(file_date):
    return dt.date.fromisoformat(file_date) + dt.timedelta(days=1)


def ims_land_snow_masks(values):
    return np.isin(values, (2, 4)), values == 4


def projected_to_ims_indices(x, y, transform, width, height):
    col = np.floor((x - transform.c) / transform.a).astype(np.int32)
    row = np.floor((transform.f - y) / (-transform.e)).astype(np.int32)
    inside = (row >= 0) & (row < height) & (col >= 0) & (col < width)
    return row, col, inside


def mod10_snow_class(fraction, valid_pixels, threshold, minimum):
    valid = (valid_pixels >= minimum) & np.isfinite(fraction)
    return valid, valid & (fraction >= threshold)


def confusion_metrics(actual, predicted, valid):
    a = np.asarray(actual, dtype=bool)[valid]
    p = np.asarray(predicted, dtype=bool)[valid]
    tp = int(np.count_nonzero(a & p))
    fp = int(np.count_nonzero(~a & p))
    tn = int(np.count_nonzero(~a & ~p))
    fn = int(np.count_nonzero(a & ~p))
    n = tp + fp + tn + fn
    sens = tp / (tp + fn) if tp + fn else None
    spec = tn / (tn + fp) if tn + fp else None
    precision = tp / (tp + fp) if tp + fp else None
    acc = (tp + tn) / n if n else None
    balanced = (sens + spec) / 2 if sens is not None and spec is not None else None
    if n and acc is not None:
        ay = (tp + fn) / n
        py = (tp + fp) / n
        pe = ay * py + (1 - ay) * (1 - py)
        kappa = (acc - pe) / (1 - pe) if pe < 1 else None
    else:
        kappa = None
    f1 = (
        2 * precision * sens / (precision + sens)
        if precision is not None and sens is not None and precision + sens
        else None
    )
    return {
        "n_cell_days": n,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "accuracy": acc,
        "sensitivity": sens,
        "specificity": spec,
        "balanced_accuracy": balanced,
        "precision": precision,
        "f1": f1,
        "cohen_kappa": kappa,
    }


def confusion_from_counts(c):
    tp, fp, tn, fn = (int(c.get(k, 0)) for k in ("tp", "fp", "tn", "fn"))
    n = tp + fp + tn + fn
    sens = tp / (tp + fn) if tp + fn else None
    spec = tn / (tn + fp) if tn + fp else None
    precision = tp / (tp + fp) if tp + fp else None
    acc = (tp + tn) / n if n else None
    balanced = (sens + spec) / 2 if sens is not None and spec is not None else None
    if n and acc is not None:
        ay = (tp + fn) / n
        py = (tp + fp) / n
        pe = ay * py + (1 - ay) * (1 - py)
        kappa = (acc - pe) / (1 - pe) if pe < 1 else None
    else:
        kappa = None
    f1 = (
        2 * precision * sens / (precision + sens)
        if precision is not None and sens is not None and precision + sens
        else None
    )
    return {
        "n_cell_days": n,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "accuracy": acc,
        "sensitivity": sens,
        "specificity": spec,
        "balanced_accuracy": balanced,
        "precision": precision,
        "f1": f1,
        "cohen_kappa": kappa,
    }


def read_ims_grid(path):
    with gzip.open(path, "rb") as f:
        payload = f.read()
    with MemoryFile(payload) as mem:
        with mem.open() as ds:
            if (ds.width, ds.height, ds.count, ds.dtypes[0]) != (
                6144,
                6144,
                1,
                "uint8",
            ):
                raise ValueError(f"Unexpected IMS grid structure: {path.name}")
            return {
                "crs": ds.crs,
                "transform": ds.transform,
                "width": ds.width,
                "height": ds.height,
                "nodata": ds.nodata,
            }


def read_ims_cells(path, rows, cols, grid):
    r0, r1 = int(rows.min()), int(rows.max()) + 1
    c0, c1 = int(cols.min()), int(cols.max()) + 1
    with gzip.open(path, "rb") as f:
        payload = f.read()
    with MemoryFile(payload) as mem:
        with mem.open() as ds:
            if (
                ds.crs != grid["crs"]
                or ds.transform != grid["transform"]
                or ds.width != grid["width"]
                or ds.height != grid["height"]
            ):
                raise ValueError(f"IMS grid metadata drift: {path.name}")
            a = ds.read(1, window=Window(c0, r0, c1 - c0, r1 - r0))
    return a[rows - r0, cols - c0]


def build_mod10_index():
    out = {}
    for p in MOD10_DIR.glob("MOD10A1F.A*.hdf"):
        m = re.search(r"MOD10A1F\.A(\d{7})\.(h\d{2}v\d{2})\.", p.name)
        if m:
            out[(m.group(1), m.group(2))] = p
    return out


def load_snpp_inventory():
    p = (
        CLOSURE
        / "black_marble_cross_platform_inventory_2026_12_05_v10/snpp_vnp46a3_local_file_inventory.csv"
    )
    with p.open(encoding="utf-8-sig", newline="") as f:
        return {Path(r["file"]).name: int(r["size_bytes"]) for r in csv.DictReader(f)}


def build_ims_mapping(pair_meta, pair_by, masks, grid):
    windows = pair_meta["coverage"]["tile_windows"]
    tr = Transformer.from_crs("EPSG:4326", grid["crs"], always_xy=True)
    flat_by_tile = {}
    ids_by_tile = {}
    axes = {}
    for tile in BASE.TILES:
        w = windows[tile]
        rec = pair_by[("2023-01", tile)]
        fp = BASE.SNPP_DIR / rec["snpp_comparison_granule_id"]
        with BASE.h5py.File(fp, "r") as h:
            g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            lat = g["lat"][w["row_start"] : w["row_end"] + 1]
            lon = g["lon"][w["col_start"] : w["col_end"] + 1]
        lon2, lat2 = np.meshgrid(lon, lat)
        x, y = tr.transform(lon2, lat2)
        rows, cols, inside = projected_to_ims_indices(
            x, y, grid["transform"], grid["width"], grid["height"]
        )
        if not inside[masks[tile]].all():
            raise ValueError(f"Syria pixels outside IMS grid: {tile}")
        flat = np.flatnonzero(masks[tile].ravel())
        ids = rows.ravel()[flat].astype(np.int64) * grid["width"] + cols.ravel()[
            flat
        ].astype(np.int64)
        flat_by_tile[tile] = flat
        ids_by_tile[tile] = ids
        axes[tile] = (lat, lon)
    all_ids = np.concatenate([ids_by_tile[t] for t in BASE.TILES])
    unique, inverse = np.unique(all_ids, return_inverse=True)
    inv_by_tile = {}
    offset = 0
    for tile in BASE.TILES:
        n = len(ids_by_tile[tile])
        inv_by_tile[tile] = inverse[offset : offset + n]
        offset += n
    return {
        "flat_by_tile": flat_by_tile,
        "inverse_by_tile": inv_by_tile,
        "unique_cells": unique,
        "rows": (unique // grid["width"]).astype(np.int32),
        "cols": (unique % grid["width"]).astype(np.int32),
        "axes": axes,
        "shared_cells": len(
            set(ids_by_tile[BASE.TILES[0]]) & set(ids_by_tile[BASE.TILES[1]])
        ),
    }


def build_mod10_maps(axes, index, datekeys):
    grids = {}
    for tile in BASE.MODIS_TILES:
        h = BASE.SD(str(index[(datekeys[0], tile)]), BASE.SDC.READ)
        grids[tile] = BASE.parse_grid_metadata(h)
        h.end()
    sinu = CRS.from_proj4(
        "+proj=sinu +R=6371007.181 +nadgrids=@null +wktext +units=m +no_defs"
    )
    BASE.TRANSFORMER = Transformer.from_crs("EPSG:4326", sinu, always_xy=True)
    maps = {
        vt: BASE.build_maps(axes[vt][0], axes[vt][1], vt, grids) for vt in BASE.TILES
    }
    return grids, maps


def read_mod10_for_date(datekey, index, maps, flat_by_tile, inverse_by_tile, n_cells):
    valid = np.zeros(n_cells, dtype=np.uint16)
    snow = np.zeros(n_cells, dtype=np.uint16)
    names = (
        "MOD10A1_NDSI_Snow_Cover",
        "Cloud_Persistence",
        "Basic_QA",
        "Algorithm_Flags_QA",
    )
    for mt in BASE.MODIS_TILES:
        parts = [maps[vt][mt] for vt in BASE.TILES if maps[vt][mt]["flat"].size]
        if not parts:
            continue
        r0 = min(int(x["rows"].min()) for x in parts)
        r1 = max(int(x["rows"].max()) for x in parts) + 1
        c0 = min(int(x["cols"].min()) for x in parts)
        c1 = max(int(x["cols"].max()) for x in parts) + 1
        h = BASE.SD(str(index[(datekey, mt)]), BASE.SDC.READ)
        arrays = {name: BASE.read_2d_crop(h, name, (r0, r1, c0, c1)) for name in names}
        h.end()
        for vt in BASE.TILES:
            mp = maps[vt][mt]
            if not mp["flat"].size:
                continue
            rr, cc = mp["rows"] - r0, mp["cols"] - c0
            direct, strict, snowpos = BASE.snow_masks(
                arrays[names[0]][rr, cc],
                arrays[names[1]][rr, cc],
                arrays[names[2]][rr, cc],
                arrays[names[3]][rr, cc],
            )
            target = mp["flat"]
            sf = flat_by_tile[vt]
            pos = np.searchsorted(sf, target)
            inrange = pos < sf.size
            inside = np.zeros(target.size, dtype=bool)
            inside[inrange] = sf[pos[inrange]] == target[inrange]
            if not inside.any():
                continue
            inv = inverse_by_tile[vt][pos[inside]]
            sv = strict[inside]
            sp = snowpos[inside]
            if sv.any():
                valid += np.bincount(inv[sv], minlength=n_cells).astype(np.uint16)
                snow += np.bincount(inv[sv & sp], minlength=n_cells).astype(np.uint16)
    return valid, snow


def main():
    if OUT.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing evidence directory: {OUT}"
        )
    pair_meta_path = BASE.PAIR_DIR / "noaa20_syria_monthly_subsets_2023_01_2025_05.json"
    pair_meta = json.loads(pair_meta_path.read_text(encoding="utf-8"))
    records = pair_meta["acquisition"]["files"]
    if len(records) != 58:
        raise ValueError(f"Expected 58 polygon NOAA-20 arrays, found {len(records)}")
    pair_by = {(r["month"], r["tile"]): r for r in records}
    windows = pair_meta["coverage"]["tile_windows"]
    snpp_inventory = load_snpp_inventory()
    manifest = json.loads(
        (IMS_DIR / "source_manifest.json").read_text(encoding="utf-8")
    )
    semantics = {
        "0": "outside coverage",
        "1": "sea",
        "2": "land without snow",
        "3": "sea ice",
        "4": "snow-covered land",
    }
    if manifest.get("official_class_semantics") != semantics:
        raise ValueError("IMS class semantics mismatch")
    ims_records = sorted(
        [
            r
            for r in manifest["files"]
            if r.get("sample_role") == "monthly_systematic_4dates"
        ],
        key=lambda x: x["date"],
    )
    if len(ims_records) != 116:
        raise ValueError(f"Expected 116 systematic IMS dates, found {len(ims_records)}")
    by_month = defaultdict(list)
    ims_hash_rows = []
    for rec in ims_records:
        p = ROOT / rec["path"]
        size = p.stat().st_size
        digest = BASE.sha256(p)
        if size != int(rec["bytes"]) or digest != rec["sha256"]:
            raise ValueError(f"IMS source hash mismatch: {p.name}")
        fd = dt.date.fromisoformat(rec["date"])
        vd = ims_valid_date(rec["date"])
        key = vd.strftime("%Y") + f"{vd.timetuple().tm_yday:03d}"
        by_month[fd.strftime("%Y-%m")].append(
            {
                "path": p,
                "filename": p.name,
                "file_date": fd,
                "valid_date": vd,
                "valid_key": key,
            }
        )
        ims_hash_rows.append(
            {
                "ims_file_date": fd.isoformat(),
                "valid_date_utc": vd.isoformat() + "T00:00:00Z",
                "filename": p.name,
                "size_bytes": size,
                "sha256": digest,
                "sha256_matches_manifest": True,
            }
        )
    months = sorted(by_month)
    if len(months) != 29 or any(len(by_month[m]) != 4 for m in months):
        raise ValueError("Expected four systematic IMS dates in each of 29 months")
    mod_index = build_mod10_index()
    valid_keys = sorted({r["valid_key"] for v in by_month.values() for r in v})
    expected = {(d, t) for d in valid_keys for t in BASE.MODIS_TILES}
    missing = expected - set(mod_index)
    if len(valid_keys) != 116 or missing:
        raise ValueError(
            f"Missing MOD10A1F files on IMS valid dates: {sorted(missing)[:5]}"
        )
    mod_hash_rows = []
    for d, t in sorted(expected):
        p = mod_index[(d, t)]
        mod_hash_rows.append(
            {
                "valid_date": BASE.parse_ymd_from_doy(d).isoformat(),
                "tile": t,
                "filename": p.name,
                "size_bytes": p.stat().st_size,
                "sha256": BASE.sha256(p),
                "hash_role": "recorded_fingerprint_no_sidecar",
            }
        )
    ims_grid = read_ims_grid(ims_records[0]["path"])
    latlon = {}
    shapes = {}
    for vt in BASE.TILES:
        w = windows[vt]
        rec = pair_by[("2023-01", vt)]
        fp = BASE.SNPP_DIR / rec["snpp_comparison_granule_id"]
        with BASE.h5py.File(fp, "r") as h:
            g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            lat = g["lat"][w["row_start"] : w["row_end"] + 1]
            lon = g["lon"][w["col_start"] : w["col_end"] + 1]
        latlon[vt] = (lat, lon)
        shapes[vt] = (lat.size, lon.size)
    masks, boundary_sha, mask_total, mask_hashes = BASE.load_syria_adm1_masks(
        windows, shapes
    )
    if (
        mask_total != 1070304
        or pair_meta["coverage"].get("syria_pixel_centers_per_month") != mask_total
    ):
        raise ValueError("ADM1 mask count mismatch")
    mapping = build_ims_mapping(pair_meta, pair_by, masks, ims_grid)
    flat_by_tile = mapping["flat_by_tile"]
    inv_by_tile = mapping["inverse_by_tile"]
    unique = mapping["unique_cells"]
    cell_rows = mapping["rows"]
    cell_cols = mapping["cols"]
    n_cells = len(unique)
    snow_grids, maps_snow = build_mod10_maps(mapping["axes"], mod_index, valid_keys)
    monthly_rows = []
    daily_rows = []
    thresholds = defaultdict(Counter)
    class_counts = Counter()
    for month in months:
        cell_sum = np.zeros(n_cells)
        cell_abs = np.zeros(n_cells)
        cell_n = np.zeros(n_cells, dtype=np.int32)
        for vt in BASE.TILES:
            pair = BASE.load_pair(pair_by[(month, vt)], windows, snpp_inventory)
            flat = flat_by_tile[vt]
            inv = inv_by_tile[vt]
            strict = pair["strict"].ravel()[flat]
            diff = pair["diff"].ravel()[flat].astype(np.float64)
            if strict.any():
                cell_sum += np.bincount(
                    inv[strict], weights=diff[strict], minlength=n_cells
                )
                cell_abs += np.bincount(
                    inv[strict], weights=np.abs(diff[strict]), minlength=n_cells
                )
                cell_n += np.bincount(inv[strict], minlength=n_cells).astype(np.int32)
        cell_bias = np.divide(
            cell_sum, cell_n, out=np.full(n_cells, np.nan), where=cell_n > 0
        )
        cell_mae = np.divide(
            cell_abs, cell_n, out=np.full(n_cells, np.nan), where=cell_n > 0
        )
        ims_valid_days = np.zeros(n_cells, dtype=np.uint8)
        ims_snow_days = np.zeros(n_cells, dtype=np.uint8)
        mod_valid_days = np.zeros(n_cells, dtype=np.uint8)
        mod_snow_days = np.zeros(n_cells, dtype=np.uint8)
        for rec in by_month[month]:
            iv = read_ims_cells(rec["path"], cell_rows, cell_cols, ims_grid)
            ivalid, isnow = ims_land_snow_masks(iv)
            ims_valid_days += ivalid.astype(np.uint8)
            ims_snow_days += (ivalid & isnow).astype(np.uint8)
            vals, cnts = np.unique(iv, return_counts=True)
            class_counts.update({str(int(k)): int(v) for k, v in zip(vals, cnts)})
            mv, ms = read_mod10_for_date(
                rec["valid_key"],
                mod_index,
                maps_snow,
                flat_by_tile,
                inv_by_tile,
                n_cells,
            )
            mf = np.divide(
                ms, mv, out=np.full(n_cells, np.nan, dtype=np.float32), where=mv > 0
            )
            day_valid, day_snow = mod10_snow_class(
                mf, mv, FRACTION_THRESHOLD, MIN_PIXELS
            )
            mod_valid_days += day_valid.astype(np.uint8)
            mod_snow_days += day_snow.astype(np.uint8)
            primary = confusion_metrics(isnow, day_snow, ivalid & day_valid)
            daily_rows.append(
                {
                    "month": month,
                    "ims_file_date": rec["file_date"].isoformat(),
                    "valid_date_utc": rec["valid_date"].isoformat() + "T00:00:00Z",
                    "ims_filename": rec["filename"],
                    "minimum_mod10_valid_500m_pixels_per_cell": MIN_PIXELS,
                    "mod10_snow_fraction_threshold": FRACTION_THRESHOLD,
                    **primary,
                }
            )
            for minimum in MIN_SENSITIVITY:
                for threshold in THRESHOLD_SENSITIVITY:
                    v, pred = mod10_snow_class(mf, mv, threshold, minimum)
                    cm = confusion_metrics(isnow, pred, ivalid & v)
                    for key in ("tp", "fp", "tn", "fn"):
                        thresholds[(minimum, threshold)][key] += cm[key]
        for source, frac, valid_days in (
            (
                "NOAA_IMS_4km",
                np.divide(
                    ims_snow_days,
                    ims_valid_days,
                    out=np.full(n_cells, np.nan),
                    where=ims_valid_days > 0,
                ),
                ims_valid_days,
            ),
            (
                "MOD10A1F_500m_aggregated_to_IMS_4km",
                np.divide(
                    mod_snow_days,
                    mod_valid_days,
                    out=np.full(n_cells, np.nan),
                    where=mod_valid_days > 0,
                ),
                mod_valid_days,
            ),
        ):
            bins = BASE.snow_exposure_bins(frac, valid_days, min_valid=2)
            for label, bm in bins.items():
                m = bm & (cell_n > 0)
                pix = int(cell_n[m].sum())
                monthly_rows.append(
                    {
                        "month": month,
                        "snow_source": source,
                        "snow_exposure_bin": label,
                        "ims_4km_cells": int(m.sum()),
                        "strict_viirs_residual_pixels": pix,
                        "mean_cell_bias_noaa20_minus_snpp": float(
                            np.nanmean(cell_bias[m])
                        )
                        if m.any()
                        else None,
                        "median_cell_bias_noaa20_minus_snpp": float(
                            np.nanmedian(cell_bias[m])
                        )
                        if m.any()
                        else None,
                        "mean_cell_mae": float(np.nanmean(cell_mae[m]))
                        if m.any()
                        else None,
                        "pooled_pixel_bias_noaa20_minus_snpp": float(
                            cell_sum[m].sum() / pix
                        )
                        if pix
                        else None,
                        "mean_snow_exposure_fraction": float(np.nanmean(frac[m]))
                        if m.any()
                        else None,
                        "median_valid_sample_dates": float(np.median(valid_days[m]))
                        if m.any()
                        else None,
                        "minimum_valid_dates_required": 2,
                    }
                )
    sensitivity = []
    for (minimum, threshold), counts in sorted(thresholds.items()):
        sensitivity.append(
            {
                "minimum_valid_mod10_500m_pixels_per_ims_cell": minimum,
                "mod10_snow_fraction_threshold": threshold,
                **confusion_from_counts(counts),
            }
        )
    primary = next(
        r
        for r in sensitivity
        if r["minimum_valid_mod10_500m_pixels_per_ims_cell"] == 8
        and r["mod10_snow_fraction_threshold"] == 0.5
    )
    OUT.mkdir(parents=True, exist_ok=False)

    def write_csv(name, rows):
        if not rows:
            raise ValueError(f"No rows for {name}")
        fields = list(dict.fromkeys(k for row in rows for k in row))
        with (OUT / name).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    write_csv("monthly_ims_snow_stratified_residual.csv", monthly_rows)
    write_csv("daily_ims_mod10a1f_concordance.csv", daily_rows)
    write_csv("ims_mod10a1f_concordance_threshold_sensitivity.csv", sensitivity)
    write_csv("ims_sample_input_hashes.csv", ims_hash_rows)
    write_csv("mod10a1f_ims_valid_date_input_hashes.csv", mod_hash_rows)
    mapping_rows = []
    for tile in BASE.TILES:
        mapping_rows.append(
            {
                "viirs_tile": tile,
                "syria_pixel_centers": int(len(flat_by_tile[tile])),
                "unique_ims_4km_cells_touched": int(
                    len(np.unique(unique[inv_by_tile[tile]]))
                ),
                "mapped_pixel_centers": int(len(flat_by_tile[tile])),
                "mapping_status": "PASS",
            }
        )
    write_csv("ims_cell_mapping_coverage.csv", mapping_rows)
    summary = {
        "status": "PASS_SPATIAL_CROSS_SENSOR_SNOW_SCREEN_NOT_GROUND_TRUTH",
        "months": 29,
        "systematic_ims_dates": 116,
        "ims_valid_dates": 116,
        "ims_date_alignment": "file/processing date + 1 calendar day = valid analysis date at 00:00 UTC",
        "mod10a1f_valid_date_files": 232,
        "syria_adm1_pixel_centers_per_month": mask_total,
        "unique_ims_4km_cells_touched_by_syria": int(n_cells),
        "shared_ims_cells_between_adjacent_viirs_tile_windows": int(
            mapping["shared_cells"]
        ),
        "ims_grid": {
            "width": ims_grid["width"],
            "height": ims_grid["height"],
            "crs": str(ims_grid["crs"]),
            "transform": list(ims_grid["transform"]),
            "class_semantics": semantics,
        },
        "mod10_daily_concordance_primary": {
            "minimum_valid_500m_pixels_per_ims_cell": MIN_PIXELS,
            "snow_fraction_threshold": FRACTION_THRESHOLD,
            **primary,
        },
        "mod10_daily_concordance_threshold_sensitivity": sensitivity,
        "ims_class_counts_sampled_cells": dict(class_counts),
        "input_integrity": {
            "ims_sha256_verified_against_source_manifest": len(ims_hash_rows),
            "mod10a1f_valid_date_sha256_fingerprints_recorded": len(mod_hash_rows),
            "noaa20_npz_sha256_verified": 58,
            "snpp_hdf5_size_verified": 58,
            "adm1_masks_rebuilt_and_matched_to_acquisition_masks": True,
            "boundary_sha256": boundary_sha,
            "acquisition_mask_sha256": mask_hashes,
        },
        "interpretation": "NOAA IMS and MOD10A1F are compared at matched valid dates after aligning IMS file date by +1 day. MOD10A1F strict 500m classifications are aggregated to each IMS 4km cell. Monthly VIIRS residuals are stratified separately by each source four-date exposure fraction. Cross-sensor corroboration only, not ground truth or causal attribution.",
        "limitations": [
            "NOAA IMS is a multisensor analysis product and may share satellite inputs with MOD10A1F; it is not ground truth.",
            "IMS is 4km; MOD10A1F 500m classifications are aggregated using a 50% primary threshold and 8-pixel minimum, with threshold sensitivity reported.",
            "Only four systematic sample dates/month; not a full daily snow climatology.",
            "Monthly radiance residuals are not daily residuals; date-matched snow comparisons support exposure screening only.",
            "Dust validation, PGE556 monthly build lineage, and NOAA-20/SNPP platform comparability remain open.",
        ],
        "raw_or_production_modified": False,
        "radiance_correction_applied": False,
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    readme = "\n".join(
        [
            "# NOAA IMS / MOD10A1F spatial snow cross-check — 6 December 2026",
            "",
            f"This audit uses the exact Syria ADM1 pixel-center mask ({mask_total:,} VIIRS pixels/month) and the polygon-complete 29-month NOAA-20/SNPP residual pairs. It compares 116 systematic NOAA IMS 4km dates with MOD10A1F strict 500m snow classifications on the **same valid date**. IMS file date is shifted by +1 calendar day to valid analysis date at 00:00 UTC.",
            "",
            f"For each IMS 4km cell, MOD10A1F snow-positive and strict-valid VIIRS pixel counts are aggregated. Primary daily comparison requires at least {MIN_PIXELS} valid MOD10A1F 500m pixels per IMS cell and classifies snow when at least {FRACTION_THRESHOLD:.0%} are snow-positive. Sensitivity covers minimum counts {MIN_SENSITIVITY} and thresholds {THRESHOLD_SENSITIVITY}. Only IMS land classes 2 and 4 are compared; sea, sea ice and outside coverage are excluded.",
            "",
            "Monthly VIIRS residuals are aggregated to IMS cells and stratified separately by four-date snow exposure from IMS and MOD10A1F. Both require at least two valid sample dates.",
            "",
            "## Input integrity",
            "",
            f"- {len(ims_hash_rows)}/{len(ims_hash_rows)} IMS compressed GeoTIFF SHA-256 values match the retained source manifest.",
            f"- {len(mod_hash_rows)}/{len(mod_hash_rows)} MOD10A1F valid-date files have SHA-256 fingerprints recorded (no per-file sidecar exists).",
            "- 58/58 NOAA-20 NPZ hashes verified; 58/58 SNPP HDF5 sizes verified; ADM1 masks rebuilt and matched.",
            "",
            "## Outputs",
            "",
            "- `monthly_ims_snow_stratified_residual.csv`",
            "- `daily_ims_mod10a1f_concordance.csv`",
            "- `ims_mod10a1f_concordance_threshold_sensitivity.csv`",
            "- `ims_sample_input_hashes.csv`",
            "- `mod10a1f_ims_valid_date_input_hashes.csv`",
            "- `ims_cell_mapping_coverage.csv`",
            "- `summary.json`",
            "",
            "## Interpretation",
            "",
            "Cross-sensor corroboration only, not ground truth or causal attribution. NOAA IMS is a multisensor analysis product and may share satellite inputs with MOD10A1F. The four-date sample and 4km IMS grid limit inference. No raw VIIRS inputs or production outputs were modified; no radiance correction was applied.",
            "",
        ]
    )
    (OUT / "README.md").write_text(readme, encoding="utf-8")
    validation = {
        "status": "PASS",
        "ims_hashes_verified": len(ims_hash_rows),
        "mod10_hashes_recorded": len(mod_hash_rows),
        "months": 29,
        "syria_pixel_centers_per_month": mask_total,
        "daily_concordance_rows": len(daily_rows),
        "threshold_sensitivity_rows": len(sensitivity),
        "raw_or_production_modified": False,
    }
    (OUT / "validation_record.json").write_text(
        json.dumps(validation, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "status": "PASS",
                "output": str(OUT),
                "months": 29,
                "ims_dates": len(ims_hash_rows),
                "mod10_files": len(mod_hash_rows),
                "unique_ims_cells": n_cells,
                "primary_concordance": primary,
                "threshold_sensitivity_rows": len(sensitivity),
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
