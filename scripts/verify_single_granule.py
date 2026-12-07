"""
Single Authorized Granule Verification Script
Project: Syrian Nighttime Lights Monitoring
Scope: EXACTLY ONE granule - VNP46A3.A2023001.h21v05.002.2025160181733.h5 (Jan 2023, Tile h21v05)
Strict Rule: No mosaic, no clipping, no zonal statistics, no indicators, no additional downloads.
"""

import os
import sys
import json
import requests
import h5py
import numpy as np
import rasterio

sys.path.insert(0, os.path.abspath("scripts"))
from download_pilot_granules import (
    download_granule_resumable,
    validate_radiance_unit_strictly,
    ACCEPTED_RADIANCE_UNITS_CANONICAL,
)

TARGET_GRANULE = "VNP46A3.A2023001.h21v05.002.2025160181733.h5"
DOWNLOAD_URL = "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023001.h21v05.002.2025160181733.h5"
OUTPUT_DIR = "data/raw/rasters"
DEST_PATH = os.path.join(OUTPUT_DIR, TARGET_GRANULE)
AUDIT_PATH = os.path.join("data", "processed", "single_granule_verification_audit.json")


def run_single_granule_verification(token=None):
    # Fail closed before directory creation, HTTP inspection, or download.
    if os.path.exists(DEST_PATH) or os.path.exists(AUDIT_PATH):
        raise FileExistsError(
            "Refusing to overwrite the existing granule or single-granule audit evidence."
        )

    print("=== SINGLE AUTHORIZED GRANULE VERIFICATION ===")
    print(f"Target Granule: {TARGET_GRANULE}")
    print(f"Download URL:   {DOWNLOAD_URL}")
    print(f"Destination:    {DEST_PATH}")

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    headers = {"Authorization": f"Bearer {token.strip()}"} if token else {}

    # 1. HTTP Inspection & Download
    print("\n--- 1. HTTP Status & Download ---")
    resp_head = requests.head(
        DOWNLOAD_URL, headers=headers, allow_redirects=True, timeout=30
    )
    print(f"HTTP Status: {resp_head.status_code}")
    print(f"Content-Length (header): {resp_head.headers.get('Content-Length')} bytes")
    print(f"Content-Type: {resp_head.headers.get('Content-Type')}")
    print(f"ETag: {resp_head.headers.get('ETag')}")
    print(f"Accept-Ranges: {resp_head.headers.get('Accept-Ranges')}")

    # Download single file
    status, sha256_hex, file_size = download_granule_resumable(
        DOWNLOAD_URL, DEST_PATH, headers=headers, expected_size_mb=103.52
    )
    print(f"Acquisition Status: {status}")
    print(f"File Size on Disk:  {file_size} bytes ({file_size / 1024 / 1024:.2f} MB)")
    print(f"SHA-256 Checksum:  {sha256_hex}")

    # 2. HDF5 Structure & Datasets Audit
    print("\n--- 2. HDF5 Structure & Dataset Presence ---")
    report = {
        "granule_name": TARGET_GRANULE,
        "http_status": resp_head.status_code,
        "content_length_header": resp_head.headers.get("Content-Length"),
        "file_size_disk": file_size,
        "sha256": sha256_hex,
        "layers": {},
        "root_attributes": {},
        "spatial_verification": {},
    }

    with h5py.File(DEST_PATH, "r") as h5:
        # Top-level groups/datasets
        all_keys = []

        def visit_fn(name, obj):
            if isinstance(obj, h5py.Dataset):
                all_keys.append(name)

        h5.visititems(visit_fn)
        print(f"Total HDF5 datasets found: {len(all_keys)}")
        print("Datasets list:")
        for k in all_keys:
            print(f"  - {k}")

        # Target layer audit
        target_check_layers = [
            "AllAngle_Composite_Snow_Free",
            "AllAngle_Composite_Snow_Free_Quality",
            "AllAngle_Composite_Snow_Covered",
            "AllAngle_Composite_Snow_Covered_Quality",
            "AllAngle_Composite_Snow_Free_Num",
            "AllAngle_Composite_Snow_Covered_Num",
            "Land_Water_Mask",
            "Mandatory_Quality",
        ]

        print("\n--- 3. Target Layer Presence & Metadata ---")
        for layer_name in target_check_layers:
            # Match layer name in dataset paths
            matching_ds = [
                k for k in all_keys if k.endswith(layer_name) or k == layer_name
            ]
            if matching_ds:
                ds_path = matching_ds[0]
                ds = h5[ds_path]
                attrs = {}
                for ak, av in ds.attrs.items():
                    if isinstance(av, bytes):
                        attrs[ak] = av.decode("utf-8", errors="ignore")
                    elif isinstance(av, np.ndarray):
                        attrs[ak] = av.tolist()
                    elif hasattr(av, "item"):
                        attrs[ak] = av.item()
                    else:
                        attrs[ak] = av

                layer_info = {
                    "path": ds_path,
                    "present": True,
                    "shape": list(ds.shape),
                    "dtype": str(ds.dtype),
                    "_FillValue": attrs.get("_FillValue") or attrs.get("FillValue"),
                    "scale_factor": attrs.get("scale_factor") or attrs.get("scale"),
                    "add_offset": attrs.get("add_offset") or attrs.get("offset"),
                    "units": attrs.get("units") or attrs.get("unit"),
                    "valid_range": attrs.get("valid_range"),
                    "all_attrs": attrs,
                }
                print(f"[FOUND] {layer_name}:")
                print(f"   Shape: {layer_info['shape']}, Dtype: {layer_info['dtype']}")
                print(f"   FillValue: {layer_info['_FillValue']}")
                print(
                    f"   scale_factor: {layer_info['scale_factor']}, add_offset: {layer_info['add_offset']}"
                )
                print(f"   units: {layer_info['units']}")
                print(f"   valid_range: {layer_info['valid_range']}")
                report["layers"][layer_name] = layer_info
            else:
                print(f"[NOT FOUND] {layer_name}")
                report["layers"][layer_name] = {"present": False}

        # Root attributes (CoreMetadata, StructMetadata)
        print("\n--- 4. Root Structural & Spatial Metadata ---")
        for rk in h5.attrs.keys():
            report["root_attributes"][rk] = str(type(h5.attrs[rk]))
            print(f"  Root Attribute: {rk}")

    # 5. Geotransform & Spatial Coordinates via Rasterio
    print("\n--- 5. Raster Geotransform & Spatial Verification ---")
    with rasterio.open(DEST_PATH) as src:
        print(f"Subdatasets count: {len(src.subdatasets)}")
        if src.subdatasets:
            first_sds = src.subdatasets[0]
            print(f"Opening first subdataset: {first_sds}")
            with rasterio.open(first_sds) as sds_src:
                bounds = sds_src.bounds
                crs = str(sds_src.crs)
                transform = sds_src.transform
                res = sds_src.res
                shape = (sds_src.height, sds_src.width)

                print(f"CRS: {crs}")
                print(
                    f"Bounds: Left={bounds.left}, Bottom={bounds.bottom}, Right={bounds.right}, Top={bounds.top}"
                )
                print(f"Resolution (dx, dy): {res}")
                print(f"Dimensions (height, width): {shape}")
                print(f"Affine Transform: {transform}")

                report["spatial_verification"] = {
                    "crs": crs,
                    "bounds": [bounds.left, bounds.bottom, bounds.right, bounds.top],
                    "resolution": list(res),
                    "shape": list(shape),
                    "transform": [
                        transform.a,
                        transform.b,
                        transform.c,
                        transform.d,
                        transform.e,
                        transform.f,
                    ],
                }

                # Compare to CMR bounds
                cmr_expected_bounds = [30.0, 30.0, 40.0, 40.0]
                bounds_match = (
                    np.isclose(bounds.left, cmr_expected_bounds[0], atol=1e-4)
                    and np.isclose(bounds.bottom, cmr_expected_bounds[1], atol=1e-4)
                    and np.isclose(bounds.right, cmr_expected_bounds[2], atol=1e-4)
                    and np.isclose(bounds.top, cmr_expected_bounds[3], atol=1e-4)
                )
                print(f"Matches CMR Expected Bounds [30, 30, 40, 40]: {bounds_match}")
                report["spatial_verification"]["matches_cmr_expected"] = bool(
                    bounds_match
                )

    # 6. Radiance Fill & Unit Comparison
    print("\n--- 6. Radiance Fill & Unit Whitelist Comparison ---")
    rad_meta = report["layers"].get("AllAngle_Composite_Snow_Free", {})
    actual_fill = rad_meta.get("_FillValue")
    actual_unit = rad_meta.get("units")

    print(f"Actual Radiance _FillValue: {actual_fill} (Type: {type(actual_fill)})")
    is_fill_compatible = np.float32(actual_fill) == np.float32(-999.9)
    print(
        f"Compatible with current code (np.float32(actual_fill) == np.float32(-999.9)): {is_fill_compatible}"
    )

    print(f"\nActual Radiance units string: '{actual_unit}'")
    unit_valid = validate_radiance_unit_strictly(str(actual_unit))
    print(f"Passes downloader strict unit validation: {unit_valid}")
    print(
        f"In canonical units set: {str(actual_unit).strip().lower() in ACCEPTED_RADIANCE_UNITS_CANONICAL}"
    )

    # Save verification JSON audit
    os.makedirs(os.path.dirname(AUDIT_PATH), exist_ok=True)
    with open(AUDIT_PATH, "x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\nSaved verification audit to {AUDIT_PATH}")
    print("=== SINGLE GRANULE AUDIT COMPLETED ===")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Single Granule Verification")
    parser.add_argument(
        "--token", type=str, default=None, help="NASA Earthdata Bearer Token"
    )
    args = parser.parse_args()
    tok = args.token or os.environ.get("EARTHDATA_TOKEN")
    run_single_granule_verification(token=tok)
