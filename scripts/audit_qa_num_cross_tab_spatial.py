from pathlib import Path
from datetime import datetime
import csv
import json
import re
import warnings
import h5py
import numpy as np
import geopandas as gpd
import rasterio
import rasterio.features
from rasterio.transform import from_bounds

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
OUT = ROOT / "data/readiness/project_closure_2026_11"
TILES = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
SHAPE = (2400, 2400)
NUM_FILL = np.uint16(65535)
RAD_FILL = np.float32(-999.9)


def main() -> None:
    outputs = (
        OUT / "qa_num_cross_tab_by_month_tile.csv",
        OUT / "qa_num_cross_tab_summary.json",
    )
    existing = [str(path) for path in outputs if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing QA/Num cross-tab evidence: "
            + ", ".join(existing)
        )
    gdf = gpd.read_file(
        ROOT / "data/processed/boundaries/syria_adm.gpkg", layer="adm1_governorates"
    ).to_crs("EPSG:4326")
    masks = {}
    for tile, bounds in TILES.items():
        mask = rasterio.features.rasterize(
            [(geom, 1) for geom in gdf.geometry],
            out_shape=SHAPE,
            transform=from_bounds(*bounds, 2400, 2400),
            all_touched=False,
        ).astype(bool)
        masks[tile] = mask

    files = {}
    for path in RAW.glob("VNP46A3.A*.h5"):
        m = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", path.name)
        if m:
            month = datetime.strptime(m.group(1) + m.group(2), "%Y%j").strftime("%Y-%m")
            files.setdefault(month, {})[m.group(3)] = path

    rows = []
    total_cross_tab = 0
    total_gdal_cross_tab = 0
    total_qa1 = 0
    total_qa1_valid_radiance = 0
    histogram = {}
    tile_cross_tab = {tile: 0 for tile in TILES}
    for month, pair in sorted(files.items()):
        if set(pair) != set(TILES):
            continue
        for tile, path in sorted(pair.items()):
            with h5py.File(path, "r") as h:
                ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                qa_ds = ds["AllAngle_Composite_Snow_Free_Quality"]
                num_ds = ds["AllAngle_Composite_Snow_Free_Num"]
                rad_ds = ds["AllAngle_Composite_Snow_Free"]
                qa, num, rad = qa_ds[:], num_ds[:], rad_ds[:]
                with warnings.catch_warnings():
                    warnings.simplefilter(
                        "ignore", rasterio.errors.NotGeoreferencedWarning
                    )
                    with rasterio.open(path) as container:
                        qa_sds = next(
                            s
                            for s in container.subdatasets
                            if s.endswith("/AllAngle_Composite_Snow_Free_Quality")
                        )
                        num_sds = next(
                            s
                            for s in container.subdatasets
                            if s.endswith("/AllAngle_Composite_Snow_Free_Num")
                        )
                with rasterio.open(qa_sds) as src:
                    gdal_qa = src.read(1)
                with rasterio.open(num_sds) as src:
                    gdal_num = src.read(1)
                qa_reader_equal = bool(np.array_equal(qa, gdal_qa))
                num_reader_equal = bool(np.array_equal(num, gdal_num))
                if not (qa.shape == num.shape == rad.shape == SHAPE):
                    raise RuntimeError(
                        f"Shape mismatch in {path.name}: {qa.shape}, {num.shape}, {rad.shape}"
                    )
                mask = masks[tile]
                qa1 = mask & (qa == 1)
                num_gt3 = mask & (num != NUM_FILL) & (num > 3)
                cross_tab = qa1 & num_gt3
                gdal_cross_tab = (
                    mask & (gdal_qa == 1) & (gdal_num != NUM_FILL) & (gdal_num > 3)
                )
                rad_valid = np.isfinite(rad) & (rad >= 0) & (rad != RAD_FILL)
                qa1_valid_radiance = qa1 & rad_valid
                total_gdal_cross_tab += int(gdal_cross_tab.sum())
                total_qa1 += int(qa1.sum())
                total_qa1_valid_radiance += int(qa1_valid_radiance.sum())
                tile_cross_tab[tile] += int(cross_tab.sum())
                values, counts = np.unique(num[cross_tab], return_counts=True)
                hist = {str(int(v)): int(c) for v, c in zip(values, counts)}
                total_cross_tab += int(cross_tab.sum())
                for v, c in hist.items():
                    histogram[v] = histogram.get(v, 0) + c
                rows.append(
                    {
                        "month": month,
                        "tile": tile,
                        "qa1_poor_quality_pixels": int(qa1.sum()),
                        "qa1_valid_radiance_pixels": int(qa1_valid_radiance.sum()),
                        "num_gt3_pixels": int(num_gt3.sum()),
                        "qa1_num_gt3_cross_tab": int(cross_tab.sum()),
                        "cross_tab_with_valid_radiance": int(
                            (cross_tab & rad_valid).sum()
                        ),
                        "cross_tab_with_fill_or_invalid_radiance": int(
                            (cross_tab & ~rad_valid).sum()
                        ),
                        "num_min_qa1_gt3": int(num[cross_tab].min())
                        if cross_tab.any()
                        else None,
                        "num_max_qa1_gt3": int(num[cross_tab].max())
                        if cross_tab.any()
                        else None,
                        "qa_shape": str(qa_ds.shape),
                        "num_shape": str(num_ds.shape),
                        "qa_dtype": str(qa_ds.dtype),
                        "num_dtype": str(num_ds.dtype),
                        "same_shape": qa_ds.shape == num_ds.shape,
                        "gdal_h5py_qa_equal": qa_reader_equal,
                        "gdal_h5py_num_equal": num_reader_equal,
                        "gdal_cross_tab_count": int(gdal_cross_tab.sum()),
                        "gdal_h5py_cross_tab_count_equal": int(gdal_cross_tab.sum())
                        == int(cross_tab.sum()),
                        "file": path.name,
                    }
                )

    csv_path = OUT / "qa_num_cross_tab_by_month_tile.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    summary = {
        "audit": "QA=1 Poor quality × Num>3 descriptive cross-tab by month and tile",
        "legacy_script_name": "diagnose_qa_num_conflict_spatial.py (renamed after correcting the QA semantics)",
        "qa_semantics": "VNP46A3 Collection 2.0: QA=0 Good quality; QA=1 Poor quality; QA=2 Gap filled; QA=255 Fill.",
        "num_semantics": "Num is a separate number-of-observations field; valid range 0-65534, fill 65535.",
        "interpretation": "QA class and Num count are distinct attributes. QA=1 with Num>3 is a descriptive cross-tab combination, not a contradiction or product conflict.",
        "months": len(files),
        "month_tile_rows": len(rows),
        "total_qa1_poor_quality_pixels": total_qa1,
        "total_qa1_valid_radiance_pixels": total_qa1_valid_radiance,
        "total_qa1_num_gt3_cross_tab": total_cross_tab,
        "qa1_num_gt3_share_of_qa1_valid_radiance_pct": (
            100 * total_cross_tab / total_qa1_valid_radiance
            if total_qa1_valid_radiance
            else None
        ),
        "total_gdal_qa1_num_gt3_cross_tab": total_gdal_cross_tab,
        "gdal_h5py_cross_tab_counts_equal": total_gdal_cross_tab == total_cross_tab,
        "tile_qa1_num_gt3_cross_tab": tile_cross_tab,
        "months_with_qa1_num_gt3_cross_tab": sorted(
            {r["month"] for r in rows if r["qa1_num_gt3_cross_tab"] > 0}
        ),
        "num_value_histogram": dict(sorted(histogram.items(), key=lambda x: int(x[0]))),
        "all_dataset_shapes_match": all(r["same_shape"] for r in rows),
        "all_gdal_h5py_arrays_equal": all(
            r["gdal_h5py_qa_equal"] and r["gdal_h5py_num_equal"] for r in rows
        ),
        "all_gdal_h5py_cross_tab_counts_equal": all(
            r["gdal_h5py_cross_tab_count_equal"] for r in rows
        ),
        "all_cross_tab_pixels_have_valid_radiance": all(
            r["cross_tab_with_fill_or_invalid_radiance"] == 0 for r in rows
        ),
        "spatial_method": "Pixel-center rasterization of the union of all 14 ADM1 polygons; all_touched=False.",
        "output_csv": str(csv_path.relative_to(ROOT)),
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
    }
    (OUT / "qa_num_cross_tab_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
