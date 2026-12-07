"""
preflight_2023_02.py
Pre-flight verification for Phase 4B (February 2023).
"""

import os
import json
import hashlib
import h5py
import geopandas as gpd


def main():
    print("=== 1. Checking Manifest for February 2023 ===")
    manifest_path = os.path.join("data", "processed", "download_manifest_2023.json")
    with open(manifest_path, "r") as f:
        manifest = json.load(f)

    feb_records = [
        r
        for r in manifest
        if r.get("month") == "2023-02" or "A2023032" in r.get("granule_name", "")
    ]
    print(f"Found {len(feb_records)} February records in manifest:")
    assert len(feb_records) == 2, (
        f"Expected 2 February records, found {len(feb_records)}"
    )

    raw_dir = os.path.join("data", "raw", "rasters")
    for r in feb_records:
        gname = r["granule_name"]
        p = os.path.join(raw_dir, gname)
        assert os.path.exists(p), f"Missing file: {p}"
        actual_size = os.path.getsize(p)
        expected_size = r["size_bytes"]
        assert actual_size == expected_size, (
            f"Size mismatch for {p}: {actual_size} != {expected_size}"
        )

        # Hash check
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            while chunk := fh.read(1024 * 1024):
                h.update(chunk)
        actual_sha = h.hexdigest()
        assert actual_sha == r["sha256"], f"SHA mismatch for {p}"
        print(
            f"Verified {gname} (Tile: {r['tile']}, Size: {actual_size} bytes, SHA-256: {actual_sha})"
        )

    print("\n=== 2. Checking HDF5 Integrity and Layers ===")
    req_layers = [
        "AllAngle_Composite_Snow_Free",
        "AllAngle_Composite_Snow_Free_Quality",
        "AllAngle_Composite_Snow_Free_Num",
        "Land_Water_Mask",
    ]
    for r in feb_records:
        p = os.path.join(raw_dir, r["granule_name"])
        with h5py.File(p, "r") as h5:
            grid = h5["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            for line in req_layers:
                assert line in grid, f"Missing layer {line} in {p}"
                ds = grid[line]
                print(
                    f"{r['tile']} layer {line:35s}: shape={ds.shape}, dtype={ds.dtype}"
                )
                assert ds.shape == (2400, 2400), f"Bad shape {ds.shape}"

    print("\n=== 3. Checking Boundaries GeoPackage ===")
    gpkg_path = os.path.join("data", "processed", "boundaries", "syria_adm.gpkg")
    assert os.path.exists(gpkg_path), f"Missing {gpkg_path}"
    gdf_adm1 = gpd.read_file(gpkg_path, layer="adm1_governorates")
    gdf_adm0 = gpd.read_file(gpkg_path, layer="adm0_national")
    print(
        f"ADM1: {len(gdf_adm1)} rows, CRS: {gdf_adm1.crs}, Valid geoms: {gdf_adm1.is_valid.all()}"
    )
    print(
        f"ADM0: {len(gdf_adm0)} rows, CRS: {gdf_adm0.crs}, Valid geoms: {gdf_adm0.is_valid.all()}"
    )
    assert len(gdf_adm1) == 14 and gdf_adm1["adm1_pcode"].nunique() == 14

    print("\nAll pre-flight checks passed successfully!")


if __name__ == "__main__":
    main()
