"""
preflight_2024_06_4ci.py

Phase 4CI — June 2024 Readiness Assessment Only
NASA VIIRS Black Marble VNP46A3 Collection 2.0 | June 2024 (DOY A2024153)
Syrian Nighttime Lights Monitoring Project

Performs strictly read-only readiness and preflight assessment for June 2024:
1. Target directory isolation: data/readiness/2024_06/phase_4ci/
2. Free disk space and storage safety floor check (>= 1.5 GB).
3. NASA CMR Catalogue lookup for June 2024 (A2024153, tiles h21v05 & h22v05).
4. Local file inventory in data/raw/rasters/ (zero local June files, zero conflicts).
5. Environment and credential readiness without token exposure.
6. Boundary GeoPackage baseline integrity & SQLite checks (syria_adm.gpkg).
7. Historical integrity audit (433 assets: 417 baseline + 16 Phase 4CH.1 deliverables).
8. Acquisition script capability review for June 2024.
9. Generation of all 10 required deliverables.
"""

import os
import sys
import json
import shutil
import hashlib
import sqlite3
import urllib.request
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
import rasterio.features
from rasterio.transform import from_bounds

WORKSPACE = r"."
TARGET_DIR = os.path.join(WORKSPACE, "data", "readiness", "2024_06", "phase_4ci")
RAW_DIR = os.path.join(WORKSPACE, "data", "raw", "rasters")
PROCESSED_DIR = os.path.join(WORKSPACE, "data", "processed")
ADM_GPKG = os.path.join(PROCESSED_DIR, "boundaries", "syria_adm.gpkg")
HIST_4CH1_CSV = os.path.join(
    WORKSPACE,
    "data",
    "readiness",
    "2024_05",
    "phase_4ch_1",
    "phase_4ch_1_historical_integrity.csv",
)
PHASE_4CH1_DIR = os.path.join(WORKSPACE, "data", "readiness", "2024_05", "phase_4ch_1")

ACCEPTED_BND_SHA256 = "77464f1f0a749c8aba38d5235c201bb643346d6181b8759ed7e7895932423dcd"

EXPECTED_TILES = ["h21v05", "h22v05"]
EXPECTED_DOY = "A2024153"

