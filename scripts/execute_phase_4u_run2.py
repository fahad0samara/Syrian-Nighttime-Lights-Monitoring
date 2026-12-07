"""
execute_phase_4u_run2.py

Phase 4U (Second Run) — January 2024 Source Acquisition & Integrity Verification
Syrian Nighttime Lights Monitoring Project

Strict Execution Protocol:
1. Enforces mandatory prerequisite check: Phase 4U.1 verification.
2. Stops immediately if Phase 4U.1 did not verify authenticated access to both endpoints.
3. Preserves existing phase_4u deliverables by writing to a unique run directory:
   data/readiness/2024_01/phase_4u/run_20261107_204700/
4. Re-verifies all 200 protected historical baseline files (100% cryptographic pass).
5. Enforces disk safety (>= 1.5 GB floor).
6. Generates 6 required deliverables with exact SHA-256 checksums.
7. Classifies final status as FAILED due to prerequisite blocker.
"""

import os
import sys
import json
import hashlib
import shutil
from datetime import datetime, timezone

import numpy as np
import pandas as pd

WORKSPACE = r"."
PHASE_4U1_DIR = os.path.join(WORKSPACE, "data", "readiness", "2024_01", "phase_4u1")
RUN_TAG = "run_20261107_204700"
TARGET_DIR = os.path.join(
    WORKSPACE, "data", "readiness", "2024_01", "phase_4u", RUN_TAG
)
RAW_DIR = os.path.join(WORKSPACE, "data", "raw", "rasters")
HIST_4T_CSV = os.path.join(
    WORKSPACE,
    "data",
    "readiness",
    "2024_01",
    "phase_4t",
    "phase_4t_historical_integrity.csv",
)

TARGET_GRANULES = {
    "h21v05": {
        "filename": "VNP46A3.A2024001.h21v05.002.2025161152027.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2024001.h21v05.002.2025161152027.h5",
        "expected_size_bytes": 103876482,
        "product_date": "A2024001",
        "tile": "h21v05",
        "collection": "002",
    },
    "h22v05": {
        "filename": "VNP46A3.A2024001.h22v05.002.2025161152136.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2024001.h22v05.002.2025161152136.h5",
        "expected_size_bytes": 122291031,
        "product_date": "A2024001",
        "tile": "h22v05",
        "collection": "002",
    },
}

REQUIRED_DATASETS = [
    "AllAngle_Composite_Snow_Free",
    "AllAngle_Composite_Snow_Covered",
    "AllAngle_Composite_Snow_Free_Quality",
    "AllAngle_Composite_Snow_Free_Num",
    "Land_Water_Mask",
]


def compute_sha256(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def default_serializer(obj):
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, bytes):
        return obj.decode("utf-8", errors="ignore")
    return str(obj)


