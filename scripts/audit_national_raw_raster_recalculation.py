from pathlib import Path
import csv
import re
import math
import json
import collections
import numpy as np
import h5py

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/rasters"
PROC = ROOT / "data/processed/spatial_pilot"
OUT = ROOT / "data/readiness/project_closure_2026_11"


def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def val(x):
    try:
        z = float(x)
        return z if math.isfinite(z) else None
    except (TypeError, ValueError, OverflowError):
        return None


def check(out, month, domain, field, raw):
    if field not in out:
        return None
    got = val(out[field])
    if got is None:
        return {
            "month": month,
            "domain": domain,
            "field": field,
            "raw": raw,
            "output": out[field],
            "status": "FAIL",
            "detail": "not finite numeric",
        }
    if isinstance(raw, (int, np.integer)):
        ok = int(raw) == int(got)
        delta = int(got) - int(raw)
    else:
        delta = abs(float(raw) - got)
        tol = (
            max(5.1e-5, abs(float(raw)) * 1e-10)
            if field != "radiance_sum_float64"
            else max(1e-4, abs(float(raw)) * 1e-10)
        )
        ok = delta <= tol
    return {
        "month": month,
        "domain": domain,
        "field": field,
        "raw": raw,
        "output": got,
        "status": "PASS" if ok else "FAIL",
        "detail": f"delta={delta}",
    }


