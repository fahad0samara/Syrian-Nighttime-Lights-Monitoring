"""Read-only validation of source HDF subdataset georeferencing and planned mosaic grid."""

from __future__ import annotations

try:
    from .safe_audit_outputs import ensure_outputs_absent
except ImportError:  # Direct execution: python scripts/<audit>.py
    from safe_audit_outputs import ensure_outputs_absent
from pathlib import Path
from datetime import datetime
import csv
import json
import re
import rasterio
from rasterio.transform import from_bounds

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
OUT = ROOT / "data/readiness/project_closure_2026_11"
PIPELINE = ROOT / "scripts/process_pilot_pipeline.py"
SHAPE = (2400, 2400)
TILES = {
    "h21v05": (30.0, 30.0, 40.0, 40.0),
    "h22v05": (40.0, 30.0, 50.0, 40.0),
}
LAYERS = [
    "AllAngle_Composite_Snow_Free",
    "AllAngle_Composite_Snow_Free_Quality",
    "AllAngle_Composite_Snow_Covered",
    "AllAngle_Composite_Snow_Free_Num",
    "Land_Water_Mask",
]


def discover():
    result = {}
    for path in RAW.glob("VNP46A3.A*.h5"):
        match = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", path.name)
        if not match:
            continue
        month = datetime.strptime(match.group(1) + match.group(2), "%Y%j").strftime(
            "%Y-%m"
        )
        result.setdefault(month, {})[match.group(3)] = path
    return result


def main():
    ensure_outputs_absent(
        [
            OUT / "hdf_subdataset_georeferencing_58_granules.csv",
            OUT / "hdf_subdataset_georeferencing_mosaic_grid.json",
        ]
    )
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    pairs = discover()
    for month, tiles in sorted(pairs.items()):
        if set(tiles) != set(TILES):
            raise ValueError(f"Incomplete tile pair: {month}: {sorted(tiles)}")
        for tile, path in sorted(tiles.items()):
            with rasterio.open(path) as container:
                subdatasets = container.subdatasets
            for layer in LAYERS:
                matches = [s for s in subdatasets if s.rsplit("/", 1)[-1] == layer]
                if len(matches) != 1:
                    rows.append(
                        {
                            "month": month,
                            "tile": tile,
                            "layer": layer,
                            "status": "MISSING_OR_AMBIGUOUS",
                            "shape_ok": False,
                            "crs_ok": False,
                            "bounds_ok": False,
                            "transform_ok": False,
                            "dtype": "",
                            "nodata": "",
                        }
                    )
                    continue
                with rasterio.open(matches[0]) as ds:
                    expected = TILES[tile]
                    expected_transform = from_bounds(*expected, SHAPE[1], SHAPE[0])
                    bounds = (
                        ds.bounds.left,
                        ds.bounds.bottom,
                        ds.bounds.right,
                        ds.bounds.top,
                    )
                    actual_t = ds.transform
                    expected_t = expected_transform
                    shape_ok = (ds.height, ds.width) == SHAPE
                    crs_ok = ds.crs is not None and ds.crs.to_epsg() == 4326
                    bounds_ok = all(
                        abs(a - b) <= 1e-7 for a, b in zip(bounds, expected)
                    )
                    transform_ok = all(
                        abs(a - b) <= 1e-10
                        for a, b in zip(
                            (
                                actual_t.a,
                                actual_t.b,
                                actual_t.c,
                                actual_t.d,
                                actual_t.e,
                                actual_t.f,
                            ),
                            (
                                expected_t.a,
                                expected_t.b,
                                expected_t.c,
                                expected_t.d,
                                expected_t.e,
                                expected_t.f,
                            ),
                        )
                    )
                    rows.append(
                        {
                            "month": month,
                            "tile": tile,
                            "layer": layer,
                            "status": "PASS"
                            if shape_ok and crs_ok and bounds_ok and transform_ok
                            else "FAIL",
                            "shape_ok": shape_ok,
                            "crs_ok": crs_ok,
                            "bounds_ok": bounds_ok,
                            "transform_ok": transform_ok,
                            "dtype": ds.dtypes[0],
                            "nodata": ds.nodata,
                            "width": ds.width,
                            "height": ds.height,
                            "crs": str(ds.crs),
                            "left": bounds[0],
                            "bottom": bounds[1],
                            "right": bounds[2],
                            "top": bounds[3],
                            "pixel_width": actual_t.a,
                            "pixel_height": actual_t.e,
                        }
                    )

    source = PIPELINE.read_text(encoding="utf-8")
    expected_mosaic_transform = from_bounds(30.0, 30.0, 50.0, 40.0, 4800, 2400)
    mosaic_signature_ok = (
        "np.hstack([arr1, arr2])" in source
        and "from_bounds(30.0, 30.0, 50.0, 40.0, 4800, 2400)" in source
        and "height=2400" in source
        and "width=4800" in source
        and "crs=mosaic_crs" in source
    )
    raster_dir = ROOT / "data/processed/rasters"
    output_tifs = (
        sorted(str(p.relative_to(ROOT)) for p in raster_dir.rglob("*.tif"))
        if raster_dir.exists()
        else []
    )
    output_vrts = (
        sorted(str(p.relative_to(ROOT)) for p in raster_dir.rglob("*.vrt"))
        if raster_dir.exists()
        else []
    )
    passed = sum(r["status"] == "PASS" for r in rows)
    failed = len(rows) - passed
    summary = {
        "audit": "HDF subdataset georeferencing and planned mosaic grid",
        "source_scope": f"{len(pairs)} months x 2 tiles x {len(LAYERS)} SDS layers",
        "source_subdataset_rows": len(rows),
        "source_subdatasets_passed": passed,
        "source_subdatasets_failed": failed,
        "all_source_subdatasets_pass": failed == 0
        and len(rows) == len(pairs) * 2 * len(LAYERS),
        "source_tile_grid": "EPSG:4326, 2400x2400, 10x10 degree tile, 15 arc-second pixels",
        "planned_mosaic_grid": {
            "crs": "EPSG:4326",
            "width": 4800,
            "height": 2400,
            "bounds": [30.0, 30.0, 50.0, 40.0],
            "transform": list(expected_mosaic_transform)[:6],
            "horizontal_order": ["h21v05 west", "h22v05 east"],
            "code_signature_matches_expected_grid": mosaic_signature_ok,
        },
        "actual_output_files": {
            "geotiff_count": len(output_tifs),
            "vrt_count": len(output_vrts),
            "geotiffs": output_tifs,
            "vrts": output_vrts,
        },
        "actual_mosaic_file_validation": "NOT_RUN_NO_OUTPUT_FILES_PRESENT"
        if not output_tifs and not output_vrts
        else "OUTPUTS_PRESENT_REQUIRES_DIRECT_INSPECTION",
        "status": "SOURCE_AND_CODE_GRID_PASS_OUTPUT_UNVERIFIED"
        if failed == 0 and mosaic_signature_ok
        else "REVIEW",
        "limits": [
            "This validates GDAL subdataset georeferencing in local source HDF5 and the planned output grid in code.",
            "No actual GeoTIFF/VRT exists in the inspected processed rasters directory, so output-file georeferencing, band metadata, compression, nodata, and seam pixels cannot be verified.",
            "No raster was generated or changed by this audit.",
            "Georeferencing agreement does not establish sensor geolocation accuracy or radiometric calibration.",
        ],
    }
    with (OUT / "hdf_subdataset_georeferencing_58_granules.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for row in rows for k in row))
        )
        writer.writeheader()
        writer.writerows(rows)
    (OUT / "hdf_subdataset_georeferencing_mosaic_grid.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
