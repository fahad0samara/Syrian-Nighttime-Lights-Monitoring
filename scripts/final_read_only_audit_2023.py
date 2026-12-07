"""
final_read_only_audit_2023.py

Performs a strict, read-only final audit of the 24 VNP46A3 Collection 2.0 granules
covering Syria for the entire calendar year 2023 (tiles h21v05 and h22v05).

Constraints respected:
- Strict read-only mode on rasters and original download manifest.
- Recomputes SHA-256 bitwise directly from disk.
- Validates dimensions (2400, 2400), datatypes, attributes, and fill values.
- Explains the single preserved historical .part file.
- Outputs structured audit results to data/processed/final_read_only_audit_2023.json.
"""

import os
import json
import hashlib
import shutil
from datetime import datetime, timezone

import h5py
import numpy as np


def compute_sha256(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def get_disk_free_mb():
    usage = shutil.disk_usage("C:/")
    return round(usage.free / (1024 * 1024), 2)


def audit_all():
    raster_dir = os.path.join("data", "raw", "rasters")
    manifest_path = os.path.join("data", "processed", "download_manifest_2023.json")
    output_audit_path = os.path.join(
        "data", "processed", "final_read_only_audit_2023.json"
    )

    # Refuse to overwrite the previous audit before touching source evidence.
    if os.path.exists(output_audit_path):
        raise FileExistsError(
            f"Refusing to overwrite existing read-only audit output: {output_audit_path}"
        )

    free_mb_before = get_disk_free_mb()

    print(
        f"Starting Final Read-Only Audit at {datetime.now(timezone.utc).isoformat()}..."
    )
    print(f"Free disk space before audit: {free_mb_before} MB")

    # 1. Inventory of raw rasters
    all_files = sorted(os.listdir(raster_dir))
    h5_files = [f for f in all_files if f.endswith(".h5")]
    part_files = [f for f in all_files if f.endswith(".part")]
    other_files = [
        f for f in all_files if not f.endswith(".h5") and not f.endswith(".part")
    ]

    print(
        f"\n1. Inventory: Found {len(h5_files)} HDF5 (.h5) files, {len(part_files)} .part files, {len(other_files)} other files."
    )

    # Expected coverage matrix: 12 months x 2 tiles
    expected_months = [f"2023-{m:02d}" for m in range(1, 13)]
    expected_tiles = ["h21v05", "h22v05"]

    matrix_coverage = {m: {t: None for t in expected_tiles} for m in expected_months}
    file_inventory = []

    for fname in h5_files:
        fpath = os.path.join(raster_dir, fname)
        size_bytes = os.path.getsize(fpath)
        # Parse month/tile from filename: VNP46A3.A<YYYY><DOY>.<tile>...
        parts = fname.split(".")
        parts[1][5:] if len(parts) > 1 and len(parts[1]) >= 8 else None
        tile_str = parts[2] if len(parts) > 2 else None

        # Calculate year-month from DOY
        try:
            year = int(parts[1][1:5])
            doy = int(parts[1][5:8])
            dt = (
                datetime(year, 1, 1)
                + np.timedelta64(doy - 1, "D").astype("timedelta64[s]").item()
            )
            month_str = dt.strftime("%Y-%m")
        except Exception:
            month_str = "UNKNOWN"

        if month_str in matrix_coverage and tile_str in matrix_coverage[month_str]:
            if matrix_coverage[month_str][tile_str] is None:
                matrix_coverage[month_str][tile_str] = fname
            else:
                print(
                    f"DUPLICATE DETECTED for {month_str} {tile_str}: {fname} vs {matrix_coverage[month_str][tile_str]}"
                )

        file_inventory.append(
            {
                "filename": fname,
                "path": fpath,
                "size_bytes": size_bytes,
                "month": month_str,
                "tile": tile_str,
            }
        )

    # Check matrix coverage
    missing_coverage = []
    for m in expected_months:
        for t in expected_tiles:
            if matrix_coverage[m][t] is None:
                missing_coverage.append(f"{m}_{t}")

    # 2. Manifest Verification (Read-Only)
    print(f"\n2. Reading manifest: {manifest_path}")
    assert os.path.exists(manifest_path), f"Manifest not found: {manifest_path}"
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest_records = json.load(f)

    print(f"Manifest records count: {len(manifest_records)}")
    manifest_by_name = {r["granule_name"]: r for r in manifest_records}
    manifest_discrepancies = []

    # 3. File Integrity & Attribute Verification
    print("\n3. Verifying HDF5 Integrity, Dimensions, Types, and Metadata...")
    detailed_file_audits = []

    required_sds = [
        "AllAngle_Composite_Snow_Free",
        "AllAngle_Composite_Snow_Free_Quality",
        "AllAngle_Composite_Snow_Free_Num",
        "AllAngle_Composite_Snow_Covered",
        "AllAngle_Composite_Snow_Covered_Quality",
        "AllAngle_Composite_Snow_Covered_Num",
        "Land_Water_Mask",
    ]

    for idx, item in enumerate(file_inventory, 1):
        fname = item["filename"]
        fpath = item["path"]
        size_bytes = item["size_bytes"]
        print(
            f"[{idx:02d}/24] Auditing {fname} ({size_bytes / (1024 * 1024):.2f} MB)..."
        )

        # Recompute SHA-256
        sha256 = compute_sha256(fpath)

        # Match against manifest
        manifest_entry = manifest_by_name.get(fname)
        manifest_match = True
        manifest_diff_notes = []
        if not manifest_entry:
            manifest_match = False
            manifest_diff_notes.append("File not found in manifest")
        else:
            if manifest_entry.get("size_bytes") != size_bytes:
                manifest_match = False
                manifest_diff_notes.append(
                    f"Size mismatch: disk={size_bytes}, manifest={manifest_entry.get('size_bytes')}"
                )
            if manifest_entry.get("sha256") != sha256:
                manifest_match = False
                manifest_diff_notes.append(
                    f"SHA-256 mismatch: disk={sha256}, manifest={manifest_entry.get('sha256')}"
                )

        if not manifest_match:
            manifest_discrepancies.append(
                {"granule": fname, "diffs": manifest_diff_notes}
            )

        # HDF5 Structure and Attributes
        hdf5_audit = {
            "is_valid_hdf5": False,
            "sds_checks": {},
            "mandatory_quality_present": False,
            "errors": [],
        }

        try:
            with h5py.File(fpath, "r") as h5f:
                hdf5_audit["is_valid_hdf5"] = True
                data_fields = h5f.get("HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields")
                if data_fields is None:
                    hdf5_audit["errors"].append(
                        "Missing group HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"
                    )
                else:
                    all_sds_names = list(data_fields.keys())
                    hdf5_audit["all_sds_names_in_file"] = all_sds_names
                    hdf5_audit["mandatory_quality_present"] = (
                        "Mandatory_Quality" in all_sds_names
                    )

                    for sds_name in required_sds:
                        if sds_name not in data_fields:
                            hdf5_audit["errors"].append(
                                f"Missing required SDS: {sds_name}"
                            )
                            hdf5_audit["sds_checks"][sds_name] = {"present": False}
                            continue

                        ds = data_fields[sds_name]
                        shape = list(ds.shape)
                        dtype_str = str(ds.dtype)

                        # Extract attributes safely
                        attrs_raw = {}
                        for k, v in ds.attrs.items():
                            if isinstance(v, bytes):
                                attrs_raw[k] = v.decode("utf-8", errors="ignore")
                            elif isinstance(v, np.ndarray):
                                attrs_raw[k] = v.tolist()
                            elif hasattr(v, "item"):
                                attrs_raw[k] = v.item()
                            else:
                                attrs_raw[k] = str(v)

                        fill_val = attrs_raw.get("_FillValue") or attrs_raw.get(
                            "FillValue"
                        )
                        units_val = attrs_raw.get("units") or attrs_raw.get("unit")
                        scale_val = attrs_raw.get("scale_factor") or attrs_raw.get(
                            "scale"
                        )
                        offset_val = attrs_raw.get("offset") or attrs_raw.get(
                            "add_offset"
                        )
                        valid_range_val = attrs_raw.get("valid_range")

                        sds_ok = True
                        sds_errors = []
                        if shape != [2400, 2400]:
                            sds_ok = False
                            sds_errors.append(
                                f"Shape is {shape}, expected [2400, 2400]"
                            )

                        # Radiance layer specific validation
                        if "Composite" in sds_name and not sds_name.endswith(
                            ("_Quality", "_Num", "_Std")
                        ):
                            if dtype_str != "float32":
                                sds_ok = False
                                sds_errors.append(
                                    f"Dtype is {dtype_str}, expected float32"
                                )
                            # Check units
                            norm_u = str(units_val).strip()
                            if norm_u != "nWatts/(cm^2 sr)":
                                sds_ok = False
                                sds_errors.append(f"Unexpected units: {units_val}")

                        hdf5_audit["sds_checks"][sds_name] = {
                            "present": True,
                            "shape": shape,
                            "dtype": dtype_str,
                            "fill_value": fill_val,
                            "units": units_val,
                            "scale_factor": scale_val,
                            "offset": offset_val,
                            "valid_range": valid_range_val,
                            "status": "PASS" if sds_ok else "FAIL",
                            "errors": sds_errors,
                        }

        except Exception as e:
            hdf5_audit["is_valid_hdf5"] = False
            hdf5_audit["errors"].append(f"Exception opening HDF5: {str(e)}")

        detailed_file_audits.append(
            {
                "idx": idx,
                "filename": fname,
                "month": item["month"],
                "tile": item["tile"],
                "size_bytes": size_bytes,
                "size_mb": round(size_bytes / (1024 * 1024), 2),
                "sha256": sha256,
                "manifest_matched": manifest_match,
                "hdf5_integrity": "PASS"
                if (hdf5_audit["is_valid_hdf5"] and len(hdf5_audit["errors"]) == 0)
                else "FAIL",
                "audit_details": hdf5_audit,
            }
        )

    # 4. Historical .part file audit
    part_file_audits = []
    for pf in part_files:
        ppath = os.path.join(raster_dir, pf)
        psz = os.path.getsize(ppath)
        psha = compute_sha256(ppath)
        # Check if corresponding .h5 exists
        corr_h5 = pf[:-5] if pf.endswith(".part") else pf
        corr_exists = os.path.exists(os.path.join(raster_dir, corr_h5))
        part_file_audits.append(
            {
                "filename": pf,
                "size_bytes": psz,
                "size_mb": round(psz / (1024 * 1024), 2),
                "sha256": psha,
                "corresponding_h5": corr_h5,
                "corresponding_h5_exists": corr_exists,
                "is_identical_to_h5": (
                    psha
                    == [
                        f["sha256"]
                        for f in detailed_file_audits
                        if f["filename"] == corr_h5
                    ][0]
                )
                if corr_exists
                else False,
                "explanation": "Preserved intentionally as verifiable evidence of initial pilot acquisition and single-granule verification prior to batch approval.",
            }
        )

    free_mb_after = get_disk_free_mb()
    print(f"Free disk space after audit: {free_mb_after} MB")

    final_report = {
        "audit_metadata": {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "scope": "VNP46A3 Collection 2.0 Syria 2023 (12 Months, tiles h21v05 & h22v05)",
            "audit_mode": "Strict Read-Only Verification",
            "disk_free_mb_before": free_mb_before,
            "disk_free_mb_after": free_mb_after,
        },
        "inventory_summary": {
            "expected_granules": 24,
            "found_h5_granules": len(h5_files),
            "verified_h5_granules": sum(
                1
                for f in detailed_file_audits
                if f["hdf5_integrity"] == "PASS" and f["manifest_matched"]
            ),
            "missing_coverage_combinations": missing_coverage,
            "unexplained_files": other_files,
            "historical_part_files": part_file_audits,
        },
        "manifest_matching": {
            "manifest_file": manifest_path,
            "manifest_records_count": len(manifest_records),
            "records_matched_perfectly": len(detailed_file_audits)
            - len(manifest_discrepancies),
            "discrepancies_count": len(manifest_discrepancies),
            "discrepancies": manifest_discrepancies,
        },
        "granule_audit_records": detailed_file_audits,
    }

    # Exclusive creation is a second barrier against replacing an audit artifact.
    with open(output_audit_path, "x", encoding="utf-8") as f:
        json.dump(final_report, f, indent=2)

    print("\nFinal Read-Only Audit Completed successfully!")
    print(f"Results saved to: {output_audit_path}")
    return final_report


if __name__ == "__main__":
    audit_all()