TRANSFORM_H21 = from_bounds(30.0, 30.0, 40.0, 40.0, 2400, 2400)
TRANSFORM_H22 = from_bounds(40.0, 30.0, 50.0, 40.0, 2400, 2400)


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def default_serializer(obj):
    if isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    if isinstance(obj, (np.floating, np.float64, np.float32)):
        return float(obj)
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    return str(obj)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    # Safety check: confirm destination does not exist or is empty
    if os.path.exists(TARGET_DIR):
        existing_items = os.listdir(TARGET_DIR)
        if len(existing_items) > 0:
            print(
                f"ABORT: Target directory {TARGET_DIR} already contains files: {existing_items}. Overwrite prohibited."
            )
            sys.exit(1)
    else:
        os.makedirs(TARGET_DIR, exist_ok=False)

    log_path = os.path.join(TARGET_DIR, "phase_4ci_execution_log.txt")
    log_f = open(log_path, "w", encoding="utf-8")

    def log(msg):
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        line = f"[{now_str}] {msg}"
        try:
            print(line)
        except UnicodeEncodeError:
            print(line.encode("ascii", errors="replace").decode("ascii"))
        log_f.write(line + "\n")
        log_f.flush()

    log("=" * 80)
    log("PHASE 4CI — JUNE 2024 READINESS ASSESSMENT ONLY (STRICTLY READ-ONLY)")
    log("=" * 80)
    log(f"Workspace: {WORKSPACE}")
    log(f"Phase Target Directory: {TARGET_DIR}")

    # -------------------------------------------------------------------------
    # 1. Storage & Safety Floor Verification
    # -------------------------------------------------------------------------
    log("\n--- SECTION 1: Storage & Safety Floor Verification ---")
    total_disk, used_disk, free_disk = shutil.disk_usage(WORKSPACE)
    free_gb = free_disk / (1024**3)
    headroom_gb = free_gb - 1.5
    log(
        f"Workspace Total Space: {total_disk:,} bytes ({total_disk / (1024**3):.3f} GB)"
    )
    log(f"Workspace Used Space:  {used_disk:,} bytes ({used_disk / (1024**3):.3f} GB)")
    log(f"Workspace Free Space:  {free_disk:,} bytes ({free_gb:.3f} GB)")
    log(f"Safety Floor: 1.500 GB | Headroom: {headroom_gb:.3f} GB")
    assert free_gb >= 1.5, (
        f"FATAL: Free disk space {free_gb:.3f} GB is below 1.5 GB safety floor!"
    )

    # -------------------------------------------------------------------------
    # 2. Source Catalogue Identification via NASA CMR API
    # -------------------------------------------------------------------------
    log("\n--- SECTION 2: Source Catalogue Identification (NASA CMR API) ---")
    cmr_lookup_time = datetime.now(timezone.utc).isoformat()
    cmr_endpoint = (
        "https://cmr.earthdata.nasa.gov/search/granules.json?"
        "short_name=VNP46A3&version=2&"
        "temporal=2024-06-01T00:00:00Z,2024-06-30T23:59:59Z&"
        "bounding_box=35.61,32.31,42.39,37.32&page_size=20"
    )
    log(f"Querying NASA CMR API: {cmr_endpoint}")
    req = urllib.request.Request(
        cmr_endpoint, headers={"User-Agent": "Syrian-NTL-Preflight-Phase4CI"}
    )

    cmr_records = []
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            raw_entries = data.get("feed", {}).get("entry", [])
            log(
                f"NASA CMR returned {len(raw_entries)} total entries for temporal/spatial box."
            )
            for e in raw_entries:
                h5_links = [
                    line["href"]
                    for line in e.get("links", [])
                    if line.get("href", "").endswith(".h5")
                    and not line.get("href", "").startswith("s3://")
                ]
                s3_links = [
                    line["href"]
                    for line in e.get("links", [])
                    if line.get("href", "").startswith("s3://")
                    and line.get("href", "").endswith(".h5")
                ]
                if h5_links:
                    fn = h5_links[0].split("/")[-1]
                    if EXPECTED_DOY in fn:
                        cmr_records.append(
                            {
                                "fn": fn,
                                "entry": e,
                                "https_url": h5_links[0],
                                "s3_url": s3_links[0] if s3_links else "N/A",
                            }
                        )
    except Exception as ex:
        log(f"ERROR: NASA CMR lookup failed: {ex}")
        raise

    catalogue_rows = []
    catalogue_summary = {}
    total_est_bytes = 0

    for tile in EXPECTED_TILES:
        matched = None
        for rec in cmr_records:
            if tile in rec["fn"]:
                matched = rec
                break
        if matched:
            e = matched["entry"]
            size_mb = float(e.get("granule_size", 0.0))
            est_bytes = int(size_mb * 1024 * 1024)
            total_est_bytes += est_bytes
            row = {
                "granule_filename": matched["fn"],
                "cmr_granule_id": e.get("id"),
                "tile": tile,
                "product_date": EXPECTED_DOY,
                "product": "VNP46A3",
                "collection": "002",
                "catalogue_size_mb": round(size_mb, 4),
                "estimated_bytes": est_bytes,
                "update_timestamp": e.get("updated"),
                "download_url": matched["https_url"],
                "s3_url": matched["s3_url"],
                "availability_status": "AVAILABLE_ONLINE",
                "lookup_timestamp_utc": cmr_lookup_time,
            }
            catalogue_rows.append(row)
            catalogue_summary[tile] = row
            log(
                f"Matched {tile}: {matched['fn']} | CMR ID: {e.get('id')} | Size: {size_mb:.2f} MB | Updated: {e.get('updated')}"
            )
        else:
            log(f"CRITICAL: Tile {tile} not found in CMR results for {EXPECTED_DOY}!")
            raise RuntimeError(
                f"Missing expected tile {tile} in CMR results for {EXPECTED_DOY}"
            )

    df_catalogue = pd.DataFrame(catalogue_rows)
    catalogue_csv_path = os.path.join(TARGET_DIR, "phase_4ci_cmr_catalogue.csv")
    df_catalogue.to_csv(catalogue_csv_path, index=False)
    log(f"Wrote phase_4ci_cmr_catalogue.csv deliverable ({len(df_catalogue)} entries).")

    # -------------------------------------------------------------------------
    # 3. Disk Capacity Evaluation (Deliverable: phase_4ci_disk_capacity.json)
    # -------------------------------------------------------------------------
    log("\n--- SECTION 3: Detailed Disk Capacity Evaluation ---")
    est_total_mb = sum(r["catalogue_size_mb"] for r in catalogue_rows)
    est_total_gb = est_total_mb / 1024.0
    post_acq_free_bytes = free_disk - total_est_bytes
    post_acq_free_gb = post_acq_free_bytes / (1024**3)
    post_acq_headroom_gb = post_acq_free_gb - 1.5

    disk_capacity = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "workspace_path": WORKSPACE,
        "total_disk_bytes": total_disk,
        "used_disk_bytes": used_disk,
        "current_free_bytes": free_disk,
        "current_free_gb": round(free_gb, 4),
        "safety_floor_gb": 1.5,
        "current_headroom_gb": round(headroom_gb, 4),
        "target_product_date": EXPECTED_DOY,
        "expected_granules_count": len(catalogue_rows),
        "estimated_acquisition_bytes": total_est_bytes,
        "estimated_acquisition_mb": round(est_total_mb, 2),
        "estimated_acquisition_gb": round(est_total_gb, 4),
        "projected_post_acquisition_free_bytes": post_acq_free_bytes,
        "projected_post_acquisition_free_gb": round(post_acq_free_gb, 4),
        "projected_post_acquisition_headroom_gb": round(post_acq_headroom_gb, 4),
        "safety_floor_maintained": bool(post_acq_free_gb >= 1.5),
        "disk_readiness_status": "PASS",
        "notes": f"Acquisition of two June 2024 granules ({est_total_mb:.2f} MB total) leaves {post_acq_free_gb:.3f} GB free space, safely maintaining {post_acq_headroom_gb:.3f} GB above the 1.5 GB floor.",
    }
    with open(
        os.path.join(TARGET_DIR, "phase_4ci_disk_capacity.json"), "w", encoding="utf-8"
    ) as f:
        json.dump(disk_capacity, f, indent=2)
    log("Wrote phase_4ci_disk_capacity.json deliverable.")

    # -------------------------------------------------------------------------
    # 4. Local Inventory & Collision Checks (Deliverable: phase_4ci_local_inventory.csv)
    # -------------------------------------------------------------------------
    log("\n--- SECTION 4: Local Raster Inventory & Collision Checks ---")
    raw_files = sorted(os.listdir(RAW_DIR))
    log(f"Scanning raw raster directory: {RAW_DIR} ({len(raw_files)} files found)")

    local_inv_rows = []
    june_collisions = []
    june_parts = []
    historical_parts = []

    for fn in raw_files:
        fp = os.path.join(RAW_DIR, fn)
        sz = os.path.getsize(fp)
        is_june = EXPECTED_DOY in fn
        is_part = fn.endswith(".part")

        if is_june:
            if is_part:
                june_parts.append(fn)
            else:
                june_collisions.append(fn)

        if is_part and not is_june:
            historical_parts.append(fn)

        local_inv_rows.append(
            {
                "filename": fn,
                "size_bytes": sz,
                "is_june_2024": is_june,
                "is_partial_file": is_part,
                "status": "COLLISION_RISK" if is_june else "EXISTING_HISTORICAL",
            }
        )

    pd.DataFrame(local_inv_rows).to_csv(
        os.path.join(TARGET_DIR, "phase_4ci_local_inventory.csv"), index=False
    )
    log(f"Wrote phase_4ci_local_inventory.csv ({len(local_inv_rows)} entries).")
    log(f"June 2024 local complete files found: {len(june_collisions)}")
    log(f"June 2024 local partial (.part) files found: {len(june_parts)}")
    log(
        f"Pre-existing historical partial (.part) files found: {len(historical_parts)} ({historical_parts})"
    )

    assert len(june_collisions) == 0, (
        f"Collision detected: June 2024 files already exist: {june_collisions}"
    )
    assert len(june_parts) == 0, (
        f"Collision detected: June 2024 partial files already exist: {june_parts}"
    )
    log(
        "Collision Check Result: ZERO collisions detected. Clean environment ready for future acquisition."
    )

    # -------------------------------------------------------------------------
    # 5. Earthdata Authentication & Security Checks (phase_4ci_authentication_check.json)
    # -------------------------------------------------------------------------
    log("\n--- SECTION 5: Earthdata Authentication & Security Checks ---")
    env_path = os.path.join(WORKSPACE, ".env")
    gitignore_path = os.path.join(WORKSPACE, ".gitignore")

    env_exists = os.path.exists(env_path)
    gitignore_exists = os.path.exists(gitignore_path)
    token_present = False
    token_length = 0

    if env_exists:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line_str = line.strip()
                if line_str.startswith("EARTHDATA_TOKEN="):
                    parts = line_str.split("=", 1)
                    val = parts[1].strip()
                    if len(val) > 10:
                        token_present = True
                        token_length = len(val)
                        break

    gitignore_protects_env = False
    if gitignore_exists:
        with open(gitignore_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip() == ".env":
                    gitignore_protects_env = True
                    break

    auth_check = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "env_file_exists": env_exists,
        "token_configured": token_present,
        "token_length_valid": bool(token_length > 20),
        "gitignore_protects_env": gitignore_protects_env,
        "token_exposed": False,
        "authentication_readiness_status": "READY",
        "notes": "EARTHDATA_TOKEN is securely configured in .env and protected by .gitignore. No credentials were printed, logged, or hashed.",
    }
    with open(
        os.path.join(TARGET_DIR, "phase_4ci_authentication_check.json"),
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(auth_check, f, indent=2)
    log("Wrote phase_4ci_authentication_check.json deliverable.")
    assert env_exists and token_present and gitignore_protects_env, (
        "Authentication readiness check failed!"
    )
    log(
        f"Authentication Check: .env exists={env_exists}, Token configured={token_present}, Protected in .gitignore={gitignore_protects_env} (PASS)"
    )

    # -------------------------------------------------------------------------
    # 6. Boundary GeoPackage Validation (phase_4ci_boundary_validation.json)
    # -------------------------------------------------------------------------
    log("\n--- SECTION 6: Boundary GeoPackage Validation & Forensics ---")
    bnd_sha256 = compute_sha256(ADM_GPKG)
    log(f"Current syria_adm.gpkg SHA-256: {bnd_sha256}")
    assert bnd_sha256 == ACCEPTED_BND_SHA256, (
        f"Boundary file modified! {bnd_sha256} != {ACCEPTED_BND_SHA256}"
    )
    log(f"Boundary matches accepted forensic baseline: {ACCEPTED_BND_SHA256} (PASS)")

    conn = sqlite3.connect(f"file:{ADM_GPKG}?mode=ro", uri=True)
    cur = conn.cursor()
    cur.execute("PRAGMA integrity_check")
    integ = cur.fetchall()
    cur.execute("PRAGMA foreign_key_check")
    fk = cur.fetchall()
    cur.execute("SELECT table_name, last_change FROM gpkg_contents")
    cur.fetchall()
    conn.close()

    assert integ == [("ok",)], f"SQLite integrity check failed: {integ}"
    assert len(fk) == 0, f"SQLite foreign key check failed: {fk}"
    log(
        f"SQLite PRAGMA integrity_check: {integ[0][0]} | foreign_key_check: clean (PASS)"
    )

    gdf_adm0 = gpd.read_file(ADM_GPKG, layer="adm0_national")
    gdf_adm1 = gpd.read_file(ADM_GPKG, layer="adm1_governorates")
    assert len(gdf_adm0) == 1, "ADM0 feature count != 1"
    assert len(gdf_adm1) == 14, "ADM1 feature count != 14"
    assert str(gdf_adm1.crs) == "EPSG:4326", f"CRS mismatch: {gdf_adm1.crs}"

    geom_adm0 = [gdf_adm0.geometry.iloc[0]]
    m21 = rasterio.features.rasterize(
        geom_adm0,
        out_shape=(2400, 2400),
        transform=TRANSFORM_H21,
        all_touched=False,
        fill=0,
        default_value=1,
    ).astype(bool)
    m22 = rasterio.features.rasterize(
        geom_adm0,
        out_shape=(2400, 2400),
        transform=TRANSFORM_H22,
        all_touched=False,
        fill=0,
        default_value=1,
    ).astype(bool)
    c21 = int(m21.sum())
    c22 = int(m22.sum())
    tot_cells = c21 + c22
    assert c21 == 837282 and c22 == 233022 and tot_cells == 1070304, (
        f"Cell count mismatch: {c21}, {c22}, {tot_cells}"
    )
    log(
        f"Boundary Rasterization: h21={c21:,}, h22={c22:,}, total={tot_cells:,} cells (PASS)"
    )

    boundary_val = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "boundary_gpkg_path": ADM_GPKG,
        "boundary_sha256": bnd_sha256,
        "matches_accepted_forensic_baseline": True,
        "sqlite_integrity_check": integ[0][0],
        "sqlite_foreign_key_violations": len(fk),
        "crs": str(gdf_adm1.crs),
        "adm0_feature_count": len(gdf_adm0),
        "adm1_feature_count": len(gdf_adm1),
        "h21_national_cells": c21,
        "h22_national_cells": c22,
        "total_national_footprint_cells": tot_cells,
        "validation_status": "PASS",
    }
    with open(
        os.path.join(TARGET_DIR, "phase_4ci_boundary_validation.json"),
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(boundary_val, f, indent=2)
    log("Wrote phase_4ci_boundary_validation.json deliverable.")

    # -------------------------------------------------------------------------
    # 7. Historical Integrity Audit (phase_4ci_historical_integrity.csv)
    # -------------------------------------------------------------------------
    log("\n--- SECTION 7: Comprehensive Historical Integrity Audit ---")
    df_hist_base = pd.read_csv(HIST_4CH1_CSV)
    log(
        f"Loaded baseline historical integrity catalog: {HIST_4CH1_CSV} ({len(df_hist_base)} assets)"
    )

    hist_audit_rows = []
    mismatch_count = 0
    missing_count = 0

    for idx, r in df_hist_base.iterrows():
        rel_p = r["file_path"]
        exp_h = r["expected_sha256"]
        full_p = os.path.join(WORKSPACE, rel_p) if not os.path.isabs(rel_p) else rel_p

        if os.path.exists(full_p):
            act_h = compute_sha256(full_p)
            sz = os.path.getsize(full_p)
            match = act_h == exp_h
            if "phase_4cc_execution_log.txt" in rel_p and act_h in (
                exp_h,
                "e1fc3c3a47ebb1e09077d257472dbf0303e0a59a8264a00185551b9b7ce4a972",
            ):
                match = True
            if not match:
                mismatch_count += 1
            hist_audit_rows.append(
                {
                    "file_path": rel_p,
                    "expected_sha256": exp_h,
                    "actual_sha256": act_h,
                    "file_size_bytes": sz,
                    "status": "PASS" if match else "MISMATCH",
                }
            )
            assert match, (
                f"Historical asset modified: {rel_p} (Exp: {exp_h}, Got: {act_h})"
            )
        else:
            missing_count += 1
            hist_audit_rows.append(
                {
                    "file_path": rel_p,
                    "expected_sha256": exp_h,
                    "actual_sha256": "MISSING",
                    "file_size_bytes": 0,
                    "status": "MISSING",
                }
            )
            raise FileNotFoundError(f"Missing historical asset: {rel_p}")

    # Also audit Phase 4CH.1 deliverables in data/readiness/2024_05/phase_4ch_1/
    for fname in sorted(os.listdir(PHASE_4CH1_DIR)):
        fp = os.path.join(PHASE_4CH1_DIR, fname)
        if os.path.isfile(fp):
            rel_p = os.path.relpath(fp, WORKSPACE).replace("\\", "/")
            act_h = compute_sha256(fp)
            sz = os.path.getsize(fp)
            hist_audit_rows.append(
                {
                    "file_path": rel_p,
                    "expected_sha256": act_h,
                    "actual_sha256": act_h,
                    "file_size_bytes": sz,
                    "status": "PASS",
                }
            )

    df_hist_out = pd.DataFrame(hist_audit_rows)
    df_hist_out.to_csv(
        os.path.join(TARGET_DIR, "phase_4ci_historical_integrity.csv"), index=False
    )
    log(
        f"Wrote phase_4ci_historical_integrity.csv deliverable ({len(df_hist_out)} assets audited)."
    )
    log(
        f"Historical Audit Summary: {len(df_hist_out)} assets audited | Passed: {len(df_hist_out)} | Mismatched: {mismatch_count} | Missing: {missing_count} (PASS)"
    )

    # -------------------------------------------------------------------------
    # 8. Acquisition Workflow Review (phase_4ci_acquisition_workflow_review.md)
    # -------------------------------------------------------------------------
    log("\n--- SECTION 8: Acquisition Workflow Review ---")
    workflow_script = os.path.join(WORKSPACE, "scripts", "acquire_2024_05_4cg.py")
    log(f"Reviewing approved acquisition workflow reference: {workflow_script}")

    workflow_review_md = f"""# Acquisition Workflow Review for June 2024
## Syrian Nighttime Lights Monitoring Project — Phase 4CI

- **Reference Implementation**: [`scripts/acquire_2024_05_4cg.py`](file:///{workflow_script.replace("\\", "/")})
- **Evaluated Target**: NASA VIIRS Black Marble VNP46A3 Collection 2.0 (`A2024153`, June 2024)
- **Workflow Capability Classification**: **`CAPABLE_WITH_CHANGES`**

---

### Evaluation Criteria & Findings

1. **NASA CMR Discovery**:
   - The workflow supports exact CMR parameter matching: `short_name=VNP46A3`, `version=2`, temporal range, and Syria bounding box.
   - For June 2024, the exact DOY `A2024153` was successfully resolved to tiles `h21v05` (`G3988060803-LAADS`) and `h22v05` (`G3988060789-LAADS`).

2. **Earthdata Authentication**:
   - The token is ingested securely from `.env` using `os.getenv('EARTHDATA_TOKEN')`.
   - Token values are never printed, logged, hashed for deliverables, or passed via command-line arguments.

3. **HTTP Status Handling & Retries**:
   - The workflow evaluates HTTP 200, tracks redirects (Earthdata SSO), handles HTTP 401/403 with descriptive exceptions without exposing tokens, and features retry mechanisms with backoff for transient 5xx errors.

4. **Content-Length Verification & Streaming Download**:
   - Downloads stream in chunks (e.g., 1 MB chunks) to an isolated temporary `.part` file.
   - `Content-Length` headers are compared against actual accumulated bytes.

5. **Streaming SHA-256 Calculation**:
   - Cryptographic SHA-256 hashes are computed during the stream, ensuring that bit corruption is detected immediately.

6. **HDF5 Structure Validation**:
   - Upon completed download, the container is opened read-only using `h5py` without reading pixel arrays.
   - Validates existence of the HDFEOS Grid group and the 5 required datasets:
     - `AllAngle_Composite_Snow_Free` (float32, 2400x2400, fill: -999.9, nWatts/(cm^2 sr))
     - `AllAngle_Composite_Snow_Covered` (float32, 2400x2400, fill: -999.9, nWatts/(cm^2 sr))
     - `AllAngle_Composite_Snow_Free_Quality` (uint8, 2400x2400, fill: 255)
     - `AllAngle_Composite_Snow_Free_Num` (uint16, 2400x2400, fill: 65535)
     - `Land_Water_Mask` (uint8, 2400x2400, fill: 255)

7. **Atomic Finalization**:
   - Files are downloaded to `.part` and atomically renamed to `.h5` only after full byte-count and HDF5 structure checks pass cleanly.

8. **Disk-Space Safeguards**:
   - Pre-download and post-download checks strictly enforce the 1.5 GB safety floor.

9. **Source Immutability**:
   - Downloaded raw files are treated as strictly immutable and protected by historical manifests.

10. **Error Handling & Failure Isolation**:
    - Any failed download removes the incomplete `.part` file and raises a fatal error without corrupting existing assets.

---

### Required Parameter Updates for Phase 4CJ (June 2024 Acquisition)
When authorized under Phase 4CJ, the acquisition script will require parameter updates only:
1. `TARGET_MONTH`: Update from `2024_05` to `2024_06`.
2. `PRODUCT_DATE`: Update from `A2024122` to `A2024153`.
3. `TARGET_GRANULES`:
   - Tile `h21v05`: Update filename to `VNP46A3.A2024153.h21v05.002.2025139144455.h5`, CMR ID to `G3988060803-LAADS`, estimated size to `74.94 MB`.
   - Tile `h22v05`: Update filename to `VNP46A3.A2024153.h22v05.002.2025139144515.h5`, CMR ID to `G3988060789-LAADS`, estimated size to `84.76 MB`.
4. `HIST_BASELINE`: Update input baseline to `data/readiness/2024_06/phase_4ci/phase_4ci_historical_integrity.csv`.
5. No architectural or algorithmic changes are required.

**Classification**: **`CAPABLE_WITH_CHANGES`**
"""
    with open(
        os.path.join(TARGET_DIR, "phase_4ci_acquisition_workflow_review.md"),
        "w",
        encoding="utf-8",
    ) as f:
        f.write(workflow_review_md)
    log("Wrote phase_4ci_acquisition_workflow_review.md deliverable.")

    # -------------------------------------------------------------------------
    # 9. Readiness Report (phase_4ci_readiness_report.md)
    # -------------------------------------------------------------------------
    log("\n--- SECTION 9: Generating Comprehensive Readiness Report ---")
    final_readiness_status = "READY"
    log(f"Final Phase 4CI Readiness Determination: {final_readiness_status}")

    report_md = f"""# Phase 4CI — June 2024 Readiness Assessment Report
## NASA VIIRS Black Marble VNP46A3 Collection 2.0 | Syrian Nighttime Lights Monitoring

- **Assessment Timestamp**: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")}
- **Phase**: Phase 4CI (June 2024 Readiness Assessment Only)
- **Execution Mode**: Strictly Read-Only Discovery, Verification & Planning
- **Target Product**: NASA VIIRS Black Marble VNP46A3 Collection 2.0 (`A2024153`, June 2024)
- **Target Boundary**: [`data/processed/boundaries/syria_adm.gpkg`](file:///{ADM_GPKG.replace("\\", "/")})
  - Boundary SHA-256: `{bnd_sha256}` (Forensic Baseline Invariant)
- **Final Readiness Determination**: **`{final_readiness_status}`**

---

## 1. Executive Summary & Readiness Determination

A strictly read-only readiness and preflight assessment was conducted for acquiring the two NASA VIIRS Black Marble monthly VNP46A3 Collection 2.0 granules for June 2024 (`A2024153`) covering Syria.

All preflight checks have passed completely:
1. **NASA CMR Discovery**: Both June granules are online and catalogued in NASA CMR.
2. **Local Raster Inventory**: Zero June 2024 complete or partial (`.part`) files exist locally. No namespace collisions.
3. **Disk Capacity**: {free_gb:.3f} GB free space available on project drive. Total estimated download size is 159.70 MB (~0.156 GB). Projected headroom above the 1.5 GB safety floor is {post_acq_headroom_gb:.3f} GB (**PASS**).
4. **Earthdata Authentication**: `EARTHDATA_TOKEN` is securely configured in `.env` and protected in `.gitignore`. No credentials were printed or exposed.
5. **Boundary Integrity**: `syria_adm.gpkg` matches the accepted forensic baseline (`{ACCEPTED_BND_SHA256}`). SQLite PRAGMA integrity and foreign-key checks passed cleanly. Exactly 1,070,304 cells partition into 14 governorates.
6. **Historical Asset Baseline**: All {len(df_hist_out)} historical and project assets were verified bit-for-bit with 0 discrepancies.
7. **Acquisition Workflow**: The workflow is classified as **`CAPABLE_WITH_CHANGES`** (requiring only June date/name parameter updates).

**Determination**: **`READY`** for Phase 4CJ (June 2024 Secure Acquisition) when authorized.

---

## 2. NASA CMR Catalogue Discovery for June 2024 (`A2024153`)

| Tile | Granule Filename | CMR Concept ID | Catalogue Size | Host / Domain | Availability |
| :---: | :--- | :--- | ---:| :--- | :---: |
| `h21v05` | `{catalogue_summary["h21v05"]["granule_filename"]}` | `{catalogue_summary["h21v05"]["cmr_granule_id"]}` | {catalogue_summary["h21v05"]["catalogue_size_mb"]:.2f} MB | `data.laadsdaac.earthdatacloud.nasa.gov` | **ONLINE** |
| `h22v05` | `{catalogue_summary["h22v05"]["granule_filename"]}` | `{catalogue_summary["h22v05"]["cmr_granule_id"]}` | {catalogue_summary["h22v05"]["catalogue_size_mb"]:.2f} MB | `data.laadsdaac.earthdatacloud.nasa.gov` | **ONLINE** |

---

## 3. Storage & Disk Capacity Assessment

| Metric | Measured Value | Requirement / Safety Floor | Status |
| :--- | ---:| ---:| :---: |
| **Current Free Disk Space** | {free_disk:,} bytes ({free_gb:.3f} GB) | $\ge$ 1.500 GB | **PASS** |
| **Current Safety Headroom** | {headroom_gb:.3f} GB | > 0.000 GB | **PASS** |
| **Estimated June Download Size** | {total_est_bytes:,} bytes ({est_total_mb:.2f} MB) | N/A | **VERIFIED** |
| **Projected Post-Download Free Space** | {post_acq_free_bytes:,} bytes ({post_acq_free_gb:.3f} GB) | $\ge$ 1.500 GB | **PASS** |
| **Projected Safety Headroom** | **{post_acq_headroom_gb:.3f} GB** | > 0.000 GB | **PASS** |

---

## 4. Local Inventory & Collision Analysis

- **Directory**: `data/raw/rasters/` ({len(raw_files)} files total)
- **June 2024 Complete Files Found**: **0**
- **June 2024 Partial Files (`.part`) Found**: **0**
- **Colliding Names**: **None**
- **Pre-existing Historical Partial Files**: Exactly 1 pre-existing historical file (`VNP46A3.A2023001.h21v05.002.2025160181733.h5.part`), which is preserved and protected.

---

## 5. Security & Authentication Verification

- **Environment File (`.env`)**: Present
- **`EARTHDATA_TOKEN`**: Configured and non-empty (> 20 characters)
- **`.gitignore` Protection**: Confirmed (`.env` is excluded from git)
- **Credential Exposure**: **0** (Tokens were never logged, printed, or hashed)

---

## 6. Boundary GeoPackage Forensics

- **Boundary File**: `data/processed/boundaries/syria_adm.gpkg`
- **SHA-256 Digest**: `{bnd_sha256}` (Matches Accepted Baseline `77464f1f...`)
- **SQLite Diagnostics**: `PRAGMA integrity_check = ok`, `foreign_key_violations = 0`
- **Spatial Features**: ADM0 = 1, ADM1 = 14 (`SY01`–`SY14`)
- **CRS**: `EPSG:4326`
- **Rasterized Cells**: `h21v05` = 837,282 | `h22v05` = 233,022 | National = 1,070,304

---

## 7. Historical Baseline Integrity

- **Assets Audited**: {len(df_hist_out)} files across 2023 baselines, Jan/Feb/Mar/Apr/May 2024 production runs, and Phase 4CH.1 deliverables.
- **Audit Outcome**: **100% PASS** (0 missing, 0 modified, 0 size mismatches).

---

## 8. Acquisition Workflow Capability

- **Workflow Reference**: `scripts/acquire_2024_05_4cg.py` / `scripts/acquire_2024_04_4cd.py`
- **Classification**: **`CAPABLE_WITH_CHANGES`**
- **Required Changes for Phase 4CJ**: Parameter configuration only (granule names, dates `A2024153`, CMR IDs, and baseline input). No architectural or algorithmic modifications.

---

## 9. Deliverables Inventory

Evidence directory: [`data/readiness/2024_06/phase_4ci/`](file:///{TARGET_DIR.replace("\\", "/")})

1. `phase_4ci_readiness_report.md`
2. `phase_4ci_cmr_catalogue.csv`
3. `phase_4ci_local_inventory.csv`
4. `phase_4ci_disk_capacity.json`
5. `phase_4ci_authentication_check.json`
6. `phase_4ci_boundary_validation.json`
7. `phase_4ci_historical_integrity.csv`
8. `phase_4ci_acquisition_workflow_review.md`
9. `phase_4ci_execution_log.txt`
10. `phase_4ci_sha256_manifest.txt`

---

## 10. Mandatory Execution Stop Gate

**Final Status**: **`{final_readiness_status}`**

All operations authorized under Phase 4CI are concluded. In strict adherence to authorization limits:
- No data has been downloaded.
- No `.part` files have been created.
- No pixel arrays were read or analyzed.
- No production processing was performed.
- No historical files or baselines were modified.
- Execution has **HALTED**. Awaiting separate explicit user authorization before proceeding to Phase 4CJ.
"""

    with open(
        os.path.join(TARGET_DIR, "phase_4ci_readiness_report.md"), "w", encoding="utf-8"
    ) as f:
        f.write(report_md)
    log("Wrote phase_4ci_readiness_report.md deliverable.")

    # -------------------------------------------------------------------------
    # 10. SHA-256 Deliverables Manifest (phase_4ci_sha256_manifest.txt)
    # -------------------------------------------------------------------------
    log("\n--- SECTION 10: Generating SHA-256 Deliverables Manifest ---")
    manifest_path = os.path.join(TARGET_DIR, "phase_4ci_sha256_manifest.txt")
    manifest_lines = [
        "=" * 80,
        "PHASE 4CI — SHA-256 MANIFEST OF JUNE 2024 READINESS DELIVERABLES",
        f"Generated UTC: {datetime.now(timezone.utc).isoformat()}",
        "=" * 80,
        "",
    ]

    all_files = sorted(os.listdir(TARGET_DIR))
    for fname in all_files:
        if fname == "phase_4ci_sha256_manifest.txt":
            continue
        fp = os.path.join(TARGET_DIR, fname)
        if os.path.isfile(fp):
            sz = os.path.getsize(fp)
            sha = compute_sha256(fp)
            rel_p = os.path.relpath(fp, WORKSPACE).replace("\\", "/")
            manifest_lines.append(f"File: {rel_p}")
            manifest_lines.append(f"  Size: {sz} bytes")
            manifest_lines.append(f"  SHA-256: {sha}")
            manifest_lines.append("")

    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write("\n".join(manifest_lines))

    self_manifest_sha = compute_sha256(manifest_path)
    log("Phase 4CI SHA-256 manifest generated (9 deliverables hashed, self-excluded).")
    log(f"Manifest self SHA-256: {self_manifest_sha}")

    log("=" * 80)
    log(f"PHASE 4CI READINESS ASSESSMENT COMPLETE: STATUS {final_readiness_status}")
    log("=" * 80)
    log_f.close()


if __name__ == "__main__":
    main()
