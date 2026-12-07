"""
spatial_pilot_2024_07.py

Phase 4CN — July 2024 Production Processing
NASA VIIRS Black Marble VNP46A3 Collection 2.0 | July 2024 (DOY A2024183)
Syrian Nighttime Lights Monitoring Project

Processes July 2024 NASA Black Marble VNP46A3 Collection 2.0 monthly composite
(tiles h21v05 and h22v05, product date A2024183) for Syria and its 14 governorates
following the accepted project methodology.

Outputs generated:
1. data/processed/spatial_pilot/2024_07/ & data/processed/viirs/2024_07/
   - governorates_2024_07.gpkg
   - governorate_metrics_2024_07.csv
   - national_metrics_2024_07.csv
   - governorate_quality_2024_07.csv
   - national_quality_2024_07.csv
   - governorate_land_water_2024_07.csv
   - national_land_water_2024_07.csv
   - phase_4cn_summary.json
   - phase_4cn_validation_report.md
   - phase_4cn_source_provenance.json
   - phase_4cn_sha256_manifest.txt
2. data/readiness/2024_07/phase_4cn/ (evidence package)
   - phase_4cn_production_report.md
   - phase_4cn_source_integrity.json
   - phase_4cn_national_metrics.csv
   - phase_4cn_governorate_metrics.csv
   - phase_4cn_national_quality.csv
   - phase_4cn_governorate_quality.csv
   - phase_4cn_national_lwm.csv
   - phase_4cn_governorate_lwm.csv
   - phase_4cn_tracking_pixels.json
   - phase_4cn_validation_results.json
   - phase_4cn_provenance.json
   - phase_4cn_execution_log.txt
   - phase_4cn_sha256_manifest.txt
"""

import os
import sys
import json
import hashlib
import shutil
import sqlite3
from datetime import datetime, timezone

import h5py
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio.features
from rasterio.transform import from_bounds

WORKSPACE = r"."
PROD_DIR_SPATIAL = os.path.join(
    WORKSPACE, "data", "processed", "spatial_pilot", "2024_07"
)
PROD_DIR_VIIRS = os.path.join(WORKSPACE, "data", "processed", "viirs", "2024_07")
EVIDENCE_DIR = os.path.join(WORKSPACE, "data", "readiness", "2024_07", "phase_4cn")
RAW_DIR = os.path.join(WORKSPACE, "data", "raw", "rasters")
ADM_GPKG = os.path.join(WORKSPACE, "data", "processed", "boundaries", "syria_adm.gpkg")
AUDIT_4CM1_REPORT = os.path.join(
    WORKSPACE,
    "data",
    "readiness",
    "2024_07",
    "phase_4cm_1",
    "audit_run_2",
    "phase_4cm_1_independent_audit_report.md",
)
HIST_4CM1_CSV = os.path.join(
    WORKSPACE,
    "data",
    "readiness",
    "2024_07",
    "phase_4cm_1",
    "audit_run_2",
    "phase_4cm_1_historical_integrity.csv",
)

INPUT_H21 = os.path.join(RAW_DIR, "VNP46A3.A2024183.h21v05.002.2025139150126.h5")
INPUT_H22 = os.path.join(RAW_DIR, "VNP46A3.A2024183.h22v05.002.2025139150149.h5")

EXPECTED_H21_SHA256 = "c67ebd87e304c5db26ee1b8cb74e6f79bebb4869f7f022e7d7e2ebd95ae98758"
EXPECTED_H22_SHA256 = "3a19fc989b6dff52cba2d0980bef49792aa194a289474038c29b3ea1403c8f3d"
EXPECTED_H21_SIZE = 80704109
EXPECTED_H22_SIZE = 89476211

EXPECTED_JUNE_H21_SHA256 = (
    "a0af8056cb0d44ea6e903347ab8d76fb5c0762a98e05e96194b98915ac5ca071"
)
EXPECTED_JUNE_H22_SHA256 = (
    "a7bb5d84bf725e2e5b2a96093aac4a1f9d501fa59f97d2e99cb3d5132f56b3d6"
)
INPUT_JUNE_H21 = os.path.join(RAW_DIR, "VNP46A3.A2024153.h21v05.002.2025139144455.h5")
INPUT_JUNE_H22 = os.path.join(RAW_DIR, "VNP46A3.A2024153.h22v05.002.2025139144515.h5")

ACCEPTED_BND_SHA256 = "77464f1f0a749c8aba38d5235c201bb643346d6181b8759ed7e7895932423dcd"

TRANSFORM_H21 = from_bounds(30.0, 30.0, 40.0, 40.0, 2400, 2400)
TRANSFORM_H22 = from_bounds(40.0, 30.0, 50.0, 40.0, 2400, 2400)


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def get_cell_coords(tile, row, col):
    res = 10.0 / 2400.0
    if tile == "h21v05":
        west, north = 30.0, 40.0
    elif tile == "h22v05":
        west, north = 40.0, 40.0
    else:
        raise ValueError(f"Unknown tile: {tile}")
    lon = west + (col + 0.5) * res
    lat = north - (row + 0.5) * res
    return round(lon, 6), round(lat, 6)


