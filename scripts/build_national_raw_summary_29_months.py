from pathlib import Path
from datetime import datetime
import re
import csv
import json
import hashlib
import collections

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution: python scripts/<builder>.py
    from staged_output_set import run_staged_output_set
import numpy as np
import h5py
import geopandas as gpd
import rasterio.features
from rasterio.transform import from_bounds

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
OUT = ROOT / "data/processed/release_candidate_2026_11"
BOUND = ROOT / "data/processed/boundaries/syria_adm.gpkg"
tiles = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
shape = (2400, 2400)


def _build_into(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    gdf = (
        gpd.read_file(BOUND, layer="adm1_governorates")
        .to_crs("EPSG:4326")
        .sort_values("adm1_pcode")
    )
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
    boundary_hash = hashlib.sha256(BOUND.read_bytes()).hexdigest()
    gran = collections.defaultdict(dict)
    for p in RAW.glob("VNP46A3.A*.h5"):
        m = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", p.name)
        if m:
            gran[datetime.strptime(m.group(1) + m.group(2), "%Y%j").strftime("%Y_%m")][
                m.group(3)
            ] = p
    rows = []
    for mo, pair in sorted(gran.items()):
        if set(pair) != set(tiles):
            raise SystemExit(f"Incomplete tile pair {mo}: {list(pair)}")
        radparts = []
        qparts = []
        nparts = []
        lwmparts = []
        for t, p in pair.items():
            with h5py.File(p, "r") as h:
                ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                arrays = {
                    k: ds[k][:]
                    for k in [
                        "AllAngle_Composite_Snow_Free",
                        "AllAngle_Composite_Snow_Free_Quality",
                        "AllAngle_Composite_Snow_Free_Num",
                        "Land_Water_Mask",
                    ]
                }
            for code in masks[t]:
                m = masks[t][code]
                radparts.append(arrays["AllAngle_Composite_Snow_Free"][m])
                qparts.append(arrays["AllAngle_Composite_Snow_Free_Quality"][m])
                nparts.append(arrays["AllAngle_Composite_Snow_Free_Num"][m])
                lwmparts.append(arrays["Land_Water_Mask"][m])
        rad = np.concatenate(radparts)
        qa = np.concatenate(qparts)
        num = np.concatenate(nparts)
        lwm = np.concatenate(lwmparts)
        fill = (rad == np.float32(-999.9)) | (~np.isfinite(rad))
        valid = ~fill
        rv = rad[valid]
        rv64 = rv.astype(np.float64)
        nv = num[valid]
        numfill = nv == 65535
        nvok = nv[~numfill]
        qcnt = {k: int((qa == k).sum()) for k in [0, 1, 2, 255]}
        lcnt = {k: int((lwm == k).sum()) for k in [0, 1, 2, 3, 5, 255]}
        otherqa = int((~np.isin(qa, [0, 1, 2, 255])).sum())
        otherlwm = int((~np.isin(lwm, [0, 1, 2, 3, 5, 255])).sum())
        sources = {
            t: {
                "file": pair[t].name,
                "sha256": hashlib.sha256(pair[t].read_bytes()).hexdigest(),
                "size_bytes": pair[t].stat().st_size,
            }
            for t in tiles
        }
        row = {
            "month": mo,
            "product": "VNP46A3_C2.0_Suomi-NPP",
            "schema_version": "raw_national_v1",
            "reconstruction_status": "DERIVED_FROM_RAW_HDF5_NOT_A_HISTORICAL_PRODUCTION_BACKFILL",
            "boundary_sha256": boundary_hash,
            "boundary_layer": "adm1_governorates",
            "adm1_count": len(gdf),
            "spatial_assignment": "pixel_center_all_touched_false",
            "footprint_pixels": int(len(rad)),
            "valid_pixels": int(valid.sum()),
            "fill_pixels": int(fill.sum()),
            "valid_coverage_pct": round(valid.sum() / len(rad) * 100, 4),
            "radiance_sum_float64": float(rv64.sum(dtype=np.float64)),
            "mean_radiance": float(rv64.mean()),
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
            "pip_lit_gt1_count": int((rv > 1.0).sum()),
            "pip_lit_gt1_pct": round((rv > 1.0).sum() / len(rv) * 100, 4),
            "qa_q0_count": qcnt[0],
            "qa_q1_count": qcnt[1],
            "qa_q2_count": qcnt[2],
            "qa_q255_count": qcnt[255],
            "qa_unrecognized_count": otherqa,
            "num_valid_pixels": int(len(nvok)),
            "num_sum": int(nvok.sum(dtype=np.uint64)),
            "num_mean": float(nvok.mean(dtype=np.float64)) if len(nvok) else None,
            "num_median": float(np.median(nvok)) if len(nvok) else None,
            "num_min": int(nvok.min()) if len(nvok) else None,
            "num_max": int(nvok.max()) if len(nvok) else None,
            "num_zero_count": int((nvok == 0).sum()),
            "num_fill_count": int(numfill.sum()),
            "lwm_class_0_land_desert_count": lcnt[0],
            "lwm_class_1_land_no_desert_count": lcnt[1],
            "lwm_class_2_inland_water_count": lcnt[2],
            "lwm_class_3_sea_water_count": lcnt[3],
            "lwm_class_5_coastal_count": lcnt[5],
            "lwm_class_255_fill_count": lcnt[255],
            "lwm_unrecognized_count": otherlwm,
            "negative_nonfill_radiance_count": int((rv < 0).sum()),
            "h21_source_file": sources["h21v05"]["file"],
            "h21_source_sha256": sources["h21v05"]["sha256"],
            "h22_source_file": sources["h22v05"]["file"],
            "h22_source_sha256": sources["h22v05"]["sha256"],
        }
        rows.append(row)
        print(
            mo,
            "footprint",
            len(rad),
            "valid",
            row["valid_pixels"],
            "mean",
            round(row["mean_radiance"], 4),
            "p95",
            round(row["p95_radiance"], 4),
            flush=True,
        )
    p = output_dir / "national_raw_summary_29_months.csv"
    with p.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    meta = {
        "months": len(rows),
        "start_month": rows[0]["month"],
        "end_month": rows[-1]["month"],
        "status": "DERIVED_RELEASE_CANDIDATE_NOT_HISTORICAL_PRODUCTION_OUTPUT",
        "note": "This table is a consistent national summary recalculated directly from raw monthly HDF5. It is not written into or presented as the missing historical national CSV files. National QA/LWM tables in original production folders remain absent for earlier periods.",
        "quantiles": "NumPy linear method on original float32 radiance values (historical source-compatible dtype).",
        "sum_and_mean": "float64 accumulation.",
        "validity": "Exact float32 Fill -999.9 and non-finite excluded; valid zero retained.",
        "qa_num": "QA and Num stored independently; Num summaries exclude Num Fill 65535 within valid-radiance pixels.",
        "lwm_class_5": "Source attribute label `Coastal`; extended physical interpretation is unconfirmed. Retained as a separate mask category; do not infer a universal land/water assignment or masking rule from the label alone.",
        "files": [
            {"file": r["h21_source_file"], "sha256": r["h21_source_sha256"]}
            for r in rows
        ]
        + [
            {"file": r["h22_source_file"], "sha256": r["h22_source_sha256"]}
            for r in rows
        ],
    }
    (output_dir / "national_raw_summary_29_months_metadata.json").write_text(
        json.dumps(meta, indent=2), encoding="utf-8"
    )
    print("FINAL months", len(rows), "output", p, flush=True)


def main() -> None:
    result = run_staged_output_set(
        OUT,
        "build_national_raw_summary_29_months",
        [
            "national_raw_summary_29_months.csv",
            "national_raw_summary_29_months_metadata.json",
        ],
        _build_into,
    )
    print("staged output set", result, flush=True)


if __name__ == "__main__":
    main()
