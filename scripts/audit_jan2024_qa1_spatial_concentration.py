"""Read-only spatial concentration audit of January 2024 Snow-Free QA1 pixels."""

from pathlib import Path
import csv
import json
import numpy as np

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
OUT = ROOT / "data/readiness/project_closure_2026_11"
MONTH = "2024_01"
TILES = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
SHAPE = (2400, 2400)
FILL_RAD = np.float32(-999.9)
FILES = {
    "h21v05": RAW / "VNP46A3.A2024001.h21v05.002.2025161152027.h5",
    "h22v05": RAW / "VNP46A3.A2024001.h22v05.002.2025161152136.h5",
}
TARGETS = {"SY05", "SY06", "SY10"}  # Hama, Lattakia, Tartous


def main():
    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent
    ensure_outputs_absent(
        (
            OUT / "jan2024_qa1_spatial_governorate_tile.csv",
            OUT / "jan2024_qa1_spatial_grid_bins.csv",
            OUT / "jan2024_qa1_spatial_summary.json",
        )
    )

    import h5py
    import geopandas as gpd
    import rasterio.features
    from rasterio.transform import from_bounds
    from scipy import ndimage

    OUT.mkdir(parents=True, exist_ok=True)
    gdf = gpd.read_file(
        ROOT / "data/processed/boundaries/syria_adm.gpkg", layer="adm1_governorates"
    ).to_crs("EPSG:4326")
    gdf = gdf.sort_values("adm1_pcode")
    rows, bins = [], []
    structure = np.ones((3, 3), dtype=np.uint8)

    for tile, path in FILES.items():
        if not path.is_file():
            raise FileNotFoundError(path)
        with h5py.File(path, "r") as h:
            ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            rad = ds["AllAngle_Composite_Snow_Free"][:]
            qa = ds["AllAngle_Composite_Snow_Free_Quality"][:]
        if rad.shape != SHAPE or qa.shape != SHAPE:
            raise ValueError(
                f"Unexpected raster shape for {tile}: {rad.shape}, {qa.shape}"
            )
        valid = np.isfinite(rad) & (rad >= 0) & (rad != FILL_RAD)
        transform = from_bounds(*TILES[tile], 2400, 2400)
        for feature in gdf.itertuples():
            pcode = feature.adm1_pcode
            if pcode not in TARGETS:
                continue
            mask = rasterio.features.rasterize(
                [(feature.geometry, 1)],
                out_shape=SHAPE,
                transform=transform,
                all_touched=False,
            ).astype(bool)
            qa1 = mask & valid & (qa == 1)
            qa0 = mask & valid & (qa == 0)
            qa2 = mask & valid & (qa == 2)
            labels, ncomp = ndimage.label(qa1, structure=structure)
            sizes = (
                np.bincount(labels.ravel())[1:]
                if ncomp
                else np.array([], dtype=np.int64)
            )
            largest = int(sizes.max()) if sizes.size else 0
            rr, cc = np.where(qa1)
            rec = {
                "month": MONTH,
                "tile": tile,
                "adm1_pcode": pcode,
                "governorate": feature.adm1_name,
                "footprint_pixels": int(mask.sum()),
                "valid_radiance_pixels": int((mask & valid).sum()),
                "qa0_valid_pixels": int(qa0.sum()),
                "qa1_valid_pixels": int(qa1.sum()),
                "qa2_valid_pixels": int(qa2.sum()),
                "qa1_share_of_valid_pct": float(100 * qa1.sum() / (mask & valid).sum())
                if (mask & valid).any()
                else None,
                "qa1_8_connected_components": int(ncomp),
                "largest_qa1_component_pixels": largest,
                "largest_component_share_of_qa1_pct": float(100 * largest / qa1.sum())
                if qa1.any()
                else None,
                "qa1_row_min": int(rr.min()) if rr.size else None,
                "qa1_row_max": int(rr.max()) if rr.size else None,
                "qa1_col_min": int(cc.min()) if cc.size else None,
                "qa1_col_max": int(cc.max()) if cc.size else None,
            }
            rows.append(rec)
            # 24 x 24 tile-coordinate bins (100 x 100 source pixels); explicitly not geographic coordinates.
            grid_r = np.minimum(rr // 100, 23)
            grid_c = np.minimum(cc // 100, 23)
            counts = np.zeros((24, 24), dtype=np.int64)
            if rr.size:
                np.add.at(counts, (grid_r, grid_c), 1)
            for r in range(24):
                for c in range(24):
                    if counts[r, c]:
                        bins.append(
                            {
                                "month": MONTH,
                                "tile": tile,
                                "adm1_pcode": pcode,
                                "row_bin_100px": r,
                                "col_bin_100px": c,
                                "qa1_valid_pixel_count": int(counts[r, c]),
                            }
                        )

    fields = list(rows[0])
    with (OUT / "jan2024_qa1_spatial_governorate_tile.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    with (OUT / "jan2024_qa1_spatial_grid_bins.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        w = csv.DictWriter(f, fieldnames=list(bins[0]))
        w.writeheader()
        w.writerows(bins)

    summary = {
        "audit": "read-only spatial concentration audit",
        "month": MONTH,
        "product": "VNP46A3 Collection 2.0 Snow-Free layer",
        "qa_definition": "raw Snow-Free QA code == 1 intersected with valid Snow-Free radiance and governorate raster mask",
        "valid_radiance": "finite, >= 0, and not exact float32 FillValue -999.9; valid zero retained",
        "connectivity": "8-connected components on native 2400x2400 tile grid",
        "grid_bins": "100x100 source-pixel bins; row/column indices only, not geographic coordinates",
        "targets": sorted(TARGETS),
        "limitations": [
            "descriptive QA spatial pattern only; no cause attribution",
            "tile grid is not a georeferenced map; no spatial claims beyond raster adjacency",
            "QA1 is not an independent atmospheric observation",
            "QA, radiance fill, and valid-radiance masks remain separate",
        ],
        "records": rows,
        "checks": {
            "six_governorate_tile_records": len(rows) == 6,
            "qa_partition_within_valid": all(
                r["qa0_valid_pixels"] + r["qa1_valid_pixels"] + r["qa2_valid_pixels"]
                <= r["valid_radiance_pixels"]
                for r in rows
            ),
            "qa1_components_not_exceed_pixels": all(
                r["qa1_8_connected_components"] <= r["qa1_valid_pixels"] for r in rows
            ),
            "grid_counts_reconcile": all(
                sum(
                    b["qa1_valid_pixel_count"]
                    for b in bins
                    if b["tile"] == r["tile"] and b["adm1_pcode"] == r["adm1_pcode"]
                )
                == r["qa1_valid_pixels"]
                for r in rows
            ),
        },
    }
    if not all(summary["checks"].values()):
        raise AssertionError(summary["checks"])
    (OUT / "jan2024_qa1_spatial_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "checks": summary["checks"],
                "records": rows,
                "nonempty_grid_bins": len(bins),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