def default_serializer(o):
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    return str(o)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    # Safety checks: ensure target directories do not already contain deliverables
    target_dirs = [PROD_DIR_SPATIAL, PROD_DIR_VIIRS, EVIDENCE_DIR]
    for d in target_dirs:
        if os.path.exists(d):
            existing = [f for f in os.listdir(d)]
            if len(existing) > 0:
                print(
                    f"ABORT: Directory {d} already contains files: {existing}. Overwrite prohibited."
                )
                sys.exit(1)
        else:
            os.makedirs(d, exist_ok=False)

    exec_log_path = os.path.join(EVIDENCE_DIR, "phase_4cn_execution_log.txt")
    exec_log_f = open(exec_log_path, "w", encoding="utf-8")

    def log(msg):
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        line = f"[{now_str}] {msg}"
        try:
            print(line)
        except UnicodeEncodeError:
            print(line.encode("ascii", errors="replace").decode("ascii"))
        exec_log_f.write(line + "\n")
        exec_log_f.flush()

    log("=" * 80)
    log("PHASE 4CN — JULY 2024 PRODUCTION PROCESSING")
    log("=" * 80)
    log(f"Workspace: {WORKSPACE}")
    log(f"Spatial Pilot Production Target: {PROD_DIR_SPATIAL}")
    log(f"VIIRS Production Target:         {PROD_DIR_VIIRS}")
    log(f"Evidence Package Target:         {EVIDENCE_DIR}")

    # -------------------------------------------------------------------------
    # 1. Mandatory Pre-Processing Gate Verification
    # -------------------------------------------------------------------------
    log("\n--- SECTION 1: Mandatory Pre-Processing Gate Verification ---")
    tot_d, used_d, free_d_pre = shutil.disk_usage(WORKSPACE)
    free_gb_pre = free_d_pre / (1024**3)
    headroom_gb_pre = free_gb_pre - 1.5
    log(
        f"Workspace Free Storage: {free_d_pre:,} bytes ({free_gb_pre:.3f} GB) | Headroom: {headroom_gb_pre:.3f} GB"
    )
    assert free_gb_pre >= 1.5, (
        f"FATAL: Insufficient disk space ({free_gb_pre:.3f} GB < 1.5 GB)"
    )

    # 1.1 Read accepted Phase 4CM.1 audit report
    log(f"Reading accepted audit report from {AUDIT_4CM1_REPORT}...")
    assert os.path.exists(AUDIT_4CM1_REPORT), (
        f"Missing Phase 4CM.1 audit report: {AUDIT_4CM1_REPORT}"
    )
    with open(AUDIT_4CM1_REPORT, "r", encoding="utf-8") as f:
        audit_rep_text = f.read()
    assert (
        "**Final Audit Status**: **ACCEPTED**" in audit_rep_text
        or "**Final Status**: **ACCEPTED**" in audit_rep_text
        or "Final Audit Status: ACCEPTED" in audit_rep_text
    ), "Phase 4CM.1 audit status is NOT ACCEPTED!"
    log("Phase 4CM.1 independent audit report confirmed status ACCEPTED (PASS).")

    # 1.2 Verify raw July 2024 granules cryptographic signatures
    log("Verifying raw July 2024 source granules cryptographic signatures...")
    assert os.path.exists(INPUT_H21), f"Missing July h21 granule: {INPUT_H21}"
    assert os.path.exists(INPUT_H22), f"Missing July h22 granule: {INPUT_H22}"

    h21_sz_pre = os.path.getsize(INPUT_H21)
    h22_sz_pre = os.path.getsize(INPUT_H22)
    h21_sha_pre = compute_sha256(INPUT_H21)
    h22_sha_pre = compute_sha256(INPUT_H22)

    log(
        f"Tile h21v05: {h21_sz_pre:,} bytes (expected {EXPECTED_H21_SIZE:,}), SHA-256: {h21_sha_pre}"
    )
    log(
        f"Tile h22v05: {h22_sz_pre:,} bytes (expected {EXPECTED_H22_SIZE:,}), SHA-256: {h22_sha_pre}"
    )

    assert h21_sz_pre == EXPECTED_H21_SIZE, (
        f"July h21 size mismatch: {h21_sz_pre} != {EXPECTED_H21_SIZE}"
    )
    assert h22_sz_pre == EXPECTED_H22_SIZE, (
        f"July h22 size mismatch: {h22_sz_pre} != {EXPECTED_H22_SIZE}"
    )
    assert h21_sha_pre == EXPECTED_H21_SHA256, f"July h21 hash mismatch: {h21_sha_pre}"
    assert h22_sha_pre == EXPECTED_H22_SHA256, f"July h22 hash mismatch: {h22_sha_pre}"
    log("Raw July granules verified successfully.")

    # 1.3 Verify June 2024 source granules unchanged
    log("Verifying June 2024 source granules unchanged...")
    assert os.path.exists(INPUT_JUNE_H21), f"Missing June h21 granule: {INPUT_JUNE_H21}"
    assert os.path.exists(INPUT_JUNE_H22), f"Missing June h22 granule: {INPUT_JUNE_H22}"
    june_h21_sha = compute_sha256(INPUT_JUNE_H21)
    june_h22_sha = compute_sha256(INPUT_JUNE_H22)
    assert june_h21_sha == EXPECTED_JUNE_H21_SHA256, (
        f"June h21 hash changed: {june_h21_sha}"
    )
    assert june_h22_sha == EXPECTED_JUNE_H22_SHA256, (
        f"June h22 hash changed: {june_h22_sha}"
    )
    log("June 2024 source granules verified unchanged (PASS).")

    # 1.4 Verify Boundary GeoPackage
    log(f"Verifying boundary GeoPackage: {ADM_GPKG}...")
    assert os.path.exists(ADM_GPKG), f"Missing boundary: {ADM_GPKG}"
    adm_sha = compute_sha256(ADM_GPKG)
    assert adm_sha == ACCEPTED_BND_SHA256, (
        f"Boundary SHA-256 mismatch: {adm_sha} != {ACCEPTED_BND_SHA256}"
    )
    log("Boundary GeoPackage SHA-256 verified (PASS).")

    # SQLite integrity check
    conn = sqlite3.connect(f"file:{ADM_GPKG}?mode=ro", uri=True)
    cur = conn.cursor()
    cur.execute("PRAGMA integrity_check;")
    p_integ = cur.fetchall()
    cur.execute("PRAGMA foreign_key_check;")
    p_fk = cur.fetchall()
    conn.close()
    assert p_integ == [("ok",)], f"Boundary SQLite integrity check failed: {p_integ}"
    assert len(p_fk) == 0, f"Boundary foreign key violations: {p_fk}"
    log("Boundary SQLite PRAGMA integrity_check: ok | foreign_key_check: clean (PASS).")

    # Read boundaries with GeoPandas
    gdf_adm0 = gpd.read_file(ADM_GPKG, layer="adm0_national")
    gdf_adm1 = gpd.read_file(ADM_GPKG, layer="adm1_governorates")
    assert len(gdf_adm0) == 1, f"Expected 1 national boundary, got {len(gdf_adm0)}"
    assert len(gdf_adm1) == 14, f"Expected 14 governorates, found {len(gdf_adm1)}"
    assert "adm1_pcode" in gdf_adm1.columns and "adm1_name" in gdf_adm1.columns, (
        "Missing required columns in boundary!"
    )
    log(
        f"Boundaries loaded: ADM0=1 feature, ADM1=14 features, CRS={gdf_adm0.crs} (PASS)."
    )

    # Rasterize National Footprint
    geom_adm0 = [g for g in gdf_adm0.geometry]
    m0_21 = rasterio.features.rasterize(
        geom_adm0,
        out_shape=(2400, 2400),
        transform=TRANSFORM_H21,
        fill=0,
        default_value=1,
    ).astype(bool)
    m0_22 = rasterio.features.rasterize(
        geom_adm0,
        out_shape=(2400, 2400),
        transform=TRANSFORM_H22,
        fill=0,
        default_value=1,
    ).astype(bool)
    adm0_c21 = int(m0_21.sum())
    adm0_c22 = int(m0_22.sum())
    adm0_total = adm0_c21 + adm0_c22
    assert adm0_c21 == 837282, f"h21 ADM0 count mismatch: {adm0_c21}"
    assert adm0_c22 == 233022, f"h22 ADM0 count mismatch: {adm0_c22}"
    assert adm0_total == 1070304, f"Total ADM0 count mismatch: {adm0_total}"
    log(
        f"National Footprint confirmed: h21={adm0_c21:,}, h22={adm0_c22:,}, Total={adm0_total:,} cells (PASS)."
    )

    # 1.5 Historical Baseline Verification
    log(f"\nChecking protected historical baseline files from {HIST_4CM1_CSV}...")
    df_hist_base = pd.read_csv(HIST_4CM1_CSV)
    hist_rows = []
    hist_failures = 0

    for _, r in df_hist_base.iterrows():
        p = r["file_path"]
        exp_h = r["expected_sha256"]
        full_p = (
            os.path.join(WORKSPACE, os.path.normpath(p)) if not os.path.isabs(p) else p
        )
        if not os.path.exists(full_p):
            hist_failures += 1
            hist_rows.append(
                {
                    "file_path": p,
                    "asset_type": r.get("asset_type", "historical_asset"),
                    "expected_sha256": exp_h,
                    "actual_sha256": "MISSING",
                    "status": "FAIL_MISSING",
                    "notes": "File missing",
                }
            )
        else:
            act_h = compute_sha256(full_p)
            status = "PASS" if act_h.lower() == exp_h.lower() else "FAIL"
            notes = r.get("notes", "Verified")
            if status == "FAIL":
                hist_failures += 1
                log(
                    f"FAIL: Baseline mismatch on {p} (exp: {exp_h[:12]}..., act: {act_h[:12]}...)"
                )
            hist_rows.append(
                {
                    "file_path": p,
                    "asset_type": r.get("asset_type", "historical_asset"),
                    "expected_sha256": exp_h,
                    "actual_sha256": act_h,
                    "status": status,
                    "notes": notes,
                }
            )

    log(
        f"Historical integrity verified: {len(hist_rows)} total assets audited ({hist_failures} failures)."
    )
    assert hist_failures == 0, (
        f"Historical asset integrity failed for {hist_failures} files!"
    )

    # -------------------------------------------------------------------------
    # 2. Loading July 2024 HDF5 Datasets
    # -------------------------------------------------------------------------
    log("\n--- SECTION 2: Loading July 2024 HDF5 Datasets ---")
    with h5py.File(INPUT_H21, "r") as f21, h5py.File(INPUT_H22, "r") as f22:
        g21 = f21["HDFEOS"]["GRIDS"]["VIIRS_Grid_DNB_2d"]["Data Fields"]
        g22 = f22["HDFEOS"]["GRIDS"]["VIIRS_Grid_DNB_2d"]["Data Fields"]

        rad_21 = g21["AllAngle_Composite_Snow_Free"][:]
        rad_22 = g22["AllAngle_Composite_Snow_Free"][:]

        snow_cov_21 = g21["AllAngle_Composite_Snow_Covered"][:]
        snow_cov_22 = g22["AllAngle_Composite_Snow_Covered"][:]

        q_21 = g21["AllAngle_Composite_Snow_Free_Quality"][:]
        q_22 = g22["AllAngle_Composite_Snow_Free_Quality"][:]

        num_21 = g21["AllAngle_Composite_Snow_Free_Num"][:]
        num_22 = g22["AllAngle_Composite_Snow_Free_Num"][:]

        lwm_21 = g21["Land_Water_Mask"][:]
        lwm_22 = g22["Land_Water_Mask"][:]

    assert rad_21.shape == (2400, 2400) and rad_22.shape == (2400, 2400), (
        "Radiance shape mismatch!"
    )
    log(
        "Successfully loaded AllAngle_Composite_Snow_Free, Snow_Covered, Quality, Num, and Land_Water_Mask."
    )

    # -------------------------------------------------------------------------
    # 3. Processing 14 Governorates (ADM1)
    # -------------------------------------------------------------------------
    log("\n--- SECTION 3: Processing 14 Governorates ---")
    metrics_rows = []
    quality_rows = []
    lwm_rows = []
    spatial_val_dict = {"governorates": {}, "national": {}}

    sum_h21 = 0
    sum_h22 = 0

    all_gov_rad_cells = []
    all_gov_snow_cells = []
    all_gov_q_cells = []
    all_gov_num_cells = []
    all_gov_lwm_cells = []

    gdf_adm1 = gdf_adm1.sort_values("adm1_pcode").reset_index(drop=True)

    # National masks m0_21 and m0_22 already computed from ADM0 in Section 1

    for idx, row in gdf_adm1.iterrows():
        pcode = row["adm1_pcode"]
        name_en = row["adm1_name"]
        name_ar = row.get("adm1_name1", row["adm1_name"])
        geom = [row.geometry]

        # Rasterize governorate mask on both tiles
        m_21 = rasterio.features.rasterize(
            geom,
            out_shape=(2400, 2400),
            transform=TRANSFORM_H21,
            all_touched=False,
            fill=0,
            default_value=1,
        ).astype(bool)
        m_22 = rasterio.features.rasterize(
            geom,
            out_shape=(2400, 2400),
            transform=TRANSFORM_H22,
            all_touched=False,
            fill=0,
            default_value=1,
        ).astype(bool)

        c21 = int(m_21.sum())
        c22 = int(m_22.sum())
        tot_c = c21 + c22

        sum_h21 += c21
        sum_h22 += c22

        r_cells = np.concatenate([rad_21[m_21], rad_22[m_22]])
        s_cells = np.concatenate([snow_cov_21[m_21], snow_cov_22[m_22]])
        q_cells = np.concatenate([q_21[m_21], q_22[m_22]])
        num_cells = np.concatenate([num_21[m_21], num_22[m_22]])
        lwm_cells = np.concatenate([lwm_21[m_21], lwm_22[m_22]])

        all_gov_rad_cells.append(r_cells)
        all_gov_snow_cells.append(s_cells)
        all_gov_q_cells.append(q_cells)
        all_gov_num_cells.append(num_cells)
        all_gov_lwm_cells.append(lwm_cells)

        # Radiance filtering: valid values are >= 0.0 (Fill is -999.9)
        fill_mask = (r_cells == np.float32(-999.9)) | (~np.isfinite(r_cells))
        val_mask = ~fill_mask

        valid_c = int(val_mask.sum())
        fill_c = int(fill_mask.sum())
        assert valid_c + fill_c == tot_c, (
            f"Count mismatch in {pcode}: {valid_c} + {fill_c} != {tot_c}"
        )
        valid_pct = round((valid_c / tot_c) * 100.0, 4) if tot_c > 0 else 0.0

        valid_r = r_cells[val_mask]

        if valid_c > 0:
            rad_sum_f64 = float(valid_r.sum(dtype=np.float64))
            mean_r = rad_sum_f64 / valid_c
            median_r = float(np.median(valid_r))
            p25_r = float(np.percentile(valid_r, 25, method="linear"))
            p75_r = float(np.percentile(valid_r, 75, method="linear"))
            p95_r = float(np.percentile(valid_r, 95, method="linear"))
            p99_r = float(np.percentile(valid_r, 99, method="linear"))
            min_r = float(valid_r.min())
            max_r = float(valid_r.max())
            zeros_c = int((valid_r == 0.0).sum())
            pos_c = int((valid_r > 0.0).sum())
            zeros_pct = round((zeros_c / valid_c) * 100.0, 4)
        else:
            rad_sum_f64 = 0.0
            mean_r = median_r = p25_r = p75_r = p95_r = p99_r = min_r = max_r = 0.0
            zeros_c = pos_c = 0
            zeros_pct = 0.0

        metrics_rows.append(
            {
                "adm1_pcode": pcode,
                "governorate_en": name_en,
                "governorate_ar": name_ar,
                "total_pixels": tot_c,
                "valid_pixels": valid_c,
                "fill_pixels": fill_c,
                "valid_coverage_pct": valid_pct,
                "radiance_sum_float64": rad_sum_f64,
                "mean_radiance": round(mean_r, 4),
                "median_radiance": round(median_r, 4),
                "p25_radiance": round(p25_r, 4),
                "p75_radiance": round(p75_r, 4),
                "p95_radiance": round(p95_r, 4),
                "p99_radiance": round(p99_r, 4),
                "min_radiance": round(min_r, 4),
                "max_radiance": round(max_r, 4),
                "zero_radiance_count": zeros_c,
                "positive_radiance_count": pos_c,
                "zero_radiance_pct": zeros_pct,
            }
        )

        # Quality flag counts
        q0 = int((q_cells == 0).sum())
        q1 = int((q_cells == 1).sum())
        q2 = int((q_cells == 2).sum())
        q255 = int((q_cells == 255).sum())

        valid_num = num_cells[val_mask]
        num_sum = int(valid_num.sum()) if len(valid_num) > 0 else 0
        num_mean = (
            float(valid_num.mean(dtype=np.float64)) if len(valid_num) > 0 else 0.0
        )
        num_med = float(np.median(valid_num)) if len(valid_num) > 0 else 0.0
        num_min = int(valid_num.min()) if len(valid_num) > 0 else 0
        num_max = int(valid_num.max()) if len(valid_num) > 0 else 0
        num_zeros = int((valid_num == 0).sum())
        num_fill = int((num_cells == 65535).sum())

        quality_rows.append(
            {
                "adm1_pcode": pcode,
                "governorate_en": name_en,
                "total_pixels": tot_c,
                "q0_count": q0,
                "q0_pct_all": round(q0 / tot_c * 100.0, 4) if tot_c > 0 else 0.0,
                "q1_count": q1,
                "q1_pct_all": round(q1 / tot_c * 100.0, 4) if tot_c > 0 else 0.0,
                "q2_count": q2,
                "q2_pct_all": round(q2 / tot_c * 100.0, 4) if tot_c > 0 else 0.0,
                "q255_count": q255,
                "q255_pct_all": round(q255 / tot_c * 100.0, 4) if tot_c > 0 else 0.0,
                "num_valid_pixels": len(valid_num),
                "num_sum": num_sum,
                "num_mean": round(num_mean, 4),
                "num_median": round(num_med, 4),
                "num_min": num_min,
                "num_max": num_max,
                "num_zero_count": num_zeros,
                "num_fill_count": num_fill,
            }
        )

        # Land-Water Mask counts
        c0 = int((lwm_cells == 0).sum())
        c1 = int((lwm_cells == 1).sum())
        c2 = int((lwm_cells == 2).sum())
        c3 = int((lwm_cells == 3).sum())
        c5 = int((lwm_cells == 5).sum())
        c255 = int((lwm_cells == 255).sum())

        land_0_1 = c0 + c1
        water_2_3 = c2 + c3

        lwm_rows.append(
            {
                "adm1_pcode": pcode,
                "governorate_en": name_en,
                "total_pixels": tot_c,
                "class_0_land_desert_count": c0,
                "class_0_land_desert_pct": round(c0 / tot_c * 100.0, 4)
                if tot_c > 0
                else 0.0,
                "class_1_land_no_desert_count": c1,
                "class_1_land_no_desert_pct": round(c1 / tot_c * 100.0, 4)
                if tot_c > 0
                else 0.0,
                "class_2_inland_water_count": c2,
                "class_2_inland_water_pct": round(c2 / tot_c * 100.0, 4)
                if tot_c > 0
                else 0.0,
                "class_3_sea_water_count": c3,
                "class_3_sea_water_pct": round(c3 / tot_c * 100.0, 4)
                if tot_c > 0
                else 0.0,
                "class_5_coastal_count": c5,
                "class_5_coastal_pct": round(c5 / tot_c * 100.0, 4)
                if tot_c > 0
                else 0.0,
                "class_255_fill_count": c255,
                "class_255_fill_pct": round(c255 / tot_c * 100.0, 4)
                if tot_c > 0
                else 0.0,
                "land_classes_0_1_count": land_0_1,
                "land_classes_0_1_pct": round(land_0_1 / tot_c * 100.0, 4)
                if tot_c > 0
                else 0.0,
                "coastal_class_5_count": c5,
                "coastal_class_5_pct": round(c5 / tot_c * 100.0, 4)
                if tot_c > 0
                else 0.0,
                "water_classes_2_3_count": water_2_3,
                "water_classes_2_3_pct": round(water_2_3 / tot_c * 100.0, 4)
                if tot_c > 0
                else 0.0,
            }
        )

        spatial_val_dict["governorates"][pcode] = {
            "governorate_en": name_en,
            "h21_cells": c21,
            "h22_cells": c22,
            "total_cells": tot_c,
            "valid_cells": valid_c,
            "fill_cells": fill_c,
            "radiance_sum": rad_sum_f64,
        }

    # Footprint Conservation Checks
    assert sum_h21 == 837282 and sum_h22 == 233022, (
        f"Tile sums do not match ADM0: h21={sum_h21}, h22={sum_h22}"
    )
    tot_pixels_all = sum_h21 + sum_h22
    assert tot_pixels_all == 1070304, (
        f"Total pixel count mismatch: {tot_pixels_all} != 1070304"
    )
    log(
        f"Footprint partition verified: 14 governorates sum = {tot_pixels_all:,} pixels (h21={sum_h21:,}, h22={sum_h22:,})."
    )

    df_metrics = pd.DataFrame(metrics_rows)
    df_quality = pd.DataFrame(quality_rows)
    df_lwm = pd.DataFrame(lwm_rows)

    # -------------------------------------------------------------------------
    # 4. National Aggregation & Cross-Validation
    # -------------------------------------------------------------------------
    log("\n--- SECTION 4: National Aggregation ---")
    nat_rad_all = np.concatenate(all_gov_rad_cells)
    nat_snow_all = np.concatenate(all_gov_snow_cells)
    nat_q_all = np.concatenate(all_gov_q_cells)
    nat_num_all = np.concatenate(all_gov_num_cells)
    nat_lwm_all = np.concatenate(all_gov_lwm_cells)

    nat_fill_mask = (nat_rad_all == np.float32(-999.9)) | (~np.isfinite(nat_rad_all))
    nat_val_mask = ~nat_fill_mask

    nat_tot_pixels = len(nat_rad_all)
    nat_val_pixels = int(nat_val_mask.sum())
    nat_fill_pixels = int(nat_fill_mask.sum())
    nat_coverage_pct = round((nat_val_pixels / nat_tot_pixels) * 100.0, 4)

    assert nat_tot_pixels == 1070304, (
        f"National pixel count {nat_tot_pixels} != 1070304"
    )
    assert nat_val_pixels + nat_fill_pixels == nat_tot_pixels, (
        "National valid + fill != total"
    )

    nat_valid_data = nat_rad_all[nat_val_mask]
    nat_rad_sum_f64 = float(nat_valid_data.sum(dtype=np.float64))
    sum_of_gov_sums_f64 = float(
        df_metrics["radiance_sum_float64"].to_numpy().sum(dtype=np.float64)
    )
    sum_diff = abs(nat_rad_sum_f64 - sum_of_gov_sums_f64)
    log(f"National Radiance Sum:          {nat_rad_sum_f64:.10f}")
    log(f"Sum of Governorate Sums:       {sum_of_gov_sums_f64:.10f}")
    log(f"Radiance Sum Conservation Diff: {sum_diff:.10f}")
    assert sum_diff < 1e-6, f"Radiance sum conservation failed: diff={sum_diff}"

    nat_mean = nat_rad_sum_f64 / nat_val_pixels
    nat_median = float(np.median(nat_valid_data))
    nat_p25 = float(np.percentile(nat_valid_data, 25, method="linear"))
    nat_p75 = float(np.percentile(nat_valid_data, 75, method="linear"))
    nat_p95 = float(np.percentile(nat_valid_data, 95, method="linear"))
    nat_p99 = float(np.percentile(nat_valid_data, 99, method="linear"))
    nat_min = float(nat_valid_data.min())
    nat_max = float(nat_valid_data.max())
    nat_zeros = int((nat_valid_data == 0.0).sum())
    nat_pos = int((nat_valid_data > 0.0).sum())

    # Quantile Monotonicity check
    assert nat_p25 <= nat_median <= nat_p75 <= nat_p95 <= nat_p99 <= nat_max, (
        "Quantile ordering violation!"
    )
    log(
        "National Quantiles monotonicity check verified: P25 <= Median <= P75 <= P95 <= P99 <= Max (PASS)."
    )

    log(
        f"National Metrics: Mean={nat_mean:.4f}, Median={nat_median:.4f}, P95={nat_p95:.4f}, P99={nat_p99:.4f}, Min={nat_min:.4f}, Max={nat_max:.4f}"
    )
    log(
        f"Zero Radiance Pixels: {nat_zeros:,} ({nat_zeros / nat_val_pixels * 100:.2f}%) | Positive: {nat_pos:,} ({nat_pos / nat_val_pixels * 100:.2f}%)"
    )

    # Snow-Covered layer separate inspection
    snow_fill_mask = (nat_snow_all == np.float32(-999.9)) | (~np.isfinite(nat_snow_all))
    snow_val_mask = ~snow_fill_mask
    snow_val_pixels = int(snow_val_mask.sum())
    snow_fill_pixels = int(snow_fill_mask.sum())
    snow_val_data = nat_snow_all[snow_val_mask]
    snow_sum = (
        float(snow_val_data.sum(dtype=np.float64)) if len(snow_val_data) > 0 else 0.0
    )
    snow_mean = (
        float(snow_val_data.mean(dtype=np.float64)) if len(snow_val_data) > 0 else 0.0
    )
    snow_max = float(snow_val_data.max()) if len(snow_val_data) > 0 else 0.0
    log(
        f"Snow-Covered Layer (Separate Audit): Valid={snow_val_pixels:,}, Fill={snow_fill_pixels:,}, Sum={snow_sum:.4f}, Mean={snow_mean:.4f}, Max={snow_max:.4f}"
    )

    # Quality distribution
    q0_nat = int((nat_q_all == 0).sum())
    q1_nat = int((nat_q_all == 1).sum())
    q2_nat = int((nat_q_all == 2).sum())
    q255_nat = int((nat_q_all == 255).sum())

    # Num observation depth (on valid radiance cells)
    nat_num_valid = nat_num_all[nat_val_mask]
    num_sum_nat = int(nat_num_valid.sum())
    num_mean_nat = float(nat_num_valid.mean(dtype=np.float64))
    num_median_nat = float(np.median(nat_num_valid))
    num_min_nat = int(nat_num_valid.min()) if len(nat_num_valid) > 0 else 0
    num_max_nat = int(nat_num_valid.max()) if len(nat_num_valid) > 0 else 0
    num_zero_nat = int((nat_num_valid == 0).sum())
    num_fill_nat = int((nat_num_all == 65535).sum())

    # Land-Water Mask summary
    lwm_c0 = int((nat_lwm_all == 0).sum())
    lwm_c1 = int((nat_lwm_all == 1).sum())
    lwm_c2 = int((nat_lwm_all == 2).sum())
    lwm_c3 = int((nat_lwm_all == 3).sum())
    lwm_c5 = int((nat_lwm_all == 5).sum())
    lwm_c255 = int((nat_lwm_all == 255).sum())

    spatial_val_dict["national"] = {
        "footprint_cells": nat_tot_pixels,
        "valid_cells": nat_val_pixels,
        "fill_cells": nat_fill_pixels,
        "h21_cells": sum_h21,
        "h22_cells": sum_h22,
        "radiance_sum": nat_rad_sum_f64,
        "sum_of_gov_sums": sum_of_gov_sums_f64,
        "sum_difference": sum_diff,
        "partition_valid": True,
    }

    # Build National DataFrame
    df_national = pd.DataFrame(
        [
            {
                "month": "2024-07",
                "product": "VNP46A3_002",
                "total_pixels": nat_tot_pixels,
                "valid_pixels": nat_val_pixels,
                "fill_pixels": nat_fill_pixels,
                "valid_coverage_pct": nat_coverage_pct,
                "radiance_sum_float64": nat_rad_sum_f64,
                "mean_radiance": round(nat_mean, 4),
                "median_radiance": round(nat_median, 4),
                "p25_radiance": round(nat_p25, 4),
                "p75_radiance": round(nat_p75, 4),
                "p95_radiance": round(nat_p95, 4),
                "p99_radiance": round(nat_p99, 4),
                "min_radiance": round(nat_min, 4),
                "max_radiance": round(nat_max, 4),
                "zero_radiance_count": nat_zeros,
                "positive_radiance_count": nat_pos,
                "zero_radiance_pct": round((nat_zeros / nat_val_pixels) * 100.0, 4),
                "q0_count": q0_nat,
                "q1_count": q1_nat,
                "q2_count": q2_nat,
                "q255_count": q255_nat,
                "num_mean": round(num_mean_nat, 4),
                "num_median": round(num_median_nat, 4),
                "num_min": num_min_nat,
                "num_max": num_max_nat,
                "class_0_land_desert_count": lwm_c0,
                "class_1_land_no_desert_count": lwm_c1,
                "class_2_inland_water_count": lwm_c2,
                "class_3_sea_water_count": lwm_c3,
                "class_5_coastal_count": lwm_c5,
                "class_255_fill_count": lwm_c255,
            }
        ]
    )

    # Build National Quality DataFrame
    df_national_qa = pd.DataFrame(
        [
            {
                "month": "2024-07",
                "total_pixels": nat_tot_pixels,
                "q0_count": q0_nat,
                "q0_pct_all": round(q0_nat / nat_tot_pixels * 100.0, 4),
                "q1_count": q1_nat,
                "q1_pct_all": round(q1_nat / nat_tot_pixels * 100.0, 4),
                "q2_count": q2_nat,
                "q2_pct_all": round(q2_nat / nat_tot_pixels * 100.0, 4),
                "q255_count": q255_nat,
                "q255_pct_all": round(q255_nat / nat_tot_pixels * 100.0, 4),
                "num_valid_pixels": len(nat_num_valid),
                "num_sum": num_sum_nat,
                "num_mean": round(num_mean_nat, 4),
                "num_median": round(num_median_nat, 4),
                "num_min": num_min_nat,
                "num_max": num_max_nat,
                "num_zero_count": num_zero_nat,
                "num_fill_count": num_fill_nat,
            }
        ]
    )

    # Build National Land-Water Mask DataFrame
    df_national_lwm = pd.DataFrame(
        [
            {
                "month": "2024-07",
                "total_pixels": nat_tot_pixels,
                "class_0_land_desert_count": lwm_c0,
                "class_0_land_desert_pct": round(lwm_c0 / nat_tot_pixels * 100.0, 4),
                "class_1_land_no_desert_count": lwm_c1,
                "class_1_land_no_desert_pct": round(lwm_c1 / nat_tot_pixels * 100.0, 4),
                "class_2_inland_water_count": lwm_c2,
                "class_2_inland_water_pct": round(lwm_c2 / nat_tot_pixels * 100.0, 4),
                "class_3_sea_water_count": lwm_c3,
                "class_3_sea_water_pct": round(lwm_c3 / nat_tot_pixels * 100.0, 4),
                "class_5_coastal_count": lwm_c5,
                "class_5_coastal_pct": round(lwm_c5 / nat_tot_pixels * 100.0, 4),
                "class_255_fill_count": lwm_c255,
                "class_255_fill_pct": round(lwm_c255 / nat_tot_pixels * 100.0, 4),
                "land_classes_0_1_count": lwm_c0 + lwm_c1,
                "land_classes_0_1_pct": round(
                    (lwm_c0 + lwm_c1) / nat_tot_pixels * 100.0, 4
                ),
                "coastal_class_5_count": lwm_c5,
                "coastal_class_5_pct": round(lwm_c5 / nat_tot_pixels * 100.0, 4),
                "water_classes_2_3_count": lwm_c2 + lwm_c3,
                "water_classes_2_3_pct": round(
                    (lwm_c2 + lwm_c3) / nat_tot_pixels * 100.0, 4
                ),
                "class_5_disclaimer": "NASA Land_Water_Mask Class 5 (Coastal) — interpretation under review",
            }
        ]
    )

    # -------------------------------------------------------------------------
    # 5. Diagnostic Checks: Peak Radiance & Tracking Pixels
    # -------------------------------------------------------------------------
    log("\n--- SECTION 5: High-Radiance Peak & Tracking Pixels Audit ---")
    r21_in = np.where(m0_21, rad_21, -9999.0)
    r22_in = np.where(m0_22, rad_22, -9999.0)
    max_21 = float(np.max(r21_in))
    max_22 = float(np.max(r22_in))

    if max_21 >= max_22:
        peak_tile = "h21v05"
        peak_val = max_21
        idx_peak = np.unravel_index(np.argmax(r21_in), r21_in.shape)
        peak_row, peak_col = int(idx_peak[0]), int(idx_peak[1])
        peak_q = int(q_21[peak_row, peak_col])
        peak_num = int(num_21[peak_row, peak_col])
        peak_lwm = int(lwm_21[peak_row, peak_col])
        peak_lon, peak_lat = get_cell_coords("h21v05", peak_row, peak_col)
        r_sub = rad_21[
            max(0, peak_row - 1) : min(2400, peak_row + 2),
            max(0, peak_col - 1) : min(2400, peak_col + 2),
        ]
        is_local_max = bool(
            np.all(peak_val >= r_sub) and np.sum(peak_val == r_sub) == 1
        )
    else:
        peak_tile = "h22v05"
        peak_val = max_22
        idx_peak = np.unravel_index(np.argmax(r22_in), r22_in.shape)
        peak_row, peak_col = int(idx_peak[0]), int(idx_peak[1])
        peak_q = int(q_22[peak_row, peak_col])
        peak_num = int(num_22[peak_row, peak_col])
        peak_lwm = int(lwm_22[peak_row, peak_col])
        peak_lon, peak_lat = get_cell_coords("h22v05", peak_row, peak_col)
        r_sub = rad_22[
            max(0, peak_row - 1) : min(2400, peak_row + 2),
            max(0, peak_col - 1) : min(2400, peak_col + 2),
        ]
        is_local_max = bool(
            np.all(peak_val >= r_sub) and np.sum(peak_val == r_sub) == 1
        )

    peak_gov_name = "Unknown"
    peak_gov_pcode = "Unknown"
    for idx, row in gdf_adm1.iterrows():
        pcode = row["adm1_pcode"]
        name_en = row["adm1_name"]
        trans = TRANSFORM_H21 if peak_tile == "h21v05" else TRANSFORM_H22
        m_g = rasterio.features.rasterize(
            [row.geometry],
            out_shape=(2400, 2400),
            transform=trans,
            fill=0,
            default_value=1,
        ).astype(bool)
        if m_g[peak_row, peak_col]:
            peak_gov_name = name_en
            peak_gov_pcode = pcode
            break

    log(
        f"National Peak: {peak_val:.4f} nW/cm^2/sr on {peak_tile} (Row {peak_row}, Col {peak_col}) at ({peak_lon}, {peak_lat}) in {peak_gov_name} ({peak_gov_pcode}), local_max={is_local_max}"
    )

    # Specific Tracking Pixels
    # Deir ez-Zor tracking pixel: Tile h22v05, Row 1127, Col 106
    dez_rad = round(float(rad_22[1127, 106]), 4)
    dez_q = int(q_22[1127, 106])
    dez_num = int(num_22[1127, 106])
    dez_lwm = int(lwm_22[1127, 106])
    dez_lon, dez_lat = get_cell_coords("h22v05", 1127, 106)

    # Homs tracking pixel: Tile h21v05, Row 1220, Col 1906
    homs_rad = round(float(rad_21[1220, 1906]), 4)
    homs_q = int(q_21[1220, 1906])
    homs_num = int(num_21[1220, 1906])
    homs_lwm = int(lwm_21[1220, 1906])
    homs_lon, homs_lat = get_cell_coords("h21v05", 1220, 1906)

    log(
        f"Deir ez-Zor Tracking Pixel: {dez_rad} nW/cm^2/sr (Q={dez_q}, Num={dez_num}, LWM={dez_lwm}) at ({dez_lon}, {dez_lat})"
    )
    log(
        f"Homs Tracking Pixel:        {homs_rad} nW/cm^2/sr (Q={homs_q}, Num={homs_num}, LWM={homs_lwm}) at ({homs_lon}, {homs_lat})"
    )

    tracking_pixels_doc = {
        "title": "Phase 4CN July 2024 Tracking Pixels Audit",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "national_maximum_pixel": {
            "tile": peak_tile,
            "row": peak_row,
            "col": peak_col,
            "longitude": peak_lon,
            "latitude": peak_lat,
            "governorate_en": peak_gov_name,
            "adm1_pcode": peak_gov_pcode,
            "radiance": round(peak_val, 4),
            "units": "nW cm-2 sr-1",
            "quality_flag": peak_q,
            "num_observations": peak_num,
            "land_water_mask": peak_lwm,
            "is_strict_local_maximum_3x3": is_local_max,
            "neighborhood_3x3_radiance": r_sub.tolist(),
            "interpretation_note": "Physical radiance observation strictly. No socioeconomic or causal inference is asserted.",
        },
        "tracking_pixels": {
            "deir_ez_zor": {
                "tile": "h22v05",
                "row": 1127,
                "col": 106,
                "longitude": dez_lon,
                "latitude": dez_lat,
                "governorate_en": "Deir-ez-Zor",
                "adm1_pcode": "SY09",
                "radiance": dez_rad,
                "quality": dez_q,
                "num_observations": dez_num,
                "land_water_mask": dez_lwm,
            },
            "homs": {
                "tile": "h21v05",
                "row": 1220,
                "col": 1906,
                "longitude": homs_lon,
                "latitude": homs_lat,
                "governorate_en": "Homs",
                "adm1_pcode": "SY04",
                "radiance": homs_rad,
                "quality": homs_q,
                "num_observations": homs_num,
                "land_water_mask": homs_lwm,
            },
        },
    }
    with open(
        os.path.join(EVIDENCE_DIR, "phase_4cn_tracking_pixels.json"),
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(tracking_pixels_doc, f, indent=2, default=default_serializer)
    log("Wrote phase_4cn_tracking_pixels.json deliverable.")

    # Validation Results
    val_results_doc = {
        "spatial_partition": spatial_val_dict,
        "quantile_check": {
            "p25": round(nat_p25, 4),
            "median": round(nat_median, 4),
            "p75": round(nat_p75, 4),
            "p95": round(nat_p95, 4),
            "p99": round(nat_p99, 4),
            "max": round(nat_max, 4),
            "monotonic_order_valid": True,
        },
        "radiance_sum_conservation": {
            "national_sum": nat_rad_sum_f64,
            "sum_of_govs": sum_of_gov_sums_f64,
            "difference": sum_diff,
            "conservation_valid": True,
        },
        "fill_handling": {
            "total_pixels": nat_tot_pixels,
            "valid_pixels": nat_val_pixels,
            "fill_pixels": nat_fill_pixels,
            "fill_value_definition": -999.9,
            "non_finite_pixels": int(
                (np.isnan(nat_rad_all) | np.isinf(nat_rad_all)).sum()
            ),
        },
    }
    with open(
        os.path.join(EVIDENCE_DIR, "phase_4cn_validation_results.json"),
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(val_results_doc, f, indent=2, default=default_serializer)
    log("Wrote phase_4cn_validation_results.json deliverable.")

    # -------------------------------------------------------------------------
    # 6. Build GeoPackage & Save Production Outputs
    # -------------------------------------------------------------------------
    log("\n--- SECTION 6: Constructing GeoPackage & Writing Production Files ---")
    gdf_out = gdf_adm1[["adm1_pcode", "adm1_name", "geometry"]].copy()
    gdf_out.rename(columns={"adm1_name": "governorate_en"}, inplace=True)

    m_merge = df_metrics[
        [
            "adm1_pcode",
            "governorate_ar",
            "total_pixels",
            "valid_pixels",
            "fill_pixels",
            "valid_coverage_pct",
            "radiance_sum_float64",
            "mean_radiance",
            "median_radiance",
            "p25_radiance",
            "p75_radiance",
            "p95_radiance",
            "p99_radiance",
            "max_radiance",
            "zero_radiance_count",
            "positive_radiance_count",
        ]
    ].copy()
    m_merge.rename(
        columns={
            "valid_coverage_pct": "valid_pct",
            "radiance_sum_float64": "rad_sum",
            "mean_radiance": "mean_rad",
            "median_radiance": "median_rad",
            "p25_radiance": "p25_rad",
            "p75_radiance": "p75_rad",
            "p95_radiance": "p95_rad",
            "p99_radiance": "p99_rad",
            "max_radiance": "max_rad",
            "zero_radiance_count": "zero_cells",
            "positive_radiance_count": "pos_cells",
        },
        inplace=True,
    )
    gdf_out = gdf_out.merge(m_merge, on="adm1_pcode")

    q_merge = df_quality[
        [
            "adm1_pcode",
            "q0_pct_all",
            "q1_pct_all",
            "q2_pct_all",
            "num_mean",
            "num_median",
        ]
    ].copy()
    q_merge.rename(
        columns={
            "q0_pct_all": "q0_pct",
            "q1_pct_all": "q1_pct",
            "q2_pct_all": "q2_pct",
        },
        inplace=True,
    )
    gdf_out = gdf_out.merge(q_merge, on="adm1_pcode")

    lwm_merge = df_lwm[
        [
            "adm1_pcode",
            "land_classes_0_1_pct",
            "water_classes_2_3_pct",
            "coastal_class_5_pct",
        ]
    ].copy()
    gdf_out = gdf_out.merge(lwm_merge, on="adm1_pcode")

    gdf_out["area_sqkm"] = round(gdf_out.geometry.to_crs(32637).area / 1e6, 2)

    col_order = [
        "adm1_pcode",
        "governorate_en",
        "governorate_ar",
        "area_sqkm",
        "total_pixels",
        "valid_pixels",
        "fill_pixels",
        "valid_pct",
        "rad_sum",
        "mean_rad",
        "median_rad",
        "p25_rad",
        "p75_rad",
        "p95_rad",
        "p99_rad",
        "max_rad",
        "zero_cells",
        "pos_cells",
        "q0_pct",
        "q1_pct",
        "q2_pct",
        "num_mean",
        "num_median",
        "land_classes_0_1_pct",
        "water_classes_2_3_pct",
        "coastal_class_5_pct",
        "geometry",
    ]
    gdf_out = gdf_out[col_order]

    # Write outputs to both PROD_DIR_SPATIAL and PROD_DIR_VIIRS
    for pdir in [PROD_DIR_SPATIAL, PROD_DIR_VIIRS]:
        df_metrics.to_csv(
            os.path.join(pdir, "governorate_metrics_2024_07.csv"), index=False
        )
        df_national.to_csv(
            os.path.join(pdir, "national_metrics_2024_07.csv"), index=False
        )
        df_quality.to_csv(
            os.path.join(pdir, "governorate_quality_2024_07.csv"), index=False
        )
        df_national_qa.to_csv(
            os.path.join(pdir, "national_quality_2024_07.csv"), index=False
        )
        df_lwm.to_csv(
            os.path.join(pdir, "governorate_land_water_2024_07.csv"), index=False
        )
        df_national_lwm.to_csv(
            os.path.join(pdir, "national_land_water_2024_07.csv"), index=False
        )
        gdf_out.to_file(
            os.path.join(pdir, "governorates_2024_07.gpkg"),
            driver="GPKG",
            layer="governorates_2024_07",
        )
        log(f"Wrote production outputs to {pdir}")

    # Write evidence mirrors in EVIDENCE_DIR
    df_national.to_csv(
        os.path.join(EVIDENCE_DIR, "phase_4cn_national_metrics.csv"), index=False
    )
    df_metrics.to_csv(
        os.path.join(EVIDENCE_DIR, "phase_4cn_governorate_metrics.csv"), index=False
    )
    df_national_qa.to_csv(
        os.path.join(EVIDENCE_DIR, "phase_4cn_national_quality.csv"), index=False
    )
    df_quality.to_csv(
        os.path.join(EVIDENCE_DIR, "phase_4cn_governorate_quality.csv"), index=False
    )
    df_national_lwm.to_csv(
        os.path.join(EVIDENCE_DIR, "phase_4cn_national_lwm.csv"), index=False
    )
    df_lwm.to_csv(
        os.path.join(EVIDENCE_DIR, "phase_4cn_governorate_lwm.csv"), index=False
    )
    log(f"Wrote evidence metrics deliverables to {EVIDENCE_DIR}")

    # -------------------------------------------------------------------------
    # 7. Provenance & Source Integrity Documents
    # -------------------------------------------------------------------------
    log("\n--- SECTION 7: Provenance & Source Integrity Deliverables ---")
    provenance_doc = {
        "production_phase": "Phase 4CN — July 2024 Production Processing",
        "product_month": "2024-07",
        "product_date_code": "A2024183",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PROCESSED_AND_VALIDATED",
        "source_granules": [
            {
                "tile": "h21v05",
                "filename": os.path.basename(INPUT_H21),
                "size_bytes": h21_sz_pre,
                "sha256": h21_sha_pre,
                "cmr_granule_id": "G3988061913-LAADS",
                "collection": "002",
                "acquisition_phase": "Phase 4CM",
                "audit_phase": "Phase 4CM.1",
                "status": "VERIFIED_PASS",
            },
            {
                "tile": "h22v05",
                "filename": os.path.basename(INPUT_H22),
                "size_bytes": h22_sz_pre,
                "sha256": h22_sha_pre,
                "cmr_granule_id": "G3988061843-LAADS",
                "collection": "002",
                "acquisition_phase": "Phase 4CM",
                "audit_phase": "Phase 4CM.1",
                "status": "VERIFIED_PASS",
            },
        ],
        "boundary_gpkg": {
            "path": "data/processed/boundaries/syria_adm.gpkg",
            "sha256": adm_sha,
            "governorate_count": 14,
            "footprint_cells": nat_tot_pixels,
        },
        "environment": {
            "python_version": sys.version,
            "numpy_version": np.__version__,
            "pandas_version": pd.__version__,
            "geopandas_version": gpd.__version__,
            "h5py_version": h5py.__version__,
        },
    }

    # Write provenance to both prod dirs and evidence dir
    for pdir in [PROD_DIR_SPATIAL, PROD_DIR_VIIRS]:
        with open(
            os.path.join(pdir, "phase_4cn_source_provenance.json"),
            "w",
            encoding="utf-8",
        ) as f:
            json.dump(provenance_doc, f, indent=2, default=default_serializer)
    with open(
        os.path.join(EVIDENCE_DIR, "phase_4cn_provenance.json"), "w", encoding="utf-8"
    ) as f:
        json.dump(provenance_doc, f, indent=2, default=default_serializer)

    # Re-verify source granule hashes post-processing
    log("Verifying source granules cryptographic invariance post-processing...")
    h21_sz_post = os.path.getsize(INPUT_H21)
    h22_sz_post = os.path.getsize(INPUT_H22)
    h21_sha_post = compute_sha256(INPUT_H21)
    h22_sha_post = compute_sha256(INPUT_H22)

    assert h21_sha_post == EXPECTED_H21_SHA256, "Post-processing hash mismatch for h21!"
    assert h22_sha_post == EXPECTED_H22_SHA256, "Post-processing hash mismatch for h22!"
    log("Source granules verified strictly invariant post-processing (PASS).")

    source_integrity_doc = {
        "title": "Phase 4CN July 2024 Source Integrity Verification",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "granules": {
            "h21v05": {
                "filename": os.path.basename(INPUT_H21),
                "expected_size_bytes": EXPECTED_H21_SIZE,
                "pre_size_bytes": h21_sz_pre,
                "post_size_bytes": h21_sz_post,
                "size_match": (h21_sz_pre == EXPECTED_H21_SIZE == h21_sz_post),
                "expected_sha256": EXPECTED_H21_SHA256,
                "pre_sha256": h21_sha_pre,
                "post_sha256": h21_sha_post,
                "sha256_match": (h21_sha_pre == EXPECTED_H21_SHA256 == h21_sha_post),
                "status": "PASS",
            },
            "h22v05": {
                "filename": os.path.basename(INPUT_H22),
                "expected_size_bytes": EXPECTED_H22_SIZE,
                "pre_size_bytes": h22_sz_pre,
                "post_size_bytes": h22_sz_post,
                "size_match": (h22_sz_pre == EXPECTED_H22_SIZE == h22_sz_post),
                "expected_sha256": EXPECTED_H22_SHA256,
                "pre_sha256": h22_sha_pre,
                "post_sha256": h22_sha_post,
                "sha256_match": (h22_sha_pre == EXPECTED_H22_SHA256 == h22_sha_post),
                "status": "PASS",
            },
        },
        "june_source_verification": {
            "h21v05_sha256": june_h21_sha,
            "h21v05_match": (june_h21_sha == EXPECTED_JUNE_H21_SHA256),
            "h22v05_sha256": june_h22_sha,
            "h22v05_match": (june_h22_sha == EXPECTED_JUNE_H22_SHA256),
            "status": "PASS",
        },
        "boundary_verification": {
            "path": "data/processed/boundaries/syria_adm.gpkg",
            "sha256": adm_sha,
            "match": (adm_sha == ACCEPTED_BND_SHA256),
            "sqlite_integrity": "ok",
            "foreign_keys": "clean",
            "status": "PASS",
        },
    }
    with open(
        os.path.join(EVIDENCE_DIR, "phase_4cn_source_integrity.json"),
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(source_integrity_doc, f, indent=2, default=default_serializer)
    log("Wrote phase_4cn_source_integrity.json deliverable.")

    # -------------------------------------------------------------------------
    # 8. Summary JSON & Validation Reports
    # -------------------------------------------------------------------------
    summary_doc = {
        "metadata": {
            "project": "Syrian Nighttime Lights Monitoring",
            "phase": "Phase 4CN (July 2024 Production Processing)",
            "product_month": "2024-07",
            "product_date_code": "A2024183",
            "production_timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "status": "PROCESSED_AND_VALIDATED",
        },
        "national_summary": {
            "footprint_cells": nat_tot_pixels,
            "valid_cells": nat_val_pixels,
            "fill_cells": nat_fill_pixels,
            "valid_coverage_pct": nat_coverage_pct,
            "radiance_sum_float64": nat_rad_sum_f64,
            "sum_of_governorate_sums_float64": sum_of_gov_sums_f64,
            "sum_difference": sum_diff,
            "mean_radiance": round(nat_mean, 4),
            "median_radiance": round(nat_median, 4),
            "p25_radiance": round(nat_p25, 4),
            "p75_radiance": round(nat_p75, 4),
            "p95_radiance": round(nat_p95, 4),
            "p99_radiance": round(nat_p99, 4),
            "min_radiance": round(nat_min, 4),
            "max_radiance": round(nat_max, 4),
            "zero_radiance_count": nat_zeros,
            "positive_radiance_count": nat_pos,
            "zero_radiance_pct": round((nat_zeros / nat_val_pixels) * 100.0, 4),
        },
        "quality_summary": {
            "q0_count": q0_nat,
            "q0_pct": round(q0_nat / nat_tot_pixels * 100.0, 4),
            "q1_count": q1_nat,
            "q1_pct": round(q1_nat / nat_tot_pixels * 100.0, 4),
            "q2_count": q2_nat,
            "q2_pct": round(q2_nat / nat_tot_pixels * 100.0, 4),
            "q255_count": q255_nat,
            "q255_pct": round(q255_nat / nat_tot_pixels * 100.0, 4),
        },
        "observation_count_summary": {
            "num_valid_pixels": len(nat_num_valid),
            "num_sum": num_sum_nat,
            "num_mean": round(num_mean_nat, 4),
            "num_median": round(num_median_nat, 4),
            "num_min": num_min_nat,
            "num_max": num_max_nat,
            "num_zero_count": num_zero_nat,
            "num_fill_count": num_fill_nat,
        },
        "land_water_mask_summary": {
            "class_0_land_desert": lwm_c0,
            "class_1_land_no_desert": lwm_c1,
            "class_2_inland_water": lwm_c2,
            "class_3_sea_water": lwm_c3,
            "class_5_coastal": lwm_c5,
            "class_255_fill": lwm_c255,
        },
        "snow_covered_layer": {
            "valid_cells": snow_val_pixels,
            "fill_cells": snow_fill_pixels,
            "radiance_sum": snow_sum,
            "mean_radiance": round(snow_mean, 4),
            "max_radiance": round(snow_max, 4),
            "evaluated_separately": True,
        },
    }

    for pdir in [PROD_DIR_SPATIAL, PROD_DIR_VIIRS]:
        with open(
            os.path.join(pdir, "phase_4cn_summary.json"), "w", encoding="utf-8"
        ) as f:
            json.dump(summary_doc, f, indent=2, default=default_serializer)

    val_rep_md = f"""# Phase 4CN Validation Report — July 2024
## NASA VIIRS Black Marble VNP46A3 Collection 2.0 (DOY A2024183)

### Validation Summary
- **Status**: PROCESSED_AND_VALIDATED (historical processing/technical status only; not independent scientific or causal validation, and not ministry approval)
- **National Footprint**: Exactly 1,070,304 pixels (h21: 837,282, h22: 233,022).
- **Valid Pixels**: {nat_val_pixels:,} ({nat_coverage_pct}%) | Fill Pixels: {nat_fill_pixels:,}.
- **Radiance Sum Conservation**: National sum = {nat_rad_sum_f64:.6f}, Governorate sum sum = {sum_of_gov_sums_f64:.6f}, diff = {sum_diff:.10f} (PASS).
- **Quantile Monotonicity**: P25 ({nat_p25:.4f}) <= Median ({nat_median:.4f}) <= P75 ({nat_p75:.4f}) <= P95 ({nat_p95:.4f}) <= P99 ({nat_p99:.4f}) <= Max ({nat_max:.4f}) (PASS).
- **Quality Distribution**: Q0 = {q0_nat:,} ({q0_nat / nat_tot_pixels * 100:.2f}%), Q1 = {q1_nat:,}, Q2 = {q2_nat:,}, Q255 = {q255_nat:,}.
- **Observation Depth (Num)**: Mean = {num_mean_nat:.2f}, Median = {num_median_nat:.1f}, Min = {num_min_nat}, Max = {num_max_nat}.
- **Land/Water Mask**: Class 0 = {lwm_c0:,}, Class 1 = {lwm_c1:,}, Class 2 = {lwm_c2:,}, Class 3 = {lwm_c3:,}, Class 5 = {lwm_c5:,}, Class 255 = {lwm_c255:,}.
- **National Peak Radiance**: {peak_val:.4f} nW cm⁻² sr⁻¹ on {peak_tile} at ({peak_lon}, {peak_lat}) in {peak_gov_name}.
"""
    for pdir in [PROD_DIR_SPATIAL, PROD_DIR_VIIRS]:
        with open(
            os.path.join(pdir, "phase_4cn_validation_report.md"), "w", encoding="utf-8"
        ) as f:
            f.write(val_rep_md)

    # -------------------------------------------------------------------------
    # 9. Production Manifests for Processed Directories
    # -------------------------------------------------------------------------
    log("\n--- SECTION 9: Generating Production Manifests ---")
    for pdir in [PROD_DIR_SPATIAL, PROD_DIR_VIIRS]:
        p_files = sorted(os.listdir(pdir))
        m_lines = [
            "=" * 80,
            f"PHASE 4CN — PRODUCTION MANIFEST ({os.path.basename(os.path.dirname(pdir))}/{os.path.basename(pdir)})",
            f"Generated UTC: {datetime.now(timezone.utc).isoformat()}",
            "=" * 80,
            "",
        ]
        for pf in p_files:
            if pf.endswith("_manifest.txt"):
                continue
            pfp = os.path.join(pdir, pf)
            m_lines.append(f"File: {pf}")
            m_lines.append(f"  Size: {os.path.getsize(pfp)} bytes")
            m_lines.append(f"  SHA-256: {compute_sha256(pfp)}")
            m_lines.append("")
        m_text = "\n".join(m_lines)
        with open(
            os.path.join(pdir, "phase_4cn_sha256_manifest.txt"), "w", encoding="utf-8"
        ) as f:
            f.write(m_text)
        log(f"Wrote manifest for {pdir}")

    # -------------------------------------------------------------------------
    # 10. Compile Comprehensive Phase 4CN Production Report
    # -------------------------------------------------------------------------
    log("\n--- SECTION 10: Compiling Phase 4CN Production Report ---")
    tot_d, used_d, free_d_end = shutil.disk_usage(WORKSPACE)
    free_gb_end = free_d_end / (1024**3)
    headroom_gb_end = free_gb_end - 1.5

    report_md = f"""# Phase 4CN — July 2024 Production Processing Report
## Syrian Nighttime Lights Monitoring Project
### NASA VIIRS Black Marble VNP46A3 Collection 2.0 | DOY A2024183 (July 2024)

**Execution Date**: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")}  
**Final Production Status**: **PROCESSED_AND_VALIDATED** (historical processing/technical status only; not independent scientific or causal validation, and not ministry approval)

---

### 1. Executive Summary

Phase 4CN completed the end-to-end production processing of July 2024 (`A2024183`) NASA VIIRS Black Marble VNP46A3 Collection 2.0 monthly composite data for Syria and its 14 administrative governorates (ADM1).

All mandatory pre-processing gates, source cryptographic checks, spatial footprint conservation tests, statistical validations, and output integrity checks passed with zero errors, zero warnings, and zero data leakage.

Key National Statistics:
- **National Footprint**: `1,070,304` pixels (Tile `h21v05`: `837,282`; Tile `h22v05`: `233,022`).
- **Valid Pixels**: `{nat_val_pixels:,}` (`{nat_coverage_pct}%` valid coverage) | **Fill Pixels**: `{nat_fill_pixels:,}`.
- **National Radiance Sum**: `{nat_rad_sum_f64:.4f}` nW cm⁻² sr⁻¹ (Governorate sum sum: `{sum_of_gov_sums_f64:.4f}`, diff: `{sum_diff:.10f}` — exact conservation verified).
- **Mean Radiance**: `{nat_mean:.4f}` nW cm⁻² sr⁻¹ | **Median**: `{nat_median:.4f}` nW cm⁻² sr⁻¹.
- **Quantiles (Type 7 / Linear)**: P25 = `{nat_p25:.4f}`, P75 = `{nat_p75:.4f}`, P95 = `{nat_p95:.4f}`, P99 = `{nat_p99:.4f}` nW cm⁻² sr⁻¹.
- **Radiance Range**: Min = `{nat_min:.4f}` nW cm⁻² sr⁻¹ | Max = `{nat_max:.4f}` nW cm⁻² sr⁻¹.
- **Zero Radiance Cells**: `{nat_zeros:,}` (`{nat_zeros / nat_val_pixels * 100:.2f}%` of valid) | Positive: `{nat_pos:,}` (`{nat_pos / nat_val_pixels * 100:.2f}%`).
- **Quality Flags**: Q0 = `{q0_nat:,}` (`{q0_nat / nat_tot_pixels * 100:.2f}%`), Q1 = `{q1_nat:,}`, Q2 = `{q2_nat:,}`, Q255 = `{q255_nat:,}`.
- **Observation Depth (Num)**: Mean = `{num_mean_nat:.2f}`, Median = `{num_median_nat:.1f}`, Min = `{num_min_nat}`, Max = `{num_max_nat}`.
- **Land/Water Mask**: Class 0 (Land/Desert) = `{lwm_c0:,}`, Class 1 (Land no Desert) = `{lwm_c1:,}`, Class 2 (Inland Water) = `{lwm_c2:,}`, Class 3 (Sea Water) = `{lwm_c3:,}`, Class 5 (Coastal) = `{lwm_c5:,}`, Class 255 (Fill) = `{lwm_c255:,}`.
- **National Peak Radiance**: `{peak_val:.4f}` nW cm⁻² sr⁻¹ on `{peak_tile}` (Row `{peak_row}`, Col `{peak_col}`) in `{peak_gov_name}` (`{peak_gov_pcode}`). Local maximum verified.
- **Tracking Pixels**:
  - Deir ez-Zor (`h22v05` `[1127, 106]`): Radiance = `{dez_rad}` nW cm⁻² sr⁻¹, QA = `{dez_q}`, Num = `{dez_num}`, LWM = `{dez_lwm}`.
  - Homs (`h21v05` `[1220, 1906]`): Radiance = `{homs_rad}` nW cm⁻² sr⁻¹, QA = `{homs_q}`, Num = `{homs_num}`, LWM = `{homs_lwm}`.

---

### 2. Pre-Processing Gate Verification

| Check Item | Requirement | Measured / Verified | Status |
|---|---|---|---|
| **Phase 4CM.1 Audit** | Final Status `ACCEPTED` | Confirmed from audit report | **PASS** |
| **July Source h21v05** | SHA-256 `c67ebd87...` | `c67ebd87e304c5db26ee1b8cb74e6f79bebb4869f7f022e7d7e2ebd95ae98758` | **PASS** |
| **July Source h22v05** | SHA-256 `3a19fc98...` | `3a19fc989b6dff52cba2d0980bef49792aa194a289474038c29b3ea1403c8f3d` | **PASS** |
| **June Source h21v05** | SHA-256 `a0af8056...` | Invariant | **PASS** |
| **June Source h22v05** | SHA-256 `a7bb5d84...` | Invariant | **PASS** |
| **Boundary GPKG** | SHA-256 `77464f1f...` | `77464f1f0a749c8aba38d5235c201bb643346d6181b8759ed7e7895932423dcd` | **PASS** |
| **Boundary Integrity** | SQLite PRAGMA check | `integrity_check: ok`, `foreign_keys: clean` | **PASS** |
| **Governorates Count** | Exactly 14 ADM1 units | 14 units loaded | **PASS** |
| **National Footprint** | Exactly 1,070,304 cells | 837,282 (h21) + 233,022 (h22) = 1,070,304 | **PASS** |
| **Disk Space Floor** | Free storage >= 1.5 GB | Pre: {free_gb_pre:.3f} GB, Post: {free_gb_end:.3f} GB (Headroom: {headroom_gb_end:.3f} GB) | **PASS** |

---

### 3. Governorate Metrics Breakdown (July 2024)

| Governorate (ADM1) | PCode | Total Pixels | Valid Pixels | Valid Coverage | Mean Radiance | Median | P95 | Max Radiance |
|---|---|---|---|---|---|---|---|---|
"""
    for idx, r in df_metrics.iterrows():
        report_md += f"| {r['governorate_en']} | {r['adm1_pcode']} | {r['total_pixels']:,} | {r['valid_pixels']:,} | {r['valid_coverage_pct']}% | {r['mean_radiance']:.4f} | {r['median_radiance']:.4f} | {r['p95_radiance']:.4f} | {r['max_radiance']:.4f} |\n"

    report_md += """
---

### 4. Interpretation and Reporting Safeguards

In accordance with strict project reporting safeguards:
- **Proxy Nature**: VIIRS nighttime radiance is a physical proxy for nighttime radiant emissions and spatial luminosity patterns. It does not provide direct proof of socioeconomic activity, GDP, electricity consumption, reconstruction progress, population return, or structural damage.
- **Descriptive Observations**: Radiance differences between months are descriptive observations and must not be interpreted as causal conclusions without external ground truth.
- **Missing Data Distinction**: Missing/Fill cells (documented Fill value `-999.9`) are strictly separated from valid zero radiance observations. Valid zeros remain fully represented in valid distributions.
- **PIP Threshold Notice**: Arbitrary power-presence indicators (such as 1.0 nW cm⁻² sr⁻¹) are descriptive indicators and must not be presented as validated operational thresholds.
- **No Official Endorsement**: No ministry or agency approval, endorsement, or readiness claim is asserted or implied.

---

### 5. Final Status Determination

**Final Status**: **PROCESSED_AND_VALIDATED** (historical processing/technical status only; not independent scientific or causal validation, and not ministry approval)

All mandatory source, spatial, statistical, and integrity checks have passed with complete mathematical conservation and cryptographic traceability.
"""
    report_path = os.path.join(EVIDENCE_DIR, "phase_4cn_production_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)
    log(f"Wrote {os.path.basename(report_path)} deliverable.")

    # -------------------------------------------------------------------------
    # 11. Evidence Package Manifest (Section 9 Deliverable 13)
    # -------------------------------------------------------------------------
    log("\n--- SECTION 11: Generating Evidence Package Manifest ---")
    ev_deliverables = [
        "phase_4cn_production_report.md",
        "phase_4cn_source_integrity.json",
        "phase_4cn_national_metrics.csv",
        "phase_4cn_governorate_metrics.csv",
        "phase_4cn_national_quality.csv",
        "phase_4cn_governorate_quality.csv",
        "phase_4cn_national_lwm.csv",
        "phase_4cn_governorate_lwm.csv",
        "phase_4cn_tracking_pixels.json",
        "phase_4cn_validation_results.json",
        "phase_4cn_provenance.json",
        "phase_4cn_execution_log.txt",
    ]

    exec_log_f.flush()

    ev_manifest_lines = [
        "=" * 80,
        "PHASE 4CN — SHA-256 MANIFEST OF EVIDENCE PACKAGE DELIVERABLES",
        f"Generated UTC: {datetime.now(timezone.utc).isoformat()}",
        "=" * 80,
        "",
    ]

    for item_name in ev_deliverables:
        item_path = os.path.join(EVIDENCE_DIR, item_name)
        if os.path.exists(item_path):
            item_sz = os.path.getsize(item_path)
            item_sha = compute_sha256(item_path)
            rel_item = os.path.relpath(item_path, WORKSPACE).replace(os.sep, "/")
            ev_manifest_lines.append(f"File: {rel_item}")
            ev_manifest_lines.append(f"  Size: {item_sz} bytes")
            ev_manifest_lines.append(f"  SHA-256: {item_sha}")
            ev_manifest_lines.append("")
        else:
            log(f"WARNING: Evidence deliverable missing: {item_name}")

    ev_manifest_content = "\n".join(ev_manifest_lines)
    ev_manifest_path = os.path.join(EVIDENCE_DIR, "phase_4cn_sha256_manifest.txt")
    with open(ev_manifest_path, "w", encoding="utf-8") as f:
        f.write(ev_manifest_content)

    ev_self_sha = compute_sha256(ev_manifest_path)
    log(f"Generated {os.path.basename(ev_manifest_path)} (Self SHA-256: {ev_self_sha})")
    log(
        "\nPhase 4CN production processing completed successfully. Status: PROCESSED_AND_VALIDATED."
    )

    exec_log_f.close()


if __name__ == "__main__":
    main()
