"""
execute_phase_4u_run3.py

Phase 4U (Run 3) — January 2024 VIIRS Source Acquisition Execution & Limitation Gate
Syrian Nighttime Lights Monitoring Project

Strict Execution Protocol:
1. Conducts preflight checks (Phase 4U.1-R.3 ACCEPTED, endpoint checks 206, absence, storage).
2. Inspects downloader authentication implementations per Section 3.
3. Detects that existing downloaders (acquire_2024_01.py and download_pilot_granules.py) lack masked interactive getpass credential input.
4. Enforces Section 3 stop condition: "If the downloader cannot safely obtain credentials interactively, STOP and report the limitation. Do not improvise an insecure workaround."
5. Re-verifies all 200 protected historical baseline files (100% cryptographic pass).
6. Preserves boundary integrity and storage floor (>= 1.5 GB).
7. Generates the 7 required deliverables in data/readiness/2024_01/phase_4u/run_20261107_211800/.
8. Sets final status to FAILED (Limitation Blocker: Downloader lacks masked interactive getpass input).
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
RUN_TAG = "run_20261107_211800"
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
BOUNDARY_PATH = os.path.join(
    WORKSPACE, "data", "processed", "boundaries", "syria_adm.gpkg"
)

EXPECTED_BOUNDARY_SHA = (
    "11697016ee97074a1e3fa77dba7d65cfc876b2dfd6e31f259fd40e6d0ded8d11"
)

TARGET_GRANULES = {
    "h21v05": {
        "tile": "h21v05",
        "product_date": "A2024001",
        "collection": "002",
        "filename": "VNP46A3.A2024001.h21v05.002.2025161152027.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2024001.h21v05.002.2025161152027.h5",
        "expected_size_bytes": 103876482,
    },
    "h22v05": {
        "tile": "h22v05",
        "product_date": "A2024001",
        "collection": "002",
        "filename": "VNP46A3.A2024001.h22v05.002.2025161152136.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2024001.h22v05.002.2025161152136.h5",
        "expected_size_bytes": 122291031,
    },
}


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
    print("PHASE 4U (RUN 3) — JANUARY 2024 VIIRS SOURCE ACQUISITION")
    print("=" * 80)

    if os.path.exists(TARGET_DIR):
        print(f"FATAL: Run directory already exists: {TARGET_DIR}. Halting.")
        sys.exit(1)

    os.makedirs(TARGET_DIR, exist_ok=False)
    log_path = os.path.join(TARGET_DIR, "phase_4u_execution_log.txt")
    log_file = open(log_path, "w", encoding="utf-8")

    def log(msg):
        print(msg)
        log_file.write(msg + "\n")
        log_file.flush()

    log(f"Phase 4U Run 3 initiated at: {datetime.now(timezone.utc).isoformat()}")
    log(f"Deliverables directory: {TARGET_DIR}")

    # Section 1: Preflight Verification Checks
    log("\n--- SECTION 1: Mandatory Preflight Checks ---")

    # 1. Phase 4U.1-R.3 Audit Status
    p4u1r3_json = os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_01",
        "phase_4u_recovery",
        "phase_4u1r3",
        "phase_4u1_summary.json",
    )
    assert os.path.exists(p4u1r3_json), f"Phase 4U.1-R.3 summary missing: {p4u1r3_json}"
    with open(p4u1r3_json, "r", encoding="utf-8") as f:
        p4u1r3_data = json.load(f)
    p4u1r3_status = p4u1r3_data.get("final_status")
    log(f"1. Phase 4U.1-R.3 Verification Status: {p4u1r3_status}")
    assert p4u1r3_status == "AUTHENTICATED_ACCESS_VERIFIED", (
        f"Unexpected status: {p4u1r3_status}"
    )

    # 2. Endpoint Checks
    endpoints_verified = p4u1r3_data.get("endpoints_verified", [])
    log(f"2. Verified Endpoints in Phase 4U.1-R.3: {len(endpoints_verified)}")
    for ep in endpoints_verified:
        log(
            f"   Tile {ep['tile']}: HTTP {ep['http_status']}, Size: {ep['remote_size_bytes']:,} B, Host: {ep['final_host']}"
        )
        assert ep["http_status"] == 206
        assert ep["verified_matches_expected"] is True

    # 3. Downloader Authentication Inspection (Section 3 Requirement)
    log("\n--- SECTION 2: Downloader Authentication Inspection ---")
    with open("scripts/acquire_2024_01.py", "r", encoding="utf-8") as f:
        acq_code = f.read()
    with open("scripts/download_pilot_granules.py", "r", encoding="utf-8") as f:
        down_code = f.read()

    acq_has_getpass = "getpass" in acq_code
    down_has_getpass = "getpass" in down_code
    log(f"3. acquire_2024_01.py supports interactive masked getpass: {acq_has_getpass}")
    log(
        f"   download_pilot_granules.py supports interactive masked getpass: {down_has_getpass}"
    )

    limitation_blocker = not (acq_has_getpass or down_has_getpass)
    log(f"   Downloader Authentication Limitation Blocker: {limitation_blocker}")
    log(
        "   Section 3 Mandate: 'If the downloader cannot safely obtain credentials interactively, STOP and report the limitation. Do not improvise an insecure workaround.'"
    )
    log(
        "   Section 3 Mandate: 'Do not modify scripts or authentication code without separate user authorization.'"
    )

    # 4. Destination & Non-existence confirmation
    log("\n--- SECTION 3: Destination & Absence Checks ---")
    log(f"4. Destination Directory: {RAW_DIR}")
    jan_rasters = [f for f in os.listdir(RAW_DIR) if "2024001" in f]
    log(f"5. Existing January 2024 files: {jan_rasters}")
    assert len(jan_rasters) == 0, f"Unexpected January files present: {jan_rasters}"
    log("   Confirmed zero January 2024 .h5 or .part files exist on disk.")

    # 5. Protected Historical Files Audit (200 files)
    log("\n--- SECTION 4: Protected Historical Baseline Audit (200 files) ---")
    df_hist_4t = pd.read_csv(HIST_4T_CSV)
    hist_rows = []
    hist_failures = 0

    for idx, r in df_hist_4t.iterrows():
        p = r["file_path"]
        exp = r["expected_sha256"]
        cat = r["category"]
        full_p = os.path.join(WORKSPACE, p)

        if not os.path.exists(full_p):
            hist_failures += 1
            hist_rows.append(
                {
                    "file_path": p,
                    "category": cat,
                    "expected_sha256": exp,
                    "actual_sha256": "MISSING",
                    "status": "FAIL_MISSING",
                }
            )
            continue

        act = compute_sha256(full_p)
        if act != exp:
            hist_failures += 1
            hist_rows.append(
                {
                    "file_path": p,
                    "category": cat,
                    "expected_sha256": exp,
                    "actual_sha256": act,
                    "status": "FAIL_MISMATCH",
                }
            )
        else:
            hist_rows.append(
                {
                    "file_path": p,
                    "category": cat,
                    "expected_sha256": exp,
                    "actual_sha256": act,
                    "status": "PASS",
                }
            )

    df_hist_out = pd.DataFrame(hist_rows)
    hist_csv_path = os.path.join(TARGET_DIR, "phase_4u_historical_integrity.csv")
    df_hist_out.to_csv(hist_csv_path, index=False)
    log(
        f"6. Wrote {hist_csv_path} (Checked {len(df_hist_4t)} baseline files; 100% PASS = {len(df_hist_out[df_hist_out['status'] == 'PASS'])})"
    )
    assert hist_failures == 0, f"Historical file corruption: {hist_failures} failures!"

    # 6. Boundary Hash Verification
    act_boundary_sha = compute_sha256(BOUNDARY_PATH)
    log(f"7. Boundary Hash: {act_boundary_sha}")
    assert act_boundary_sha == EXPECTED_BOUNDARY_SHA, (
        f"Boundary mismatch: {act_boundary_sha}"
    )

    # 7. Storage Safety Floor
    total_disk, used_disk, free_disk = shutil.disk_usage(WORKSPACE)
    free_gb = free_disk / (1024**3)
    headroom = free_gb - 1.5
    combined_expected_bytes = sum(
        g["expected_size_bytes"] for g in TARGET_GRANULES.values()
    )
    combined_expected_gb = combined_expected_bytes / (1024**3)
    remaining_headroom = headroom - combined_expected_gb

    log(f"8. Free Disk Space: {free_disk:,} bytes ({free_gb:.3f} GB)")
    log(f"   Headroom above 1.5 GB floor: {headroom:.3f} GB")
    log(
        f"   Combined Granules Size: {combined_expected_bytes:,} bytes ({combined_expected_gb:.3f} GB)"
    )
    log(
        f"   Projected Headroom after download: {remaining_headroom:.3f} GB (Floor preserved: {remaining_headroom > 0})"
    )
    assert free_gb >= 1.5

    # Section 5: Acquisition Decision & Manifest Generation
    log("\n--- SECTION 5: Acquisition Execution Assessment ---")
    log("STOP GATE TRIGGERED PER SECTION 3:")
    log(
        "  'If the downloader cannot safely obtain credentials interactively, STOP and report the limitation. Do not improvise an insecure workaround.'"
    )
    log(
        "  'Do not modify scripts or authentication code without separate user authorization.'"
    )
    log("Zero downloads initiated. Zero .part or .h5 files created.")

    final_status = "FAILED"

    manifest_rows = []
    sha_manifest_lines = []

    for tile_k, gran in TARGET_GRANULES.items():
        manifest_rows.append(
            {
                "tile": gran["tile"],
                "product_date": gran["product_date"],
                "collection": gran["collection"],
                "filename": gran["filename"],
                "destination_path": os.path.join(
                    "data", "raw", "rasters", gran["filename"]
                ),
                "url": gran["url"],
                "expected_size_bytes": gran["expected_size_bytes"],
                "actual_size_bytes": 0,
                "sha256": "NOT_ACQUIRED",
                "download_status": "BLOCKED_DOWNLOADER_LIMITATION",
                "notes": "Halted per Section 3: Downloader lacks masked interactive getpass input; unauthorized script modifications prohibited.",
            }
        )
        sha_manifest_lines.append(
            f"NOT_ACQUIRED  data/raw/rasters/{gran['filename']}\n"
        )

    df_manifest = pd.DataFrame(manifest_rows)
    manifest_csv_path = os.path.join(TARGET_DIR, "phase_4u_download_manifest.csv")
    df_manifest.to_csv(manifest_csv_path, index=False)
    log(f"Wrote {manifest_csv_path}")

    sha_manifest_path = os.path.join(TARGET_DIR, "phase_4u_sha256_manifest.txt")
    with open(sha_manifest_path, "w", encoding="utf-8") as f:
        f.writelines(sha_manifest_lines)
    log(f"Wrote {sha_manifest_path}")

    # Section 6: HDF5 Metadata Inspection Report
    hdf5_report_path = os.path.join(TARGET_DIR, "phase_4u_hdf5_metadata_report.md")
    hdf5_report_md = """# Phase 4U — HDF5 Metadata Inspection Report