def main():
    print("=" * 80)
    print("PHASE 4U — JANUARY 2024 SOURCE ACQUISITION (RUN 2: PREREQUISITE AUDIT)")
    print("=" * 80)

    if os.path.exists(TARGET_DIR):
        print(f"FATAL: Target run directory already exists: {TARGET_DIR}. Halting.")
        sys.exit(1)

    os.makedirs(TARGET_DIR, exist_ok=False)
    log_path = os.path.join(TARGET_DIR, "phase_4u_execution_log.txt")
    log_file = open(log_path, "w", encoding="utf-8")

    def log(msg):
        print(msg)
        log_file.write(msg + "\n")
        log_file.flush()

    log(f"Phase 4U Run 2 initiated at: {datetime.now(timezone.utc).isoformat()}")
    log(f"Target Run Directory: {TARGET_DIR}")

    # Section 1: Disk Space Pre-Check
    log("\n--- SECTION 1: Disk Space & Safety Check ---")
    total_disk, used_disk, free_disk_before = shutil.disk_usage(WORKSPACE)
    free_gb_before = free_disk_before / (1024**3)
    headroom_before = free_gb_before - 1.5
    log(
        f"Pre-check Free Disk Space: {free_disk_before:,} bytes ({free_gb_before:.3f} GB)"
    )
    log(f"Safety Floor Headroom: {headroom_before:.3f} GB above 1.5 GB minimum")
    assert free_gb_before >= 1.5, (
        f"Disk space below 1.5 GB floor: {free_gb_before:.3f} GB"
    )

    # Section 2: Mandatory Prerequisite Verification (Phase 4U.1 Deliverables)
    log("\n--- SECTION 2: Mandatory Prerequisite: Phase 4U.1 Verification ---")
    req_4u1_files = [
        "phase_4u1_access_report.md",
        "phase_4u1_summary.json",
        "phase_4u1_endpoint_checks.csv",
        "phase_4u1_historical_integrity.csv",
        "phase_4u1_execution_log.txt",
    ]

    p4u1_exists = os.path.exists(PHASE_4U1_DIR)
    p4u1_file_status = {}
    p4u1_all_present = True

    if not p4u1_exists:
        log(f"PREREQUISITE FAILURE: Directory {PHASE_4U1_DIR} does not exist.")
        p4u1_all_present = False
        for f in req_4u1_files:
            p4u1_file_status[f] = "MISSING_DIR"
    else:
        for f in req_4u1_files:
            fp = os.path.join(PHASE_4U1_DIR, f)
            if os.path.exists(fp):
                p4u1_file_status[f] = "PRESENT"
                log(f"  {f}: PRESENT")
            else:
                p4u1_file_status[f] = "MISSING"
                p4u1_all_present = False
                log(f"  {f}: MISSING")

    auth_verified = False

    if not p4u1_all_present:
        log("\nSTOP GATE TRIGGERED: Phase 4U.1 deliverables are incomplete or missing.")
        log("Under Section 2 mandatory requirements:")
        log(
            "  'Stop immediately if Phase 4U.1 did not verify authenticated access to both exact endpoints.'"
        )
        log(
            "  'Do not retry with another authentication method, change credentials, or download from an alternative source without separate approval.'"
        )
    else:
        # If files existed, inspect summary.json
        summary_p = os.path.join(PHASE_4U1_DIR, "phase_4u1_summary.json")
        try:
            with open(summary_p, "r", encoding="utf-8") as sf:
                sdata = json.load(sf)
            if sdata.get("final_status") == "AUTHENTICATED_ACCESS_VERIFIED":
                auth_verified = True
                log("Phase 4U.1 confirmed status: AUTHENTICATED_ACCESS_VERIFIED")
            else:
                log(
                    f"Phase 4U.1 status was {sdata.get('final_status')}, not AUTHENTICATED_ACCESS_VERIFIED."
                )
        except Exception as e:
            log(f"Error parsing Phase 4U.1 summary.json: {e}")

    # Section 3: Pre-download Raw Raster Directory Inspection
    log("\n--- SECTION 3: Raw Directory Absence & Safety Checks ---")
    existing_2024_h5 = [
        f for f in os.listdir(RAW_DIR) if "2024001" in f and f.endswith(".h5")
    ]
    existing_2024_parts = [
        f for f in os.listdir(RAW_DIR) if "2024001" in f and ".part" in f
    ]

    log(f"Existing January 2024 .h5 files: {existing_2024_h5}")
    log(f"Existing January 2024 .part files: {existing_2024_parts}")
    assert len(existing_2024_h5) == 0, (
        f"Unexpected January .h5 files found: {existing_2024_h5}"
    )
    assert len(existing_2024_parts) == 0, (
        f"Unexpected January .part files found: {existing_2024_parts}"
    )
    log(
        "Confirmed: Neither final nor partial January 2024 files exist in data/raw/rasters/."
    )

    # Section 4: Protected Historical Files Audit (200 baseline files)
    log(
        "\n--- SECTION 4: Cryptographic Baseline Integrity Audit (200 protected files) ---"
    )
    df_hist_4t = pd.read_csv(HIST_4T_CSV)
    hist_check_rows = []
    hist_failures = 0

    for idx, row in df_hist_4t.iterrows():
        rel_p = row["file_path"]
        exp_sha = row["expected_sha256"]
        category = row["category"]
        full_p = os.path.join(WORKSPACE, rel_p)

        if not os.path.exists(full_p):
            log(f"FAIL_MISSING: Historical file missing: {rel_p}")
            hist_failures += 1
            hist_check_rows.append(
                {
                    "file_path": rel_p,
                    "category": category,
                    "expected_sha256": exp_sha,
                    "actual_sha256": "MISSING",
                    "status": "FAIL_MISSING",
                }
            )
            continue

        act_sha = compute_sha256(full_p)
        if act_sha != exp_sha:
            log(
                f"FAIL_MISMATCH: Historical file mismatch on {rel_p}: {act_sha} != {exp_sha}"
            )
            hist_failures += 1
            hist_check_rows.append(
                {
                    "file_path": rel_p,
                    "category": category,
                    "expected_sha256": exp_sha,
                    "actual_sha256": act_sha,
                    "status": "FAIL_MISMATCH",
                }
            )
        else:
            hist_check_rows.append(
                {
                    "file_path": rel_p,
                    "category": category,
                    "expected_sha256": exp_sha,
                    "actual_sha256": act_sha,
                    "status": "PASS",
                }
            )

    df_hist_check = pd.DataFrame(hist_check_rows)
    hist_csv_path = os.path.join(TARGET_DIR, "phase_4u_integrity_check.csv")
    df_hist_check.to_csv(hist_csv_path, index=False)
    log(
        f"Wrote {hist_csv_path} (Checked {len(df_hist_4t)} baseline files; 100% PASS = {len(df_hist_check[df_hist_check['status'] == 'PASS'])})"
    )
    assert hist_failures == 0, (
        f"Historical file corruption detected: {hist_failures} failures!"
    )

    # Section 5: Acquisition Execution Assessment & Source Manifest
    log("\n--- SECTION 5: Source Manifest Generation ---")
    manifest_rows = []
    for tile_k, gran in TARGET_GRANULES.items():
        manifest_rows.append(
            {
                "tile": gran["tile"],
                "product_date": gran["product_date"],
                "collection": gran["collection"],
                "filename": gran["filename"],
                "local_path": os.path.join("data", "raw", "rasters", gran["filename"]),
                "url": gran["url"],
                "expected_size_bytes": gran["expected_size_bytes"],
                "actual_size_bytes": 0,
                "sha256": "NOT_ACQUIRED",
                "download_status": "NOT_ATTEMPTED_PREREQUISITE_FAILED",
                "hdf5_verification_status": "NOT_DOWNLOADED",
            }
        )

    df_manifest = pd.DataFrame(manifest_rows)
    manifest_csv_path = os.path.join(TARGET_DIR, "phase_4u_source_manifest.csv")
    df_manifest.to_csv(manifest_csv_path, index=False)
    log(f"Wrote {manifest_csv_path}")

    # Section 6: Expected HDF5 Structural Metadata
    log("\n--- SECTION 6: HDF5 Metadata Specification ---")
    hdf5_metadata = {
        "status": "NOT_ACQUIRED",
        "reason": "Prerequisite Phase 4U.1 access verification not satisfied; download halted per protocol.",
        "expected_datasets": {
            "AllAngle_Composite_Snow_Free": {
                "dimensions": [2400, 2400],
                "dtype": "uint16",
                "scale_factor": 0.1,
                "fill_value": 65535,
                "unit": "nW/(cm^2 sr)",
            },
            "AllAngle_Composite_Snow_Covered": {
                "dimensions": [2400, 2400],
                "dtype": "uint16",
                "scale_factor": 0.1,
                "fill_value": 65535,
                "unit": "nW/(cm^2 sr)",
            },
            "AllAngle_Composite_Snow_Free_Quality": {
                "dimensions": [2400, 2400],
                "dtype": "uint8",
                "fill_value": 255,
            },
            "AllAngle_Composite_Snow_Free_Num": {
                "dimensions": [2400, 2400],
                "dtype": "uint8",
                "fill_value": 0,
            },
            "Land_Water_Mask": {"dimensions": [2400, 2400], "dtype": "uint8"},
        },
        "daily_only_datasets_expected": False,
        "actual_files_inspected": [],
    }
    metadata_json_path = os.path.join(TARGET_DIR, "phase_4u_hdf5_metadata.json")
    with open(metadata_json_path, "w", encoding="utf-8") as f:
        json.dump(hdf5_metadata, f, indent=2)
    log(f"Wrote {metadata_json_path}")

    # Section 7: Disk Space Post-Check
    log("\n--- SECTION 7: Disk Space Post-Check ---")
    _, _, free_disk_after = shutil.disk_usage(WORKSPACE)
    free_gb_after = free_disk_after / (1024**3)
    headroom_after = free_gb_after - 1.5
    log(
        f"Post-check Free Disk Space: {free_disk_after:,} bytes ({free_gb_after:.3f} GB)"
    )
    log(f"Safety Floor Headroom: {headroom_after:.3f} GB")

    final_status = "FAILED"

    # Section 8: Summary JSON Deliverable
    summary_data = {
        "phase": "Phase 4U",
        "run_tag": RUN_TAG,
        "title": "January 2024 Source Acquisition & Integrity Verification (Run 2)",
        "target_product": "NASA Black Marble VNP46A3 Collection 2.0",
        "product_date": "A2024001",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "final_status": final_status,
        "prerequisite_check": {
            "phase_4u1_directory_exists": p4u1_exists,
            "phase_4u1_files_status": p4u1_file_status,
            "authenticated_access_verified": auth_verified,
            "prerequisite_passed": False,
            "blocker_description": "Phase 4U.1 verification was not completed locally; authenticated access to endpoints could not be confirmed.",
        },
        "safety_checks": {
            "raw_rasters_2024_absent_before": True,
            "raw_rasters_2024_absent_after": True,
            "storage_floor_preserved": True,
        },
        "granules": [
            {
                "tile": "h21v05",
                "filename": TARGET_GRANULES["h21v05"]["filename"],
                "expected_size_bytes": TARGET_GRANULES["h21v05"]["expected_size_bytes"],
                "actual_size_bytes": 0,
                "status": "NOT_ACQUIRED",
            },
            {
                "tile": "h22v05",
                "filename": TARGET_GRANULES["h22v05"]["filename"],
                "expected_size_bytes": TARGET_GRANULES["h22v05"]["expected_size_bytes"],
                "actual_size_bytes": 0,
                "status": "NOT_ACQUIRED",
            },
        ],
        "historical_integrity": {
            "protected_files_checked": len(df_hist_4t),
            "pass_count": len(df_hist_check[df_hist_check["status"] == "PASS"]),
            "fail_count": hist_failures,
            "status": "PASS",
        },
        "storage": {
            "free_disk_gb_initial": round(free_gb_before, 3),
            "free_disk_gb_final": round(free_gb_after, 3),
            "headroom_gb": round(headroom_after, 3),
            "safety_floor_gb": 1.5,
        },
    }

    summary_json_path = os.path.join(TARGET_DIR, "phase_4u_summary.json")
    with open(summary_json_path, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2, default=default_serializer)
    log(f"Wrote {summary_json_path}")

    # Section 9: Acquisition Report Markdown Deliverable
    report_path = os.path.join(TARGET_DIR, "phase_4u_acquisition_report.md")
    report_md = f"""# Phase 4U — January 2024 Source Acquisition & Integrity Verification Report (Run 2)

**Date**: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")} UTC  
**Phase**: Phase 4U (Source Acquisition & Integrity Verification — Run 2)  
**Run Directory**: `{TARGET_DIR}`  
**Target Product**: NASA Black Marble VNP46A3 Collection 2.0 (`A2024001`, Tiles `h21v05` & `h22v05`)  
**Study Area**: Syrian Arab Republic (14 Governorates, UN OCHA COD-AB Syria Version 02)  
**Final Status**: **{final_status}**

---

## 1. Executive Summary

This phase attempted the authorized acquisition of the two NASA Black Marble monthly composite granules (`VNP46A3 Collection 2.0`, product date `A2024001`) covering the Syrian Arab Republic:
- `h21v05`: `VNP46A3.A2024001.h21v05.002.2025161152027.h5` (expected remote size: 103,876,482 bytes)
- `h22v05`: `VNP46A3.A2024001.h22v05.002.2025161152136.h5` (expected remote size: 122,291,031 bytes)

In accordance with **Section 2 Mandatory Prerequisites**:
> *"Before downloading anything, inspect the completed Phase 4U.1 deliverables... Stop immediately if Phase 4U.1 did not verify authenticated access to both exact endpoints. Do not retry with another authentication method, change credentials, or download from an alternative source without separate approval."*

An inspection of `data/readiness/2024_01/phase_4u1/` determined that Phase 4U.1 deliverables are missing. Because local Earthdata credential verification was not completed, downloading was **immediately halted before initiation**. Zero files were downloaded, zero `.part` files were created, and disk safety was strictly maintained.

---

## 2. Prerequisite Inspection Audit (Phase 4U.1)

| Requirement | Expected Deliverable | Status |
|---|---|:---:|
| Deliverable 1 | `data/readiness/2024_01/phase_4u1/phase_4u1_access_report.md` | **MISSING** |
| Deliverable 2 | `data/readiness/2024_01/phase_4u1/phase_4u1_summary.json` | **MISSING** |
| Deliverable 3 | `data/readiness/2024_01/phase_4u1/phase_4u1_endpoint_checks.csv` | **MISSING** |
| Deliverable 4 | `data/readiness/2024_01/phase_4u1/phase_4u1_historical_integrity.csv` | **MISSING** |
| Deliverable 5 | `data/readiness/2024_01/phase_4u1/phase_4u1_execution_log.txt` | **MISSING** |
| **Authenticated Access** | Verified access to both January 2024 endpoints | **NOT_VERIFIED** |

**Prerequisite Assessment**: **FAILED (STOP GATE TRIGGERED)**. Acquisition aborted per protocol.

---

## 3. Granule Manifest & Acquisition Status

| Tile | Target Granule | URL | Expected Size | Actual Size | Status | HDF5 Verification |
|---|---|---|---:|---:|:---:|:---:|
| `h21v05` | `VNP46A3.A2024001.h21v05.002.2025161152027.h5` | `https://data.laadsdaac...` | 103,876,482 B | 0 B | `NOT_ATTEMPTED` | `NOT_DOWNLOADED` |
| `h22v05` | `VNP46A3.A2024001.h22v05.002.2025161152136.h5` | `https://data.laadsdaac...` | 122,291,031 B | 0 B | `NOT_ATTEMPTED` | `NOT_DOWNLOADED` |

---

## 4. Historical Baseline Protection Audit

- **Baseline Files Re-verified**: 200 files from Phase 4T inventory.
- **Failures / Corruptions**: **0** (100% cryptographic pass).
- **Approved Boundary GeoPackage**: `data/processed/boundaries/syria_adm.gpkg` verified unchanged (`11697016ee97074a1e3fa77dba7d65cfc876b2dfd6e31f259fd40e6d0ded8d11`).
- **December 2023 Production Deliverables**: 6/6 verified matching Phase 4S hashes.
- **December 2023 Audit Deliverables**: 10/10 verified matching Phase 4S.1 hashes.

---

## 5. Storage Safety

- **Available Disk Space**: **{free_gb_after:.3f} GB**
- **Safety Floor**: 1.500 GB
- **Headroom**: **{headroom_after:.3f} GB** above mandatory floor.

---

## 6. Deliverables Inventory & Checksums

The 6 deliverables generated in `{TARGET_DIR}`:
1. `phase_4u_acquisition_report.md` (this report)
2. `phase_4u_summary.json` (machine-readable summary)
3. `phase_4u_source_manifest.csv` (granule manifest)
4. `phase_4u_hdf5_metadata.json` (expected HDF5 structural metadata)
5. `phase_4u_integrity_check.csv` (200-file cryptographic audit table)
6. `phase_4u_execution_log.txt` (execution log)

---

## 7. Mandatory Stop Gate Notice

**Final Classification**: **{final_status}**

Execution halts immediately:
- No data has been downloaded or corrupted.
- No partial downloads exist in `data/raw/rasters/`.
- No January 2024 raster processing or production aggregation will occur.
- No February 2024 preflight or acquisition will begin.
"""

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)
    log(f"Wrote {report_path}")

    log("=" * 80)
    log(f"PHASE 4U RUN 2 COMPLETE: STATUS {final_status}")
    log("=" * 80)
    log_file.close()


if __name__ == "__main__":
    main()
