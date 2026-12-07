#!/usr/bin/env python
"""Build a transparent daily MOD10A1F V061 snow-indicator series for Syria.

This is an analytical readiness output, not a production correction to VIIRS.
Pixel-center governorate masks are used; outputs must not be interpreted as
fractional snow-covered area. MOD10A1F persistence values are kept separate
from same-day MOD10A1 observations, and missing MOD10A1 tile inputs are excluded
from same-day observation summaries.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
from collections import defaultdict
from pathlib import Path

import geopandas as gpd
import numpy as np
from affine import Affine
from pyhdf.SD import SD, SDC
from rasterio.features import rasterize

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "raw" / "snow" / "mod10a1f_daily_2023_2025"
BOUNDARY = ROOT / "data" / "processed" / "boundaries" / "syria_adm.gpkg"
OUT = ROOT / "data" / "readiness" / "project_closure_2026_11" / "mod10a1f_daily_summary_2023_2025"
START = dt.date(2023, 1, 1)
END = dt.date(2025, 5, 31)
TILES = ("h20v05", "h21v05")
N = 2400
PIXEL = 463.31271653
SINU = "+proj=sinu +lon_0=0 +x_0=0 +y_0=0 +R=6371007.181 +units=m +no_defs"
SDS = (
    "CGF_NDSI_Snow_Cover",
    "Cloud_Persistence",
    "Basic_QA",
    "Algorithm_Flags_QA",
    "MOD10A1_NDSI_Snow_Cover",
)
STRICT_EXCLUDE_BITS = (1 << 1) | (1 << 2) | (1 << 5) | (1 << 7)
AGE_BINS = {
    "1": lambda x: x == 1,
    "2_3": lambda x: (x >= 2) & (x <= 3),
    "4_7": lambda x: (x >= 4) & (x <= 7),
    "gt7": lambda x: x > 7,
}


def dates():
    d = START
    while d <= END:
        yield d
        d += dt.timedelta(days=1)


def hdf_path(tile: str, day: dt.date) -> Path:
    key = day.strftime("%Y%j")
    matches = list(DATA.glob(f"MOD10A1F.A{key}.{tile}.061.*.hdf"))
    if len(matches) != 1:
        raise RuntimeError(f"{tile} {day}: expected one granule, found {len(matches)}")
    return matches[0]


def tile_geometry(path: Path):
    h = SD(str(path), SDC.READ)
    try:
        sm = h.attributes()["StructMetadata.0"]
    finally:
        h.end()
    if isinstance(sm, bytes):
        sm = sm.decode("utf-8", "replace")
    ul = re.search(r"UpperLeftPointMtrs\s*=\s*\(([^,]+),([^)]+)\)", sm, re.I)
    lr = re.search(r"LowerRightMtrs\s*=\s*\(([^,]+),([^)]+)\)", sm, re.I)
    if not ul or not lr:
        raise RuntimeError(f"Cannot parse tile bounds from {path.name}")
    return tuple(map(float, ul.groups())), tuple(map(float, lr.groups()))


def bincount_by_province(mask_ids: np.ndarray, selected: np.ndarray, nprov: int):
    return np.bincount(mask_ids[selected], minlength=nprov + 1).astype(np.int64)


def weighted_sum_by_province(mask_ids: np.ndarray, selected: np.ndarray,
                             values: np.ndarray, nprov: int):
    return np.bincount(
        mask_ids[selected],
        weights=values[selected].astype(np.float64),
        minlength=nprov + 1,
    )


def add_counts(target, key, value):
    target[key] += value


def write_csv(path: Path, rows: list[dict]):
    if not rows:
        raise RuntimeError(f"No rows to write: {path}")
    fields = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def ratio(num, den):
    return float(num / den) if den else None


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    gdf = gpd.read_file(BOUNDARY, layer="adm1_governorates").to_crs(SINU)
    gdf = gdf.sort_values("adm1_name").reset_index(drop=True)
    gdf["province_id"] = np.arange(1, len(gdf) + 1, dtype=np.uint8)
    nprov = len(gdf)
    if nprov != 14:
        raise RuntimeError(f"Expected 14 governorates, found {nprov}")
    if (~gdf.geometry.is_valid).any():
        raise RuntimeError("Invalid governorate geometry encountered")

    tile_masks = {}
    tile_counts = {}
    tile_bounds = {}
    file_maps = {}
    for tile in TILES:
        files = sorted(DATA.glob(f"MOD10A1F.A*.{tile}.061.*.hdf"))
        by_day = {}
        for p in files:
            m = re.search(r"\.A(\d{4})(\d{3})\." + tile, p.name)
            if not m:
                raise RuntimeError(f"Unparseable date in {p.name}")
            day = dt.datetime.strptime(m.group(1) + m.group(2), "%Y%j").date()
            if day in by_day:
                raise RuntimeError(f"Duplicate {tile} date {day}")
            by_day[day] = p
        expected = set(dates())
        if set(by_day) != expected:
            raise RuntimeError(
                f"{tile} date inventory mismatch: missing={len(expected-set(by_day))}, "
                f"extra={len(set(by_day)-expected)}"
            )
        file_maps[tile] = by_day
        ul, lr = tile_geometry(by_day[START])
        tile_bounds[tile] = {"upper_left": ul, "lower_right": lr}
        shapes = [(geom, int(pid)) for geom, pid in
                  zip(gdf.geometry, gdf["province_id"])]
        mask = rasterize(
            shapes,
            out_shape=(N, N),
            transform=Affine(PIXEL, 0, ul[0], 0, -PIXEL, ul[1]),
            fill=0,
            dtype="uint8",
            all_touched=False,
        )
        tile_masks[tile] = mask
        tile_counts[tile] = np.bincount(mask.ravel(), minlength=nprov + 1).astype(np.int64)

    edge_delta = tile_bounds["h21v05"]["upper_left"][0] - tile_bounds["h20v05"]["lower_right"][0]
    if abs(edge_delta) > 0.01:
        raise RuntimeError(f"Tile edges are not contiguous: {edge_delta} m")
    total_pixels = tile_counts["h20v05"] + tile_counts["h21v05"]

    daily_rows = []
    national_rows = []
    tile_missing_events = {t: [] for t in TILES}
    direct_cgf_mismatches = 0
    metadata_sequence_errors = 0
    dates_with_any_missing = set()

    for date_index, day in enumerate(dates(), start=1):
        acc = defaultdict(lambda: np.zeros(nprov + 1, dtype=np.float64))
        missing_tiles_today = 0
        for tile in TILES:
            path = file_maps[tile][day]
            h = SD(str(path), SDC.READ)
            try:
                attrs = h.attributes()
                missing_input = int(attrs.get("Missing days MODIS 10A1 tile count", 0)) > 0
                first_flag = attrs.get("First Day of series")
                raw_series_day = int(attrs.get("Time Series Day"))
                decoded_series_day = raw_series_day % 256
                water_start = dt.date(day.year if day.month >= 10 else day.year - 1, 10, 1)
                expected_series_day = (day - water_start).days + 1
                expected_first = (day.month == 10 and day.day == 1)
                if decoded_series_day != expected_series_day % 256 or first_flag != ("Y" if expected_first else "N"):
                    metadata_sequence_errors += 1

                gid_grid = tile_masks[tile]
                gid = gid_grid.ravel()
                if missing_input:
                    missing_tiles_today += 1
                    tile_missing_events[tile].append(str(day))
                    dates_with_any_missing.add(str(day))
                    acc["missing_tile_input_pixels"] += tile_counts[tile]
                    acc["missing_tile_input_tile_count"] += (tile_counts[tile] > 0).astype(np.int64)
                    continue

                arrays = {name: h.select(name).get() for name in SDS}
            finally:
                h.end()

            cgf = arrays["CGF_NDSI_Snow_Cover"].ravel()
            persistence = arrays["Cloud_Persistence"].ravel()
            qa = arrays["Basic_QA"].ravel()
            flags = arrays["Algorithm_Flags_QA"].ravel()
            current = arrays["MOD10A1_NDSI_Snow_Cover"].ravel()
            in_syria = gid > 0

            direct = (
                in_syria & (persistence == 0) & (current <= 100) &
                (qa <= 2) & ((flags & 1) == 0)
            )
            direct_snow = direct & (current > 0)
            direct_strict = direct & ((flags & STRICT_EXCLUDE_BITS) == 0)
            direct_strict_snow = direct_strict & (current > 0)

            acc["direct_valid"] += bincount_by_province(gid, direct, nprov)
            acc["direct_snow"] += bincount_by_province(gid, direct_snow, nprov)
            acc["direct_ndsi_sum"] += weighted_sum_by_province(gid, direct, current, nprov)
            acc["direct_strict_valid"] += bincount_by_province(gid, direct_strict, nprov)
            acc["direct_strict_snow"] += bincount_by_province(gid, direct_strict_snow, nprov)
            acc["direct_qa0"] += bincount_by_province(gid, direct & (qa == 0), nprov)
            acc["direct_qa1"] += bincount_by_province(gid, direct & (qa == 1), nprov)
            acc["direct_qa2"] += bincount_by_province(gid, direct & (qa == 2), nprov)

            same_day_cgf = in_syria & (persistence == 0) & (current <= 100) & (cgf <= 100)
            mismatch = same_day_cgf & (current != cgf)
            direct_cgf_mismatches += int(mismatch.sum())

            gap = (
                in_syria & (persistence > 0) & (persistence < 255) &
                (cgf <= 100) & (qa <= 2) & ((flags & 1) == 0)
            )
            gap_snow = gap & (cgf > 0)
            acc["gap_valid"] += bincount_by_province(gid, gap, nprov)
            acc["gap_snow"] += bincount_by_province(gid, gap_snow, nprov)
            acc["gap_ndsi_sum"] += weighted_sum_by_province(gid, gap, cgf, nprov)

            for label, predicate in AGE_BINS.items():
                age = gap & predicate(persistence)
                age_snow = age & (cgf > 0)
                acc[f"gap_age_{label}_valid"] += bincount_by_province(gid, age, nprov)
                acc[f"gap_age_{label}_snow"] += bincount_by_province(gid, age_snow, nprov)
                acc[f"gap_age_{label}_sum"] += weighted_sum_by_province(gid, age, cgf, nprov)

        def make_row(pid: int, province: str):
            def value(key):
                if pid == 0 and key == "missing_tile_input_tile_count":
                    return float(missing_tiles_today)
                return float(acc[key][1:].sum()) if pid == 0 else float(acc[key][pid])
            total = int(total_pixels[1:].sum()) if pid == 0 else int(total_pixels[pid])
            direct_valid = int(value("direct_valid"))
            gap_valid = int(value("gap_valid"))
            row = {
                "date": str(day),
                "province_id": pid,
                "province_name": province,
                "polygon_pixel_centers": total,
                "missing_tile_input_pixel_centers": int(value("missing_tile_input_pixels")),
                "missing_tile_input_tile_count": int(value("missing_tile_input_tile_count")),
                "tile_input_pixel_share_available": ratio(
                    total - int(value("missing_tile_input_pixels")), total
                ),
                "direct_valid_pixel_count": direct_valid,
                "direct_valid_share_of_polygon_pixel_centers": ratio(direct_valid, total),
                "direct_snow_positive_pixel_count": int(value("direct_snow")),
                "direct_snow_positive_fraction_of_valid": ratio(int(value("direct_snow")), direct_valid),
                "direct_ndsi_sum_0_100": value("direct_ndsi_sum"),
                "direct_mean_ndsi_0_100": ratio(value("direct_ndsi_sum"), direct_valid),
                "direct_qa0_count": int(value("direct_qa0")),
                "direct_qa1_count": int(value("direct_qa1")),
                "direct_qa2_count": int(value("direct_qa2")),
                "direct_strict_valid_count": int(value("direct_strict_valid")),
                "direct_strict_snow_count": int(value("direct_strict_snow")),
                "direct_strict_snow_fraction": ratio(value("direct_strict_snow"), value("direct_strict_valid")),
                "gapfilled_valid_pixel_count": gap_valid,
                "gapfilled_valid_share_of_polygon_pixel_centers": ratio(gap_valid, total),
                "gapfilled_snow_positive_pixel_count": int(value("gap_snow")),
                "gapfilled_snow_positive_fraction_of_valid": ratio(int(value("gap_snow")), gap_valid),
                "gapfilled_ndsi_sum_0_100": value("gap_ndsi_sum"),
                "gapfilled_mean_ndsi_0_100": ratio(value("gap_ndsi_sum"), gap_valid),
            }
            for label in AGE_BINS:
                v = int(value(f"gap_age_{label}_valid"))
                snow = int(value(f"gap_age_{label}_snow"))
                sm = value(f"gap_age_{label}_sum")
                row[f"gap_age_{label}_valid_count"] = v
                row[f"gap_age_{label}_snow_count"] = snow
                row[f"gap_age_{label}_snow_fraction"] = ratio(snow, v)
                row[f"gap_age_{label}_mean_ndsi_0_100"] = ratio(sm, v)
            return row

        for pid, province in zip(gdf["province_id"], gdf["adm1_name"]):
            daily_rows.append(make_row(int(pid), str(province)))
        national_rows.append(make_row(0, "Syria"))

        if date_index % 30 == 0:
            print(f"PROCESSED {date_index}/{(END-START).days+1} days", flush=True)

    def monthly_aggregate(rows):
        grouped = {}
        for r in rows:
            month = r["date"][:7]
            key = (month, r["province_id"], r["province_name"])
            if key not in grouped:
                grouped[key] = defaultdict(float)
                grouped[key]["month"] = month
                grouped[key]["province_id"] = r["province_id"]
                grouped[key]["province_name"] = r["province_name"]
            g = grouped[key]
            for col in (
                "polygon_pixel_centers", "missing_tile_input_pixel_centers",
                "missing_tile_input_tile_count", "direct_valid_pixel_count",
                "direct_snow_positive_pixel_count", "direct_ndsi_sum_0_100",
                "direct_qa0_count", "direct_qa1_count", "direct_qa2_count",
                "direct_strict_valid_count", "direct_strict_snow_count",
                "gapfilled_valid_pixel_count", "gapfilled_snow_positive_pixel_count",
                "gapfilled_ndsi_sum_0_100",
            ):
                g[col] += float(r[col] or 0)
            for label in AGE_BINS:
                for suffix in ("valid_count", "snow_count"):
                    col = f"gap_age_{label}_{suffix}"
                    g[col] += float(r[col] or 0)
                g[f"gap_age_{label}_ndsi_sum"] += (
                    float(r[f"gap_age_{label}_mean_ndsi_0_100"] or 0) *
                    float(r[f"gap_age_{label}_valid_count"] or 0)
                )
        out = []
        for key in sorted(grouped):
            g = grouped[key]
            days_in_group = sum(1 for r in rows if r["date"][:7] == g["month"])
            total_pixel_days = g["polygon_pixel_centers"]
            direct_n = g["direct_valid_pixel_count"]
            gap_n = g["gapfilled_valid_pixel_count"]
            row = {
                "month": g["month"], "province_id": int(g["province_id"]),
                "province_name": g["province_name"],
                "polygon_pixel_days": int(total_pixel_days),
                "missing_tile_input_pixel_days": int(g["missing_tile_input_pixel_centers"]),
                "missing_tile_input_tile_days": int(g["missing_tile_input_tile_count"]),
                "direct_valid_pixel_days": int(direct_n),
                "mean_daily_direct_valid_share_of_polygon_pixels": ratio(direct_n, total_pixel_days),
                "direct_snow_positive_pixel_days": int(g["direct_snow_positive_pixel_count"]),
                "direct_snow_positive_fraction_of_valid": ratio(g["direct_snow_positive_pixel_count"], direct_n),
                "direct_mean_ndsi_0_100": ratio(g["direct_ndsi_sum_0_100"], direct_n),
                "direct_qa0_pixel_days": int(g["direct_qa0_count"]),
                "direct_qa1_pixel_days": int(g["direct_qa1_count"]),
                "direct_qa2_pixel_days": int(g["direct_qa2_count"]),
                "direct_strict_valid_pixel_days": int(g["direct_strict_valid_count"]),
                "direct_strict_snow_pixel_days": int(g["direct_strict_snow_count"]),
                "direct_strict_snow_fraction": ratio(g["direct_strict_snow_count"], g["direct_strict_valid_count"]),
                "gapfilled_valid_pixel_days": int(gap_n),
                "mean_daily_gapfilled_valid_share_of_polygon_pixels": ratio(gap_n, total_pixel_days),
                "gapfilled_snow_positive_pixel_days": int(g["gapfilled_snow_positive_pixel_count"]),
                "gapfilled_snow_positive_fraction_of_valid": ratio(g["gapfilled_snow_positive_pixel_count"], gap_n),
                "gapfilled_mean_ndsi_0_100": ratio(g["gapfilled_ndsi_sum_0_100"], gap_n),
            }
            for label in AGE_BINS:
                v = g[f"gap_age_{label}_valid_count"]
                s = g[f"gap_age_{label}_snow_count"]
                sm = g[f"gap_age_{label}_ndsi_sum"]
                row[f"gap_age_{label}_valid_pixel_days"] = int(v)
                row[f"gap_age_{label}_snow_pixel_days"] = int(s)
                row[f"gap_age_{label}_snow_fraction"] = ratio(s, v)
                row[f"gap_age_{label}_mean_ndsi_0_100"] = ratio(sm, v)
            out.append(row)
        return out

    monthly_rows = monthly_aggregate(daily_rows)
    monthly_national = monthly_aggregate(national_rows)
    write_csv(OUT / "mod10a1f_daily_governorate_2023_2025.csv", daily_rows)
    write_csv(OUT / "mod10a1f_daily_national_2023_2025.csv", national_rows)
    write_csv(OUT / "mod10a1f_monthly_governorate_2023_2025.csv", monthly_rows)
    write_csv(OUT / "mod10a1f_monthly_national_2023_2025.csv", monthly_national)

    report = {
        "source": "MOD10A1F Collection 6.1 / V061",
        "period": [str(START), str(END)],
        "days": (END - START).days + 1,
        "tiles": list(TILES),
        "governorates": nprov,
        "method": {
            "spatial": "Pixel-center rasterization on MODIS sinusoidal grid; 463.31271653 m",
            "direct": "Cloud_Persistence=0; MOD10A1_NDSI_Snow_Cover 0..100; Basic_QA 0..2; exclude inland-water bit",
            "gapfilled": "Cloud_Persistence>0; CGF_NDSI_Snow_Cover 0..100; inherited Basic_QA 0..2; exclude inland-water bit",
            "age_bins": list(AGE_BINS),
            "strict_sensitivity": "Exclude Algorithm_Flags_QA bits 1,2,5,7 from direct subset",
            "snow_presence": "NDSI value >0 denotes a positive snow-detection value; this is not fractional snow-covered area",
            "denominator": "Governorate pixel centers; includes boundary polygon pixels regardless of static land/water classification",
            "missing_tile_input": "If Missing days MODIS 10A1 tile count >0, exclude that tile-day from direct and ordinary gap-filled summaries; count its polygon pixels separately",
        },
        "missing_tile_input_dates_by_tile": tile_missing_events,
        "unique_dates_with_any_missing_tile_input": sorted(dates_with_any_missing),
        "direct_cgf_same_day_mismatch_pixels": direct_cgf_mismatches,
        "time_series_metadata_sequence_errors": metadata_sequence_errors,
        "daily_governorate_rows": len(daily_rows),
        "daily_national_rows": len(national_rows),
        "monthly_governorate_rows": len(monthly_rows),
        "monthly_national_rows": len(monthly_national),
        "warnings": [
            "MOD10A1F is a same-sensor snow indicator, not independent ground validation of VIIRS residual snow.",
            "Cloud_Persistence>0 is called persistence-filled, not cloud-only, because orbit/swath and missing-tile gaps can also increment it.",
            "QA and Algorithm_Flags_QA on persistence-filled cells are inherited from the previous clear observation, not current-day quality.",
            "Pixel-center governorate masks are not fractional-area-weighted; the reported positive-pixel fraction is not physical fractional snow-covered area.",
            "Missing MOD10A1 tile days are excluded from same-day observation metrics and listed separately.",
        ],
    }
    (OUT / "mod10a1f_daily_summary_metadata_2023_2025.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("FINAL_REPORT", json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    build()