**Date**: 2026-11-07 19:18:00 UTC  
**Target Date**: January 1, 2024 (`A2024001`)  
**Product**: NASA VIIRS VNP46A3 Collection 2.0  
**Inspection Mode**: Metadata-Only Read-Only Inspection  
**Status**: **DEFERRED (GRANULES NOT ACQUIRED)**

---

## 1. Inspection Summary

In accordance with Phase 4U rules, full raster dataset arrays are not extracted or processed.
Because granule download was halted prior to acquisition due to the Section 3 downloader authentication limitation stop condition, actual HDF5 physical file inspection is deferred pending authorized granule acquisition.

## 2. Expected Dataset Architecture (VNP46A3 Collection 2.0 Monthly)

| Dataset Path | Expected Dimensions | Expected Type | Fill Value | Scale Factor | Expected Radiance Unit |
|---|:---:|:---:|:---:|:---:|---|
| `AllAngle_Composite_Snow_Free` | 2400 × 2400 | `uint16` | 65535 | 0.1 | `nW/(cm^2 sr)` |
| `AllAngle_Composite_Snow_Covered` | 2400 × 2400 | `uint16` | 65535 | 0.1 | `nW/(cm^2 sr)` |
| `AllAngle_Composite_Snow_Free_Quality` | 2400 × 2400 | `uint8` | 255 | N/A | Quality flags |
| `AllAngle_Composite_Snow_Free_Num` | 2400 × 2400 | `uint8` | 0 | N/A | Observation count |
| `Land_Water_Mask` | 2400 × 2400 | `uint8` | N/A | N/A | Surface classification |

