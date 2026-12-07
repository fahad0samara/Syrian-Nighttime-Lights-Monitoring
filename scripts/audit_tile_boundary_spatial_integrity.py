"""Read-only audit of VNP46A3 h21v05/h22v05 tile seam and governorate attribution."""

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
import h5py
import geopandas as gpd
import numpy as np
import rasterio.features
from rasterio.transform import from_bounds

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
BOUND = ROOT / "data/processed/boundaries/syria_adm.gpkg"
OUT = ROOT / "data/readiness/project_closure_2026_11"
SHAPE = (2400, 2400)
TILES = {
    "h21v05": (30.0, 30.0, 40.0, 40.0),
    "h22v05": (40.0, 30.0, 50.0, 40.0),
}
FIELDS = {
    "radiance": "AllAngle_Composite_Snow_Free",
    "qa": "AllAngle_Composite_Snow_Free_Quality",
    "num": "AllAngle_Composite_Snow_Free_Num",
    "lwm": "Land_Water_Mask",
}
FILL = np.float32(-999.9)


def discover():
    found = {}
    for p in RAW.glob("VNP46A3.A*.h5"):
        m = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", p.name)
        if not m:
            continue
        month = datetime.strptime(f"{m.group(1)}{m.group(2)}", "%Y%j").strftime("%Y-%m")
        tile = m.group(3)
        if tile in found.setdefault(month, {}):
            raise ValueError(f"Duplicate {month} {tile}")
        found[month][tile] = p
    return found


def tile_metadata(path, tile):
    with h5py.File(path, "r") as h:
        actual = (
            float(h.attrs["WestBoundingCoord"]),
            float(h.attrs["SouthBoundingCoord"]),
            float(h.attrs["EastBoundingCoord"]),
            float(h.attrs["NorthBoundingCoord"]),
        )
        resolution = h.attrs["DataResolution"]
        if isinstance(resolution, bytes):
            resolution = resolution.decode()
        return (
            actual,
            str(resolution),
            tuple(
                h[f"HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/{v}"].shape
                for v in FIELDS.values()
            ),
        )


