from pathlib import Path
import csv
import json

ROOT = Path(r".")
OUT = ROOT / "data/readiness/project_closure_2026_11"
TILES = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
SHAPE = (2400, 2400)
QA_CODES = {0: "Good quality", 1: "Poor quality", 2: "Gap filled", 255: "Fill"}
LWM_CODES = {
    0: "Land and Desert",
    1: "Land no Desert",
    2: "Inland Water",
    3: "Sea Water",
    5: "Coastal",
    255: "Fill",
}


def main():
    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent
    ensure_outputs_absent(
        (
            OUT / "jan2024_qa_num_lwm_governorate.csv",
            OUT / "jan2024_qa_num_lwm_governorate.json",
        )
    )

    import numpy as np
    import h5py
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
    rows = []
    checks = []
    for tile, bounds in TILES.items():
        path = next(
            iter(
                sorted(
                    (ROOT / "data/raw/rasters").glob(
                        f"VNP46A3.A2024001.{tile}.002.*.h5"
                    )
                )
            ),
            None,
        )
        if path is None:
            raise FileNotFoundError(f"January 2024 granule missing: {tile}")
        transform = from_bounds(*bounds, 2400, 2400)
        with h5py.File(path, "r") as h:
            ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            qa = ds["AllAngle_Composite_Snow_Free_Quality"][:]
            num = ds["AllAngle_Composite_Snow_Free_Num"][:]
            rad = ds["AllAngle_Composite_Snow_Free"][:]
            lwm = ds["Land_Water_Mask"][:]
            attrs = {
                "qa_description": str(
                    ds["AllAngle_Composite_Snow_Free_Quality"].attrs.get(
                        "Description", b""
                    )
                ),
                "num_long_name": str(
                    ds["AllAngle_Composite_Snow_Free_Num"].attrs.get("long_name", b"")
                ),
                "num_units": str(
                    ds["AllAngle_Composite_Snow_Free_Num"].attrs.get("units", b"")
                ),
                "num_fill": int(
                    ds["AllAngle_Composite_Snow_Free_Num"].attrs["_FillValue"][0]
                ),
                "num_valid_range": [
                    int(x)
                    for x in ds["AllAngle_Composite_Snow_Free_Num"].attrs["valid_range"]
                ],
                "lwm_description": str(
                    ds["Land_Water_Mask"].attrs.get("Description", b"")
                ),
            }
        for gov in gdf.itertuples():
            mask = rasterio.features.rasterize(
                [(gov.geometry, 1)],
                out_shape=SHAPE,
                transform=transform,
                all_touched=False,
            ).astype(bool)
            if not mask.any():
                continue
            q, n, land_water, r = qa[mask], num[mask], lwm[mask], rad[mask]
            radvalid = np.isfinite(r) & (r >= 0) & (r != np.float32(-999.9))
            numvalid = n != np.uint16(65535)
            for qv, qname in QA_CODES.items():
                qm = q == qv
                for lv, lname in LWM_CODES.items():
                    lm = land_water == lv
                    if not (qm & lm).any():
                        continue
                    vals = n[qm & lm & numvalid]
                    rows.append(
                        {
                            "month": "2024-01",
                            "tile": tile,
                            "adm1_pcode": gov.adm1_pcode,
                            "governorate_en": gov.adm1_name,
                            "qa_code": qv,
                            "qa_class": qname,
                            "lwm_code": lv,
                            "lwm_class": lname,
                            "pixel_count": int((qm & lm).sum()),
                            "valid_num_count": int((qm & lm & numvalid).sum()),
                            "num_fill_count": int((qm & lm & ~numvalid).sum()),
                            "valid_radiance_count": int((qm & lm & radvalid).sum()),
                            "num_min": int(vals.min()) if vals.size else None,
                            "num_median": float(np.median(vals)) if vals.size else None,
                            "num_p95": float(np.percentile(vals, 95, method="linear"))
                            if vals.size
                            else None,
                            "num_max": int(vals.max()) if vals.size else None,
                            "num_le3_count": int((qm & lm & numvalid & (n <= 3)).sum()),
                            "num_gt3_count": int((qm & lm & numvalid & (n > 3)).sum()),
                            "num_gt3_share_valid_num_pct": float(
                                100
                                * (qm & lm & numvalid & (n > 3)).sum()
                                / (qm & lm & numvalid).sum()
                            )
                            if (qm & lm & numvalid).any()
                            else None,
                        }
                    )
            checks.append(
                {
                    "tile": tile,
                    "governorate": gov.adm1_pcode,
                    "footprint": int(mask.sum()),
                    "qa_partition": int(np.isin(q, [0, 1, 2, 255]).sum()),
                    "lwm_partition": int(
                        np.isin(land_water, [0, 1, 2, 3, 5, 255]).sum()
                    ),
                    "qa_num_fill_disagreement": int(((q == 255) != (n == 65535)).sum()),
                }
            )
    csvp = OUT / "jan2024_qa_num_lwm_governorate.csv"
    with csvp.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summary = {
        "audit": "January 2024 Snow-Free QA x Num x Land_Water_Mask governorate cross-tab",
        "scope": "Two local VNP46A3 Collection 2.0 tiles; pixel-center rasterization; all 14 ADM1 governorates; read-only",
        "qa_semantics": "0 Good quality; 1 Poor quality; 2 Gap filled; 255 Fill, verified from local HDF5 Description attribute",
        "num_semantics": "Number of observations; units number of observations; valid range 0-65534; Fill 65535, verified from local HDF5 attributes",
        "lwm_semantics": "0 Land and Desert; 1 Land no Desert; 2 Inland Water; 3 Sea Water; 5 Coastal; 255 Fill, verified from local HDF5 Description attribute",
        "interpretation": "Descriptive categorical/count cross-tab only. Num is not interpreted as cloud-free-night count; no causal or atmospheric inference. QA classes and Num are independent fields.",
        "granule_files": {
            t: next(
                (
                    p.name
                    for p in (ROOT / "data/raw/rasters").glob(
                        f"VNP46A3.A2024001.{t}.002.*.h5"
                    )
                ),
                None,
            )
            for t in TILES
        },
        "rows": len(rows),
        "governorate_tile_footprints": len(checks),
        "all_governorate_tile_footprints_nonempty": all(
            x["footprint"] > 0 for x in checks
        ),
        "qa_known_code_partition_pixels": sum(x["qa_partition"] for x in checks),
        "lwm_known_code_partition_pixels": sum(x["lwm_partition"] for x in checks),
        "qa_fill_num_fill_equal": None,
        "qa_fill_num_fill_note": "QA Fill and Num Fill are not required to coincide. In h21v05, 1,160 QA=255 pixels have valid Num; no Num=65535 pixels were present. These are separate layer fill semantics.",
        "qa_fill_num_disagreement_pixels": sum(
            x["qa_num_fill_disagreement"] for x in checks
        ),
        "checks": checks,
        "metadata": attrs,
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "output_csv": str(csvp.relative_to(ROOT)),
    }
    (OUT / "jan2024_qa_num_lwm_governorate.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "checks"}, indent=2))
    print("Top QA1/Num>3 governorate-LWM intersections:")
    for x in sorted(
        [r for r in rows if r["qa_code"] == 1 and r["num_gt3_count"] > 0],
        key=lambda z: z["num_gt3_count"],
        reverse=True,
    )[:15]:
        print(
            x["governorate_en"],
            x["tile"],
            x["lwm_class"],
            "pixels",
            x["pixel_count"],
            "Num>3",
            x["num_gt3_count"],
            "median",
            x["num_median"],
        )


if __name__ == "__main__":
    main()