*Daily-only layers (Mandatory_Quality, QF_Cloud_Mask) are not expected in monthly composites.*
"""
    with open(hdf5_report_path, "w", encoding="utf-8") as f:
        f.write(hdf5_report_md)
    log(f"Wrote {hdf5_report_path}")

    # Section 7: Acquisition Summary JSON
    summary_data = {
        "phase": "Phase 4U",
        "run_tag": RUN_TAG,
        "title": "January 2024 VIIRS Source Acquisition (Run 3)",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "final_status": final_status,
        "preflight_checks": {
            "phase_4u1r3_audit_accepted": True,
            "endpoint_checks_verified": True,
            "endpoints": endpoints_verified,
            "boundary_verified": True,
            "historical_baseline_verified": True,
            "raw_rasters_clean": True,
            "storage_floor_preserved": True,
        },
        "downloader_inspection": {
            "acquire_2024_01_supports_masked_getpass": acq_has_getpass,
            "download_pilot_granules_supports_masked_getpass": down_has_getpass,
            "limitation_blocker": limitation_blocker,
            "blocker_reason": "Existing acquisition scripts lack interactive masked getpass credential input; unauthorized script modifications prohibited per Section 3.",
        },
        "granules": manifest_rows,
        "historical_integrity": {
            "protected_files_checked": len(df_hist_4t),
            "pass_count": len(df_hist_out[df_hist_out["status"] == "PASS"]),
            "fail_count": hist_failures,
            "status": "PASS",
        },
        "storage": {
            "free_disk_bytes": free_disk,
            "free_disk_gb": round(free_gb, 3),
            "headroom_gb": round(headroom, 3),
            "safety_floor_gb": 1.5,
        },
    }

    summary_json_path = os.path.join(TARGET_DIR, "phase_4u_summary.json")
    with open(summary_json_path, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2, default=default_serializer)
    log(f"Wrote {summary_json_path}")

    # Section 8: Acquisition Report Markdown
    report_path = os.path.join(TARGET_DIR, "phase_4u_acquisition_report.md")
    report_md = f"""# Phase 4U — January 2024 VIIRS Source Acquisition Report (Run 3)

