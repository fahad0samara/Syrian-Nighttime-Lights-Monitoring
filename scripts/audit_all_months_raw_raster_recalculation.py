from pathlib import Path
from datetime import datetime
import re
import csv
import json
import math
import collections
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/rasters"
PROC = ROOT / "data/processed/spatial_pilot"
OUT = ROOT / "data/readiness/project_closure_2026_11"
BOUND = ROOT / "data/processed/boundaries/syria_adm.gpkg"
TILE_BOUNDS = {"h21v05": (30.0, 30.0, 40.0, 40.0), "h22v05": (40.0, 30.0, 50.0, 40.0)}
SHAPE = (2400, 2400)
FIELDS = [
    "AllAngle_Composite_Snow_Free",
    "AllAngle_Composite_Snow_Free_Quality",
    "Land_Water_Mask",
]


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def fnum(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError, OverflowError):
        return None


def add(checks, month, gov, domain, field, expected, observed, status, detail=""):
    checks.append(
        {
            "month": month,
            "adm1_pcode": gov,
            "domain": domain,
            "field": field,
            "expected_raw": expected,
            "observed_output": observed,
            "status": status,
            "detail": detail,
        }
    )


def compare(checks, month, gov, domain, field, raw, output, tol=5.1e-5):
    if output is None:
        add(
            checks,
            month,
            gov,
            domain,
            field,
            raw,
            "MISSING",
            "REVIEW",
            "field absent from existing output",
        )
    elif isinstance(raw, (int, np.integer)):
        ok = int(raw) == int(output)
        add(
            checks,
            month,
            gov,
            domain,
            field,
            int(raw),
            output,
            "PASS" if ok else "FAIL",
        )
    else:
        ov = fnum(output)
        if ov is None:
            add(
                checks,
                month,
                gov,
                domain,
                field,
                raw,
                output,
                "FAIL",
                "output is not finite numeric",
            )
        else:
            delta = abs(float(raw) - ov)
            add(
                checks,
                month,
                gov,
                domain,
                field,
                raw,
                ov,
                "PASS" if delta <= tol else "FAIL",
                f"abs_delta={delta:.10g}; tolerance={tol}",
            )


