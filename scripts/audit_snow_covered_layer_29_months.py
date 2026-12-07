from pathlib import Path

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
OUT = ROOT / "data/readiness/project_closure_2026_11"
OUTPUTS = (
    OUT / "snow_covered_layer_29_month_audit.csv",
    OUT / "snow_covered_layer_29_month_audit_summary.json",
)


def main():
    import collections
    import csv
    import json
    import re
    from datetime import datetime

    import geopandas as gpd
    import h5py
    import numpy as np
    import rasterio.features
    from rasterio.transform import from_bounds

    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent

    ensure_outputs_absent(OUTPUTS)

    gdf = (
        gpd.read_file(
            ROOT / "data/processed/boundaries/syria_adm.gpkg",
            layer="adm1_governorates",
        )
        .to_crs("EPSG:4326")
        .sort_values("adm1_pcode")
    )
    tiles = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
    shape = (2400, 2400)
    masks = {
        tile: {
            row.adm1_pcode: rasterio.features.rasterize(
                [(row.geometry, 1)],
                out_shape=shape,
                transform=from_bounds(*bounds, 2400, 2400),
                all_touched=False,
            ).astype(bool)
            for row in gdf.itertuples()
        }
        for tile, bounds in tiles.items()
    }
    granules = collections.defaultdict(dict)
    for path in RAW.glob("VNP46A3.A*.h5"):
        match = re.search(
            r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.",
            path.name,
        )
        if match:
            month = datetime.strptime(match.group(1) + match.group(2), "%Y%j").strftime(
                "%Y_%m"
            )
            granules[month][match.group(3)] = path

    rows = []
    for month, pair in sorted(granules.items()):
        if set(pair) != set(tiles):
            continue
        pieces = []
        for tile, path in pair.items():
            with h5py.File(path, "r") as hdf:
                dataset = hdf[
                    "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/AllAngle_Composite_Snow_Covered"
                ]
                array = dataset[:]
            pieces.extend(array[masks[tile][code]] for code in masks[tile])

        values = np.concatenate(pieces)
        fill = (values == np.float32(-999.9)) | (~np.isfinite(values))
        valid = ~fill
        valid_values = values[valid]
        values64 = valid_values.astype(np.float64)
        row = {
            "month": month,
            "footprint_pixels": len(values),
            "valid_pixels": int(valid.sum()),
            "fill_pixels": int(fill.sum()),
            "valid_zero_pixels": int((valid_values == 0).sum()),
            "positive_pixels": int((valid_values > 0).sum()),
            "negative_nonfill_pixels": int((valid_values < 0).sum()),
            "radiance_sum_float64": float(values64.sum(dtype=np.float64)),
            "mean_radiance_float64": (
                float(values64.mean()) if len(values64) else None
            ),
            "median_radiance_float32": (
                float(np.median(valid_values)) if len(valid_values) else None
            ),
            "p25_float32": (
                float(np.percentile(valid_values, 25, method="linear"))
                if len(valid_values)
                else None
            ),
            "p75_float32": (
                float(np.percentile(valid_values, 75, method="linear"))
                if len(valid_values)
                else None
            ),
            "p95_float32": (
                float(np.percentile(valid_values, 95, method="linear"))
                if len(valid_values)
                else None
            ),
            "p99_float32": (
                float(np.percentile(valid_values, 99, method="linear"))
                if len(valid_values)
                else None
            ),
            "min_radiance": (float(valid_values.min()) if len(valid_values) else None),
            "max_radiance": (float(valid_values.max()) if len(valid_values) else None),
        }
        rows.append(row)
        print(
            month,
            "valid",
            row["valid_pixels"],
            "fill",
            row["fill_pixels"],
            "zeros",
            row["valid_zero_pixels"],
            "negative_nonfill",
            row["negative_nonfill_pixels"],
            flush=True,
        )

    with OUTPUTS[0].open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "months": len(rows),
        "total_footprint_pixel_months": sum(row["footprint_pixels"] for row in rows),
        "negative_nonfill_pixels": sum(row["negative_nonfill_pixels"] for row in rows),
        "method": (
            "Snow-Covered radiance summary over the same 14-governorate "
            "pixel-center footprint; exact float32 Fill -999.9 and "
            "non-finite excluded; valid zero retained; float64 sum/mean "
            "and float32 NumPy linear quantiles. This is a separate layer "
            "diagnostic, not a snow-cover classification or ground truth."
        ),
    }
    OUTPUTS[1].write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("FINAL", summary, flush=True)


if __name__ == "__main__":
    main()
