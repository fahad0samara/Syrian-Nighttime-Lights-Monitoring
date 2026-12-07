"""
preflight_2023_04.py
Pre-flight verification for Phase 4D (April 2023).
"""

import os
import sys
import json
import hashlib
import shutil
import h5py
import geopandas as gpd


def main():
    print("=== 1. Checking Disk Space ===")
    total, used, free = shutil.disk_usage("C:\\")
    free_gb = free / (1024**3)
    print(f"Free disk space on C:\\: {free} bytes ({free_gb:.3f} GB)")
    if free < 1.5 * (1024**3):
        print(f"ERROR: Free disk space {free_gb:.3f} GB is less than required 1.5 GB!")
        sys.exit(1)

    print("\n=== 2. Checking Manifest for April 2023 ===")
    manifest_path = os.path.join("data", "processed", "download_manifest_2023.json")
    assert os.path.exists(manifest_path), f"Missing manifest: {manifest_path}"
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    apr_records = [
        r
        for r in manifest
        if r.get("month") == "2023-04" or "A2023091" in r.get("granule_name", "")
    ]
    print(f"Found {len(apr_records)} April records in manifest:")
    assert len(apr_records) == 2, f"Expected 2 April records, found {len(apr_records)}"

    raw_dir = os.path.join("data", "raw", "rasters")
    for r in apr_records:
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
        assert actual_sha == r["sha256"], (
            f"SHA mismatch for {p}: {actual_sha} != {r['sha256']}"
        )
        print(
            f"Verified {gname} (Tile: {r['tile']}, Size: {actual_size} bytes, SHA-256: {actual_sha})"
        )

    print("\n=== 3. Checking HDF5 Integrity and Required Datasets ===")
    req_layers = [
        "AllAngle_Composite_Snow_Free",
        "AllAngle_Composite_Snow_Free_Quality",
        "AllAngle_Composite_Snow_Free_Num",
        "Land_Water_Mask",
    ]
    for r in apr_records:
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

    print("\n=== 4. Checking Boundaries GeoPackage ===")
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

    print("\n=== 5. Checking Q1 Outputs Are Present and Protected ===")
    jan_dir = os.path.join("data", "processed", "spatial_pilot", "2023_01")
    feb_dir = os.path.join("data", "processed", "spatial_pilot", "2023_02")
    mar_dir = os.path.join("data", "processed", "spatial_pilot", "2023_03")
    cross_dir = os.path.join(
        "data", "processed", "spatial_pilot", "cross_month_review_2023_01_03"
    )

    assert os.path.exists(jan_dir), f"Missing Jan dir: {jan_dir}"
    assert os.path.exists(feb_dir), f"Missing Feb dir: {feb_dir}"
    assert os.path.exists(mar_dir), f"Missing Mar dir: {mar_dir}"
    assert os.path.exists(cross_dir), f"Missing Cross dir: {cross_dir}"

    print("All Q1 directories exist.")
    print("\nAll Phase 4D pre-flight checks passed successfully!")


if __name__ == "__main__":
    main()