def main():
    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent
    ensure_outputs_absent(
        (
            OUT / "monthly_raw_raster_recalculation_v2.csv",
            OUT / "monthly_raw_raster_recalculation_summary_v2.csv",
            OUT / "monthly_raw_raster_recalculation_summary_v2.json",
        )
    )

    import h5py
    import geopandas as gpd
    import rasterio.features
    from rasterio.transform import from_bounds

    # Find exactly one source granule per month/tile.
    granules = collections.defaultdict(dict)
    for p in RAW.glob("VNP46A3.A*.h5"):
        m = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", p.name)
        if not m:
            continue
        year, doy, tile = int(m.group(1)), int(m.group(2)), m.group(3)
        month = datetime.strptime(f"{year}{doy:03d}", "%Y%j").strftime("%Y_%m")
        if tile in granules[month]:
            raise SystemExit(f"Duplicate raw granules for {month} {tile}")
        granules[month][tile] = p

    gdf = gpd.read_file(BOUND, layer="adm1_governorates")
    if len(gdf) != 14 or gdf["adm1_pcode"].nunique() != 14:
        raise SystemExit("Boundary must contain 14 unique ADM1 codes")
    if gdf.crs is None:
        raise SystemExit("Boundary CRS missing")
    # Tile transforms are geographic grid bounds; boundary coordinates transformed if needed.
    gdf = gdf.to_crs("EPSG:4326").sort_values("adm1_pcode").reset_index(drop=True)
    masks = {}
    for tile, bounds in TILE_BOUNDS.items():
        transform = from_bounds(*bounds, SHAPE[1], SHAPE[0])
        masks[tile] = {}
        for _, row in gdf.iterrows():
            masks[tile][row["adm1_pcode"]] = rasterio.features.rasterize(
                [(row.geometry, 1)],
                out_shape=SHAPE,
                transform=transform,
                all_touched=False,
                fill=0,
                dtype="uint8",
            ).astype(bool)

    checks = []
    monthly = []
    for month in sorted(granules):
        pair = granules[month]
        if set(pair) != set(TILE_BOUNDS):
            monthly.append(
                {
                    "month": month,
                    "status": "MISSING_TILE",
                    "detail": ",".join(sorted(pair)),
                }
            )
            continue
        folder = PROC / month
        mp = folder / f"governorate_metrics_{month}.csv"
        qp = folder / f"governorate_quality_{month}.csv"
        lp = folder / f"governorate_land_water_{month}.csv"
        if not mp.exists():
            monthly.append(
                {"month": month, "status": "MISSING_METRICS_CSV", "detail": str(mp)}
            )
            continue
        mrows = {r.get("adm1_pcode"): r for r in read_csv(mp)}
        qrows = {r.get("adm1_pcode"): r for r in read_csv(qp)} if qp.exists() else {}
        lrows = {r.get("adm1_pcode"): r for r in read_csv(lp)} if lp.exists() else {}
        tiledata = {}
        for tile, p in pair.items():
            with h5py.File(p, "r") as h:
                ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                tiledata[tile] = {k: ds[k][:] for k in FIELDS}
            if tiledata[tile][FIELDS[0]].shape != SHAPE:
                raise SystemExit(f"Unexpected shape {month} {tile}")
        month_fail = month_review = 0
        for code in masks["h21v05"]:
            rad_parts = []
            qa_parts = []
            lwm_parts = []
            footprint = 0
            for tile in TILE_BOUNDS:
                mask = masks[tile][code]
                footprint += int(mask.sum())
                dat = tiledata[tile]
                rad_parts.append(dat[FIELDS[0]][mask])
                qa_parts.append(dat[FIELDS[1]][mask])
                lwm_parts.append(dat[FIELDS[2]][mask])
            rad = np.concatenate(rad_parts)
            qa = np.concatenate(qa_parts)
            lwm = np.concatenate(lwm_parts)
            fill = (rad == -999.9) | (~np.isfinite(rad))
            valid = ~fill
            rv32 = rad[valid]
            rv = rv32.astype(np.float64, copy=False)
            q_counts = {int(k): int((qa == k).sum()) for k in [0, 1, 2, 255]}
            q_valid_counts = {
                int(k): int((qa[valid] == k).sum()) for k in [0, 1, 2, 255]
            }
            lwm_counts = {int(k): int((lwm == k).sum()) for k in [0, 1, 2, 3, 5, 255]}
            neg_nonfill = int(((rad < 0) & (~fill)).sum())
            raw_metrics = {
                "total_pixels": int(footprint),
                "valid_pixels": int(valid.sum()),
                "fill_pixels": int(fill.sum()),
                "mean_radiance": float(np.mean(rv, dtype=np.float64))
                if rv.size
                else None,
                "median_radiance": float(np.percentile(rv32, 50, method="linear"))
                if rv.size
                else None,
                "p25_radiance": float(np.percentile(rv32, 25, method="linear"))
                if rv.size
                else None,
                "p75_radiance": float(np.percentile(rv32, 75, method="linear"))
                if rv.size
                else None,
                "p95_radiance": float(np.percentile(rv32, 95, method="linear"))
                if rv.size
                else None,
                "p99_radiance": float(np.percentile(rv32, 99, method="linear"))
                if rv.size
                else None,
                "max_radiance": float(np.max(rv)) if rv.size else None,
                "radiance_sum_float64": float(np.sum(rv, dtype=np.float64)),
                "zero_radiance_count": int((rv == 0).sum()),
                "positive_radiance_count": int((rv > 0).sum()),
            }
            mr = mrows.get(code)
            if mr is None:
                add(
                    checks,
                    month,
                    code,
                    "metrics",
                    "row",
                    14,
                    "MISSING",
                    "FAIL",
                    "governorate row missing",
                )
                month_fail += 1
                continue
            for field in ["total_pixels", "valid_pixels", "fill_pixels"]:
                compare(
                    checks,
                    month,
                    code,
                    "metrics",
                    field,
                    raw_metrics[field],
                    mr.get(field),
                )
            for field in [
                "mean_radiance",
                "median_radiance",
                "p25_radiance",
                "p75_radiance",
                "p95_radiance",
                "p99_radiance",
                "max_radiance",
                "radiance_sum_float64",
            ]:
                if field in mr and raw_metrics[field] is not None:
                    compare(
                        checks,
                        month,
                        code,
                        "metrics",
                        field,
                        raw_metrics[field],
                        mr.get(field),
                        tol=5.1e-5
                        if field != "radiance_sum_float64"
                        else max(1e-4, abs(raw_metrics[field]) * 1e-10),
                    )
            # QA rows: compare whatever count naming generation exposes.
            qr = qrows.get(code)
            if qr:
                for k in [0, 1, 2, 255]:
                    candidates = [f"q{k}_count_all", f"q{k}_count"]
                    col = next((c for c in candidates if c in qr), None)
                    if col:
                        compare(
                            checks,
                            month,
                            code,
                            "quality",
                            col,
                            q_counts[k],
                            qr.get(col),
                        )
                for k in [0, 1, 2]:
                    col = f"q{k}_count_valid_rad"
                    if col in qr:
                        compare(
                            checks,
                            month,
                            code,
                            "quality",
                            col,
                            q_valid_counts[k],
                            qr.get(col),
                        )
            # LWM
            lr = lrows.get(code)
            if lr:
                for k, label in [
                    (0, "class_0_land_desert_count"),
                    (1, "class_1_land_no_desert_count"),
                    (2, "class_2_inland_water_count"),
                    (3, "class_3_sea_water_count"),
                    (5, "class_5_coastal_count"),
                    (255, "class_255_fill_count"),
                ]:
                    if label in lr:
                        compare(
                            checks,
                            month,
                            code,
                            "land_water",
                            label,
                            lwm_counts[k],
                            lr.get(label),
                        )
            # Raw diagnostic checks, not compared with historical output
            add(
                checks,
                month,
                code,
                "raw_diagnostics",
                "negative_nonfill_radiance_count",
                neg_nonfill,
                "NOT_APPLICABLE",
                "INFO",
                "finite negative values other than exact Fill; review product semantics if nonzero",
            )
            add(
                checks,
                month,
                code,
                "raw_diagnostics",
                "QA_class_sum",
                sum(q_counts.values()),
                footprint,
                "PASS" if sum(q_counts.values()) == footprint else "FAIL",
            )
            add(
                checks,
                month,
                code,
                "raw_diagnostics",
                "LWM_class_sum",
                sum(lwm_counts.values()),
                footprint,
                "PASS" if sum(lwm_counts.values()) == footprint else "FAIL",
            )
        statuses = collections.Counter(
            x["status"] for x in checks if x["month"] == month
        )
        month_fail = statuses["FAIL"]
        month_review = statuses["REVIEW"]
        monthly.append(
            {
                "month": month,
                "status": "PASS"
                if month_fail == 0 and month_review == 0
                else ("FAIL" if month_fail else "REVIEW"),
                "governorates": 14,
                "metrics_rows": len(mrows),
                "quality_rows": len(qrows),
                "lwm_rows": len(lrows),
                "checks": sum(statuses.values()),
                "pass": statuses["PASS"],
                "fail": month_fail,
                "review": month_review,
                "raw_files": ";".join(pair[t].name for t in sorted(pair)),
            }
        )
        print(
            month,
            monthly[-1]["status"],
            "checks",
            monthly[-1]["checks"],
            "pass",
            statuses["PASS"],
            "fail",
            month_fail,
            "review",
            month_review,
            flush=True,
        )

    for name, rows in [
        ("monthly_raw_raster_recalculation_v2.csv", checks),
        ("monthly_raw_raster_recalculation_summary_v2.csv", monthly),
    ]:
        path = OUT / name
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            if rows:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
    summary = {
        "months_with_raw_pairs": len(granules),
        "months_processed": len(monthly),
        "checks": len(checks),
        "statuses": dict(collections.Counter(x["status"] for x in checks)),
        "monthly_statuses": dict(collections.Counter(x["status"] for x in monthly)),
        "method": "Independent per-governorate recalculation from raw VNP46A3 HDF5 arrays; pixel-center inclusion; exact radiance Fill -999.9 plus non-finite excluded; valid zero retained; historical percentile comparisons reproduce source scripts operating on float32 arrays (NumPy linear method); means and sums use float64; no production files modified.",
    }
    (OUT / "monthly_raw_raster_recalculation_summary_v2.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print("FINAL", json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