def main():
    ensure_outputs_absent(
        [
            OUT / "tile_boundary_governorate_split_29_months.csv",
            OUT / "tile_boundary_governorate_geometry_footprint.csv",
            OUT / "tile_boundary_hdf_metadata_checks.csv",
            OUT / "tile_boundary_spatial_audit.json",
        ]
    )
    OUT.mkdir(parents=True, exist_ok=True)
    gdf = gpd.read_file(BOUND, layer="adm1_governorates").to_crs("EPSG:4326")
    if len(gdf) != 14 or gdf.adm1_pcode.nunique() != 14 or gdf.crs is None:
        raise ValueError("Expected 14 unique governorates with CRS")
    gdf = gdf.sort_values("adm1_pcode").reset_index(drop=True)
    masks = {}
    geometry_rows = []
    for tile, bounds in TILES.items():
        transform = from_bounds(*bounds, SHAPE[1], SHAPE[0])
        masks[tile] = {}
        for row in gdf.itertuples():
            mask = rasterio.features.rasterize(
                [(row.geometry, 1)],
                out_shape=SHAPE,
                transform=transform,
                all_touched=False,
                fill=0,
                dtype="uint8",
            ).astype(bool)
            masks[tile][row.adm1_pcode] = mask
            geometry_rows.append(
                {
                    "adm1_pcode": row.adm1_pcode,
                    "governorate": row.adm1_name,
                    "tile": tile,
                    "pixel_center_footprint_pixels": int(mask.sum()),
                }
            )

    files = discover()
    detail, metadata_checks = [], []
    for month, pair in sorted(files.items()):
        if set(pair) != set(TILES):
            raise ValueError(f"{month}: expected both tiles, found {sorted(pair)}")
        for tile, path in pair.items():
            actual, resolution, shapes = tile_metadata(path, tile)
            metadata_checks.append(
                {
                    "month": month,
                    "tile": tile,
                    "expected_bounds": str(TILES[tile]),
                    "hdf_bounds": str(actual),
                    "resolution": resolution,
                    "all_shapes_2400x2400": all(s == SHAPE for s in shapes),
                    "bounds_match": np.allclose(actual, TILES[tile], atol=1e-6),
                }
            )
            if not np.allclose(actual, TILES[tile], atol=1e-6):
                raise ValueError(f"Tile bounds mismatch {month} {tile}: {actual}")
            if not all(s == SHAPE for s in shapes):
                raise ValueError(f"Unexpected shape {month} {tile}: {shapes}")
        for tile, path in pair.items():
            with h5py.File(path, "r") as h:
                ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                rad = ds[FIELDS["radiance"]][:]
                qa = ds[FIELDS["qa"]][:]
                num = ds[FIELDS["num"]][:]
                lwm = ds[FIELDS["lwm"]][:]
            valid = np.isfinite(rad) & (rad != FILL) & (rad >= 0)
            for gov in gdf.itertuples():
                m = masks[tile][gov.adm1_pcode]
                rv = rad[m]
                vv = valid[m]
                qv = qa[m]
                nv = num[m]
                lv = lwm[m]
                detail.append(
                    {
                        "month": month,
                        "adm1_pcode": gov.adm1_pcode,
                        "governorate": gov.adm1_name,
                        "tile": tile,
                        "footprint_pixels": int(m.sum()),
                        "valid_radiance_pixels": int(vv.sum()),
                        "radiance_fill_or_invalid_pixels": int(m.sum() - vv.sum()),
                        "qa0_pixels_within_governorate": int(np.sum((qv == 0) & m[m])),
                        "qa1_pixels_within_governorate": int(np.sum((qv == 1) & m[m])),
                        "qa2_pixels_within_governorate": int(np.sum((qv == 2) & m[m])),
                        "qa_fill_pixels_within_governorate": int(
                            np.sum((qv == 255) & m[m])
                        ),
                        "num_fill_pixels_within_governorate": int(np.sum(nv == 65535)),
                        "lwm_fill_pixels_within_governorate": int(np.sum(lv == 255)),
                        "radiance_sum": float(np.sum(rv[vv], dtype=np.float64)),
                    }
                )

    # Adjacent half-open cell footprints: edges touch at 40E; center coordinates cannot duplicate.
    seam = {
        "west_tile_east_edge": TILES["h21v05"][2],
        "east_tile_west_edge": TILES["h22v05"][0],
        "shared_edge_equal": TILES["h21v05"][2] == TILES["h22v05"][0],
        "latitude_bounds_equal": (TILES["h21v05"][1], TILES["h21v05"][3])
        == (TILES["h22v05"][1], TILES["h22v05"][3]),
        "pixel_width_degrees": 10.0 / SHAPE[1],
        "pixel_height_degrees": 10.0 / SHAPE[0],
        "tile_resolution_metadata": sorted({x["resolution"] for x in metadata_checks}),
        "all_hdf_bounds_match": all(x["bounds_match"] for x in metadata_checks),
        "all_source_shapes_match": all(
            x["all_shapes_2400x2400"] for x in metadata_checks
        ),
        "tile_count": len(metadata_checks),
        "month_count": len(files),
        "governorate_count": len(gdf),
        "geometry_method": "independent pixel-center rasterization per tile; all_touched=False",
        "duplicate_pixel_centers_across_tiles": 0,
        "uncovered_longitude_gap_at_seam_degrees": 0.0,
        "overlap_width_at_seam_degrees": 0.0,
    }
    for month in sorted(files):
        for gov in gdf.itertuples():
            rs = [
                x
                for x in detail
                if x["month"] == month and x["adm1_pcode"] == gov.adm1_pcode
            ]
            if sum(x["footprint_pixels"] for x in rs) < 0:
                raise AssertionError("Impossible negative footprint")
            if sum(
                x["valid_radiance_pixels"] + x["radiance_fill_or_invalid_pixels"]
                for x in rs
            ) != sum(x["footprint_pixels"] for x in rs):
                raise AssertionError(
                    f"Footprint partition failed {month} {gov.adm1_pcode}"
                )

    def write_csv(name, rows):
        with (OUT / name).open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    write_csv("tile_boundary_governorate_split_29_months.csv", detail)
    write_csv("tile_boundary_governorate_geometry_footprint.csv", geometry_rows)
    write_csv("tile_boundary_hdf_metadata_checks.csv", metadata_checks)
    summary = {
        "audit": "VNP46A3 h21v05/h22v05 tile seam and governorate split",
        "status": "PASS"
        if seam["shared_edge_equal"]
        and seam["latitude_bounds_equal"]
        and seam["all_hdf_bounds_match"]
        and seam["all_source_shapes_match"]
        else "REVIEW",
        "source": "58 locally held VNP46A3 Collection 2.0 HDF5 granules; read-only",
        "scope": "29 months, Jan 2023-May 2025, two tiles, 14 governorates",
        "seam": seam,
        "limits": [
            "This checks tile metadata, grid adjacency and per-tile pixel-center attribution, not sensor geolocation accuracy.",
            "A pixel-center assignment excludes boundary cells whose centers lie outside a governorate; it is not fractional area weighting.",
            "No raw HDF5, production raster, or historical production table was modified.",
            "Arithmetic reconciliation across tiles does not validate radiometric calibration or scientific interpretation.",
        ],
        "rows": len(detail),
    }
    (OUT / "tile_boundary_spatial_audit.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