def main():
    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent
    ensure_outputs_absent(
        (
            OUT / "national_raw_raster_recalculation_v2.csv",
            OUT / "national_raw_raster_recalculation_summary_v2.json",
        )
    )
    # Reuse monthly masks and geometry logic as independent raw audit; all gov masks union.
    import geopandas as gpd
    import rasterio.features
    from rasterio.transform import from_bounds

    gdf = (
        gpd.read_file(
            ROOT / "data/processed/boundaries/syria_adm.gpkg", layer="adm1_governorates"
        )
        .to_crs("EPSG:4326")
        .sort_values("adm1_pcode")
    )
    tiles = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
    shape = (2400, 2400)
    masks = {
        t: {
            r.adm1_pcode: rasterio.features.rasterize(
                [(r.geometry, 1)],
                out_shape=shape,
                transform=from_bounds(*b, 2400, 2400),
                all_touched=False,
            ).astype(bool)
            for r in gdf.itertuples()
        }
        for t, b in tiles.items()
    }
    gran = collections.defaultdict(dict)
    for p in RAW.glob("VNP46A3.A*.h5"):
        m = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", p.name)
        if m:
            from datetime import datetime

            mo = datetime.strptime(m.group(1) + m.group(2), "%Y%j").strftime("%Y_%m")
            gran[mo][m.group(3)] = p
    outrows = []
    for mo, pair in sorted(gran.items()):
        npth = PROC / mo / f"national_metrics_{mo}.csv"
        if not npth.exists():
            continue
        if not all(t in pair for t in tiles):
            continue
        arrays = {t: {} for t in tiles}
        for t, p in pair.items():
            with h5py.File(p, "r") as h:
                d = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                for key, short in [
                    ("AllAngle_Composite_Snow_Free", "rad"),
                    ("AllAngle_Composite_Snow_Free_Quality", "qa"),
                    ("AllAngle_Composite_Snow_Free_Num", "num"),
                    ("Land_Water_Mask", "lwm"),
                ]:
                    a = d[key][:]
                    arrays[t][short] = np.concatenate(
                        [a[masks[t][code]] for code in masks[t]]
                    )
        rad = np.concatenate([arrays[t]["rad"] for t in tiles])
        qa = np.concatenate([arrays[t]["qa"] for t in tiles])
        num = np.concatenate([arrays[t]["num"] for t in tiles])
        lwm = np.concatenate([arrays[t]["lwm"] for t in tiles])
        fill = (rad == -999.9) | (~np.isfinite(rad))
        valid = ~fill
        rv = rad[valid]
        rv64 = rv.astype(np.float64)
        qcnt = {k: int((qa == k).sum()) for k in [0, 1, 2, 255]}
        lcnt = {k: int((lwm == k).sum()) for k in [0, 1, 2, 3, 5, 255]}
        nv = num[valid]
        raw = {
            "total_pixels": len(rad),
            "valid_pixels": int(valid.sum()),
            "fill_pixels": int(fill.sum()),
            "valid_coverage_pct": round(valid.sum() / len(rad) * 100, 4),
            "radiance_sum_float64": float(rv64.sum(dtype=np.float64)),
            "mean_radiance": float(rv64.sum(dtype=np.float64) / len(rv)),
            "median_radiance": float(np.median(rv)),
            "p25_radiance": float(np.percentile(rv, 25, method="linear")),
            "p75_radiance": float(np.percentile(rv, 75, method="linear")),
            "p95_radiance": float(np.percentile(rv, 95, method="linear")),
            "p99_radiance": float(np.percentile(rv, 99, method="linear")),
            "min_radiance": float(rv.min()),
            "max_radiance": float(rv.max()),
            "zero_radiance_count": int((rv == 0).sum()),
            "positive_radiance_count": int((rv > 0).sum()),
            "zero_radiance_pct": round((rv == 0).sum() / len(rv) * 100, 4),
            "num_mean": float(nv.mean(dtype=np.float64)),
            "num_median": float(np.median(nv)),
            "num_min": int(nv.min()),
            "num_max": int(nv.max()),
            "pip_lit_gt1_count": int((rv > 1.0).sum()),
            "pip_lit_gt1_pct": round((rv > 1.0).sum() / len(rv) * 100, 4),
        }
        for k, v in qcnt.items():
            raw[f"q{k}_count"] = v
        for k, v in lcnt.items():
            raw[
                f"class_{k}_"
                + {
                    0: "land_desert",
                    1: "land_no_desert",
                    2: "inland_water",
                    3: "sea_water",
                    5: "coastal",
                    255: "fill",
                }[k]
                + "_count"
            ] = v
        outs = rows(npth)
        if len(outs) != 1:
            outrows.append(
                {
                    "month": mo,
                    "domain": "national_metrics",
                    "field": "row_count",
                    "raw": 1,
                    "output": len(outs),
                    "status": "FAIL",
                }
            )
            continue
        for f, v in raw.items():
            res = check(outs[0], mo, "national_metrics", f, v)
            if res:
                outrows.append(res)
        for stem, domain in [
            ("national_quality", "national_quality"),
            ("national_land_water", "national_land_water"),
        ]:
            p = PROC / mo / f"{stem}_{mo}.csv"
            if not p.exists():
                continue
            rr = rows(p)
            if len(rr) != 1:
                outrows.append(
                    {
                        "month": mo,
                        "domain": domain,
                        "field": "row_count",
                        "raw": 1,
                        "output": len(rr),
                        "status": "FAIL",
                    }
                )
                continue
            fields = (
                {
                    **{f"q{k}_count": qcnt[k] for k in qcnt},
                    "num_valid_pixels": len(nv),
                    "num_sum": int(nv.sum(dtype=np.uint64)),
                    "num_mean": raw["num_mean"],
                    "num_median": raw["num_median"],
                    "num_min": raw["num_min"],
                    "num_max": raw["num_max"],
                    "num_zero_count": int((nv == 0).sum()),
                    "num_fill_count": int((num == 65535).sum()),
                    "total_pixels": len(rad),
                }
                if domain == "national_quality"
                else {
                    **{
                        f"class_{k}_"
                        + {
                            0: "land_desert",
                            1: "land_no_desert",
                            2: "inland_water",
                            3: "sea_water",
                            5: "coastal",
                            255: "fill",
                        }[k]
                        + "_count": lcnt[k]
                        for k in lcnt
                    },
                    "total_pixels": len(rad),
                }
            )
            for f, v in fields.items():
                res = check(rr[0], mo, domain, f, v)
                if res:
                    outrows.append(res)
        print(
            mo,
            "checks",
            sum(x["month"] == mo for x in outrows),
            "fails",
            sum(x["month"] == mo and x["status"] == "FAIL" for x in outrows),
            flush=True,
        )
    p = OUT / "national_raw_raster_recalculation_v2.csv"
    with p.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "month",
                "domain",
                "field",
                "raw",
                "output",
                "status",
                "detail",
            ],
        )
        w.writeheader()
        w.writerows(outrows)
    summary = {
        "months_checked": len(set(x["month"] for x in outrows)),
        "checks": len(outrows),
        "status_counts": dict(collections.Counter(x["status"] for x in outrows)),
    }
    (OUT / "national_raw_raster_recalculation_summary_v2.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print("FINAL", summary, flush=True)


if __name__ == "__main__":
    main()
