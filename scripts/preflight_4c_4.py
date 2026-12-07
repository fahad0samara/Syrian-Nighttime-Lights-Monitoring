"""
preflight_4c_4.py

Mandatory preflight for Phase 4C.4:
1. Verify existing Phase 4C.2 and 4C.3 deliverables and reports.
2. Record SHA-256 hashes of all protected files.
3. Record initial disk space.
4. Verify raw NASA HDF5 granules against manifest SHA-256 hashes.
"""

import os
import json
import hashlib
import shutil

PROTECTED_FILES = [
    # Phase 4A (2023-01)
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_01",
        "governorate_metrics_2023_01.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_01",
        "governorate_quality_2023_01.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_01",
        "governorate_land_water_2023_01.csv",
    ),
    os.path.join(
        "data", "processed", "spatial_pilot", "2023_01", "governorates_2023_01.gpkg"
    ),
    os.path.join(
        "data", "processed", "spatial_pilot", "2023_01", "phase_4a_summary.json"
    ),
    os.path.join(
        "data", "processed", "spatial_pilot", "2023_01", "phase_4a_validation_report.md"
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_01",
        "reconciliation",
        "radiance_statistics_reconciliation_v2.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_01",
        "reconciliation",
        "num_denominator_reconciliation_v2.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_01",
        "reconciliation",
        "phase_4a_2_methodological_corrections_report.md",
    ),
    # Phase 4B (2023-02)
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_02",
        "governorate_metrics_2023_02.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_02",
        "governorate_quality_2023_02.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_02",
        "governorate_land_water_2023_02.csv",
    ),
    os.path.join(
        "data", "processed", "spatial_pilot", "2023_02", "governorates_2023_02.gpkg"
    ),
    os.path.join(
        "data", "processed", "spatial_pilot", "2023_02", "phase_4b_summary.json"
    ),
    os.path.join(
        "data", "processed", "spatial_pilot", "2023_02", "phase_4b_validation_report.md"
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_02",
        "phase_4b_1_validation_report_v2.md",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_02",
        "reconciliation",
        "radiance_statistics_reconciliation.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_02",
        "reconciliation",
        "num_denominator_reconciliation.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_02",
        "reconciliation",
        "phase_4b_1_reconciliation_report_v2.md",
    ),
    # Phase 4C (2023-03)
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_03",
        "governorate_metrics_2023_03.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_03",
        "governorate_quality_2023_03.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_03",
        "governorate_land_water_2023_03.csv",
    ),
    os.path.join(
        "data", "processed", "spatial_pilot", "2023_03", "governorates_2023_03.gpkg"
    ),
    os.path.join(
        "data", "processed", "spatial_pilot", "2023_03", "phase_4c_summary.json"
    ),
    os.path.join(
        "data", "processed", "spatial_pilot", "2023_03", "phase_4c_validation_report.md"
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_03",
        "phase_4c_2_validation_report_v2.md",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_03",
        "reconciliation",
        "radiance_statistics_reconciliation.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_03",
        "reconciliation",
        "num_denominator_reconciliation.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_03",
        "reconciliation",
        "phase_4c_reconciliation_report.md",
    ),
    # Phase 4C.1 (March Audit)
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_03",
        "audit_4c_1",
        "quantile_method_comparison.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_03",
        "audit_4c_1",
        "num_denominator_audit.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_03",
        "audit_4c_1",
        "peak_pixel_monthly_comparison.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_03",
        "audit_4c_1",
        "phase_4c_1_audit_report.md",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "2023_03",
        "audit_4c_1",
        "phase_4c_1_audit_summary.json",
    ),
    # Phase 4C.2 (Cross-Month Review)
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "national_monthly_comparison.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "governorate_monthly_comparison.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "quality_monthly_comparison.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "num_monthly_comparison.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "land_water_monthly_comparison.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "peak_pixels_monthly_comparison.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "cross_month_consistency_summary.json",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "cross_month_consistency_report.md",
    ),
    # Phase 4C.3 (Discrepancy Audit)
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "audit_4c_3",
        "quantile_discrepancy_audit.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "audit_4c_3",
        "num_mean_discrepancy_audit.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "audit_4c_3",
        "quantile_position_verification.csv",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "audit_4c_3",
        "phase_4c_3_audit_summary.json",
    ),
    os.path.join(
        "data",
        "processed",
        "spatial_pilot",
        "cross_month_review_2023_01_03",
        "audit_4c_3",
        "phase_4c_3_audit_report.md",
    ),
]

RAW_DIR = os.path.join("data", "raw", "rasters")
MANIFEST_PATH = os.path.join("data", "processed", "download_manifest_2023.json")
SNAPSHOT_PATH = "preflight_4c_4_snapshot.json"


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def main():
    if os.path.exists(SNAPSHOT_PATH):
        raise FileExistsError(
            f"Refusing to overwrite existing preflight evidence: {SNAPSHOT_PATH}"
        )

    print("=== Starting Phase 4C.4 Preflight Verification ===")

    # 1. Check disk space
    _, _, free_bytes = shutil.disk_usage("C:\\")
    free_gb = free_bytes / (1024**3)
    print(f"Current disk space on C:\\: {free_bytes} bytes ({free_gb:.3f} GB)")
    assert free_gb >= 1.5, f"Disk space {free_gb:.3f} GB is below 1.5 GB threshold!"

    # 2. Verify protected files exist and record SHA-256
    print(f"\n--- Checking {len(PROTECTED_FILES)} Protected Deliverables ---")
    protected_hashes = {}
    for p in PROTECTED_FILES:
        assert os.path.exists(p), f"Missing required protected file: {p}"
        sha = compute_sha256(p)
        protected_hashes[p] = sha
        print(f"OK: {os.path.basename(p)} -> {sha[:16]}...")

    # 3. Verify raw NASA HDF5 granules against manifest
    print("\n--- Raw HDF5 Granule Manifest Verification ---")
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    target_months = ["2023-01", "2023-02", "2023-03"]
    granule_hashes = {}
    for item in manifest:
        if item.get("month") in target_months:
            gname = item["granule_name"]
            gp = os.path.join(RAW_DIR, gname)
            assert os.path.exists(gp), f"Missing raw granule: {gp}"
            sha = compute_sha256(gp)
            assert sha == item["sha256"], (
                f"SHA256 mismatch for {gname}: expected {item['sha256']}, got {sha}"
            )
            granule_hashes[gname] = {
                "month": item["month"],
                "tile": item.get("tile"),
                "sha256": sha,
                "status": "MATCH",
            }
            print(f"VERIFIED HDF5: {item['month']} {gname} -> {sha[:16]}... (MATCH)")

    # Save preflight snapshot
    preflight_data = {
        "preflight_phase": "Phase 4C.4 Preflight",
        "initial_disk_free_bytes": free_bytes,
        "initial_disk_free_gb": round(free_gb, 3),
        "granule_verifications": granule_hashes,
        "protected_files_hashes": protected_hashes,
    }
    with open(SNAPSHOT_PATH, "x", encoding="utf-8") as f:
        json.dump(preflight_data, f, indent=2)
    print(f"\nPreflight snapshot saved to {SNAPSHOT_PATH}")
    print("=== All Preflight Checks Passed Successfully! ===")


if __name__ == "__main__":
    main()