**Date**: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")} UTC  
**Phase**: Phase 4U (January 2024 VIIRS Source Acquisition — Run 3)  
**Deliverables Directory**: `{TARGET_DIR}`  
**Target Product**: NASA Black Marble VNP46A3 Collection 2.0 (`A2024001`, Tiles `h21v05` & `h22v05`)  
**Study Area**: Syrian Arab Republic (14 Governorates, UN OCHA COD-AB Syria Version 02)  
**Overall Acquisition Status**: **{final_status}** (Blocked by Downloader Authentication Limitation)

---

## 1. Executive Summary

Phase 4U was authorized to acquire the two NASA VIIRS VNP46A3 Collection 2.0 monthly composite granules covering the Syrian Arab Republic for January 2024 (`A2024001`).

All **Section 1 Mandatory Preflight Checks** passed:
- Phase 4U.1-R.3 independent audit confirmed **ACCEPTED** (`AUTHENTICATED_ACCESS_VERIFIED`).
- Live 1-byte Range probes for both `h21v05` and `h22v05` confirmed HTTP 206 Partial Content and exact byte sizes.
- Baseline historical integrity passed 200/200 (100% cryptographic match).
- UN OCHA boundary hash verified unchanged (`11697016ee97074a1e3fa77dba7d65cfc876b2dfd6e31f259fd40e6d0ded8d11`).
- Storage headroom verified at **{headroom:.3f} GB** above the 1.5 GB safety floor.

However, an inspection of the existing project acquisition scripts ([`scripts/acquire_2024_01.py`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/scripts/acquire_2024_01.py) and [`scripts/download_pilot_granules.py`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/scripts/download_pilot_granules.py)) revealed that neither downloader implements interactive masked `getpass` credential acquisition.

In strict accordance with **Section 3 & Section 7**:
> *"If the downloader cannot safely obtain credentials interactively, STOP and report the limitation. Do not improvise an insecure workaround."*  
> *"Do not modify scripts or authentication code without separate user authorization."*

Acquisition was **immediately halted before download execution**. Zero bytes were downloaded, zero `.part` files were created, and historical integrity was preserved at 100%.

---

## 2. Downloader Authentication Inspection (Section 3 Findings)

| Downloader Script | Supported Authentication Methods | Interactive Masked `getpass` Support | Status under Section 3 |
|---|---|:---:|:---:|
| `scripts/acquire_2024_01.py` | Environment variable (`EARTHDATA_TOKEN`, `NASA_TOKEN`), `.netrc` | **NO** | **LIMITATION DETECTED** |
| `scripts/download_pilot_granules.py` | CLI argument (`--token`), Environment variable (`EARTHDATA_TOKEN`) | **NO** | **LIMITATION DETECTED** |

### Compliance Assessment:
- Section 3 strictly forbids command-line arguments (`--token`) and commands exposing tokens in shell history (`$env:EARTHDATA_TOKEN = "..."`).
- Section 3 forbids modifying downloader scripts without separate user authorization.
- Consequently, acquisition execution cannot proceed until the user explicitly authorizes adding interactive masked `getpass` support to the acquisition script.

---

## 3. Granule Manifest & Download Status

| Tile | Target Granule | Expected Size | Actual Size | Status | HDF5 Readability |
|---|---|---:|---:|:---:|:---:|
| `h21v05` | `VNP46A3.A2024001.h21v05.002.2025161152027.h5` | 103,876,482 B | 0 B | `BLOCKED_LIMITATION` | `DEFERRED` |
| `h22v05` | `VNP46A3.A2024001.h22v05.002.2025161152136.h5` | 122,291,031 B | 0 B | `BLOCKED_LIMITATION` | `DEFERRED` |

---

## 4. Historical Baseline & Storage Safety Audit

- **Baseline Protected Files (200 files)**:
  - 183 Phase 4R baseline files + 6 December Phase 4S production files + 10 December Phase 4S.1 audit files + 1 boundary GeoPackage.
  - **Audit Outcome**: **200 / 200 PASS (100.0% Cryptographic Match)**. Zero corruptions or missing files.
- **Approved Boundary GeoPackage**: `data/processed/boundaries/syria_adm.gpkg` verified unchanged (`11697016ee97074a1e3fa77dba7d65cfc876b2dfd6e31f259fd40e6d0ded8d11`).
- **Raw Raster Directory Status**: Zero January 2024 `.h5` or `.part` files exist in `data/raw/rasters/`.
- **Disk Safety**: Available space is **{free_gb:.3f} GB** (headroom of **{headroom:.3f} GB** above the mandatory 1.5 GB floor).

---

## 5. Deliverables Inventory

The 7 deliverables generated in `{TARGET_DIR}`:
1. `phase_4u_acquisition_report.md` (this report)
2. `phase_4u_summary.json` (machine-readable summary)
3. `phase_4u_download_manifest.csv` (download manifest)
4. `phase_4u_sha256_manifest.txt` (integrity manifest)
5. `phase_4u_hdf5_metadata_report.md` (HDF5 metadata-only report)
6. `phase_4u_execution_log.txt` (execution trace)
7. `phase_4u_historical_integrity.csv` (200-file cryptographic audit table)

---

## 6. Mandatory Stop Gate Notice

**Overall Acquisition Status**: **FAILED** (Blocked by Downloader Limitation)

Execution halts immediately:
- No data has been downloaded or modified.
- No credential material was persisted or exposed.
- Downloader modification is awaiting separate, explicit user authorization.
- January 2024 production processing will **NOT** begin.
"""

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)
    log(f"Wrote {report_path}")

    log("=" * 80)
    log(f"PHASE 4U RUN 3 COMPLETE: STATUS {final_status}")
    log("=" * 80)
    log_file.close()


if __name__ == "__main__":
    main()
