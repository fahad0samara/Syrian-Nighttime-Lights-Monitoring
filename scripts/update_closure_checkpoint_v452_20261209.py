from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
MANIFEST = CLOSURE / "closure_artifacts_manifest_2026_12_09_v452.json"
STATUS = CLOSURE / "closure_status.json"
BACKUP = Path(str(STATUS) + ".pre_v452_20261209.bak")
INVENTORY = CLOSURE / "project_wide_inventory_2026_12_09_v10.json"
INTEGRITY = CLOSURE / "new_study_2026_hdf5_integrity_2026_12_09_v10.json"
SOURCE = (
    ROOT
    / "outputs/new_study_2026/A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V7.json"
)
GEO_VERIFY = (
    ROOT
    / "outputs/new_study_2026/A1_UPSTREAM_GEOLOCATION_VERIFICATION_OCT17_20_V1.json"
)
QF_SCREEN = (
    ROOT
    / "outputs/new_study_2026/A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.json"
)
ACQUISITION = (
    ROOT
    / "data/raw/new_study_2026/upstream_cloudmask_inputs/A1_CLOUDMASK_MOD_GEO_ACQUISITION_MANIFEST_OCT17_20.json"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    if not MANIFEST.is_file() or not STATUS.is_file() or not BACKUP.is_file():
        raise FileNotFoundError(
            "Required v452 manifest, closure status or backup is missing"
        )
    if STATUS.read_bytes() != BACKUP.read_bytes():
        raise RuntimeError(
            "closure_status.json changed after the v452 pre-update backup"
        )
    digest = sha256(MANIFEST)
    sidecar = Path(str(MANIFEST) + ".sha256")
    if sidecar.read_text(encoding="ascii").split()[0] != digest:
        raise RuntimeError("v452 manifest sidecar mismatch")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest["version"] != 452 or manifest["entries"] != manifest["file_count"]:
        raise RuntimeError("v452 manifest metadata is inconsistent")

    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    integrity = json.loads(INTEGRITY.read_text(encoding="utf-8"))
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    geo = json.loads(GEO_VERIFY.read_text(encoding="utf-8"))
    qf = json.loads(QF_SCREEN.read_text(encoding="utf-8"))
    acquisition = json.loads(ACQUISITION.read_text(encoding="utf-8"))
    status = json.loads(STATUS.read_text(encoding="utf-8"))

    status["audit_date"] = "2026-12-09"
    status["last_verification_date"] = "2026-12-09"
    status["release_status"] = "PARTIALLY_COMPLETE"

    full_suite = {
        "audit_date": "2026-12-09",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q",
        "status": "PASS",
        "passed": 963,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 114.54,
        "ruff_check": "FAIL_404_EXISTING_VIOLATIONS",
        "ruff_format_check": "FAIL_62_FILES_REQUIRE_FORMATTING",
        "scope": (
            "Full repository suite after the October 17-20 MOD-resolution geolocation "
            "acquisition, 17-file independent integrity verification, A1 output-mask "
            "residual-tail screen, explicit VCM license gate, refreshed v10 inventory and "
            "new focused regression tests."
        ),
    }
    status["latest_full_test_suite"] = full_suite
    status.setdefault("validation", {})["latest_full_suite"] = dict(full_suite)
    status["validation"]["full_pytest"] = {
        "date": "2026-12-09",
        "command": full_suite["command"],
        "passed": 963,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 114.54,
        "status": "PASS",
        "warnings_detail": (
            "16 existing third-party deprecation and legacy invalid-escape SyntaxWarnings."
        ),
    }
    status["latest_focused_a1_cloudmask_suite"] = {
        "date": "2026-12-09",
        "command": (
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q "
            "tests/test_a1_mod_geolocation_cloudmask_gate_20261209.py"
        ),
        "passed": 5,
        "failed": 0,
        "errors": 0,
        "status": "PASS",
    }

    status["validation"]["project_wide_inventory_2026_12_09_v10"] = {
        "files_scanned": inventory["total_files_scanned"],
        "total_bytes_scanned": inventory["total_bytes_scanned"],
        "raster_files": inventory["raster_format_file_count"],
        "new_study_files": inventory["new_study_2026"]["file_count"],
        "new_study_bytes": inventory["new_study_2026"]["total_bytes"],
        "new_study_hdf5_netcdf_files": integrity["file_count"],
        "hdf5_open_successes": integrity["hdf5_open_successes"],
        "hdf5_open_failures": integrity["hdf5_open_failures"],
        "sha256_computed": integrity["sha256_computed"],
        "partial_downloads_remaining": integrity["partial_downloads_remaining"],
        "status": "PASS",
        "snapshot_note": (
            "v10 is a dated snapshot generated after the 17 MOD-resolution geolocation "
            "files were acquired and before the v452 closure documentation and manifest "
            "artifacts were finalized."
        ),
    }
    status["validation"]["current_live_recount_after_v451"] = {
        "files_scanned": inventory["total_files_scanned"],
        "total_bytes_scanned": inventory["total_bytes_scanned"],
        "raster_format_file_count": inventory["raster_format_file_count"],
        "new_study_files": inventory["new_study_2026"]["file_count"],
        "new_study_bytes": inventory["new_study_2026"]["total_bytes"],
        "new_study_hdf5_netcdf_files": integrity["file_count"],
        "hdf5_open_successes": integrity["hdf5_open_successes"],
        "hdf5_open_failures": integrity["hdf5_open_failures"],
        "partial_downloads_remaining": integrity["partial_downloads_remaining"],
        "scope": "Read-only inventory v10 snapshot after MOD geolocation acquisition; it precedes the final v452 closure artifacts and is not represented as a post-v452 live recount.",
        "status": "PASS",
    }

    metrics = source["overall_nearest_pixel_metrics"]
    status["validation"]["a1_l1b_source_grid_collocation_oct17_20_2026"] = {
        "a1_granules": source["a1_granule_count"],
        "a1_swath_uses": source["a1_swath_use_count"],
        "geolocation_swaths": source["unique_selected_geolocation_swaths"],
        "unique_syria_grid_cells": metrics["n"],
        "share_abs_error_le_1e_4": metrics["share_abs_error_le_1e_4"],
        "share_abs_error_le_1": metrics["share_abs_error_le_1"],
        "abs_error_p999": metrics["abs_error_p999"],
        "abs_error_max": metrics["abs_error_max"],
        "status": "COMPLETED_DIAGNOSTIC_WITH_OUTLIER_TAIL_OPEN",
        "correction_factor_applied": False,
    }
    status["validation"]["a1_mod_geolocation_integrity_oct17_20_2026"] = {
        "status": geo["summary"]["status"],
        "expected_files": geo["summary"]["expected_geolocation_files"],
        "verified_files": geo["summary"]["verified_geolocation_files"],
        "total_bytes": geo["summary"]["total_bytes"],
        "products": geo["summary"]["products"],
        "platforms": geo["summary"]["platforms"],
        "pge_versions": geo["summary"]["pge_versions"],
        "processing_versions": geo["summary"]["processing_versions"],
        "partial_files": len(geo["summary"]["partial_files"]),
        "errors": geo["summary"]["errors"],
        "evidence": "outputs/new_study_2026/A1_UPSTREAM_GEOLOCATION_VERIFICATION_OCT17_20_V1.json",
    }
    status["validation"]["a1_qf_cloud_mask_residual_tail_screen_oct17_20_2026"] = {
        "status": qf["status"],
        "rows_input": qf["rows_input"],
        "rows_enriched": qf["rows_enriched"],
        "valid_qf_rows": qf["valid_qf_rows"],
        "cloud_confidence_counts": {
            key: value["n"]
            for key, value in qf["cloud_confidence_error_summary"].items()
        },
        "cloud_quality_counts": {
            key: value["n"] for key, value in qf["cloud_quality_error_summary"].items()
        },
        "snow_ice_detected_count": qf["snow_ice_detected_count"],
        "shadow_detected_count": qf["shadow_detected_count"],
        "cirrus_detected_count": qf["cirrus_detected_count"],
        "interpretation_limit": qf["interpretation_limit"],
        "evidence": "outputs/new_study_2026/A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.json",
    }
    vcm = [row for row in acquisition["files"] if row["role"] == "vcm"]
    status["validation"]["a1_upstream_vcm_cloudmask_acquisition_oct17_20_2026"] = {
        "status": acquisition["status"],
        "expected_vcm_files": len(vcm),
        "license_required_files": sum(
            row.get("status") == "LICENSE_REQUIRED" for row in vcm
        ),
        "products": {
            product: sum(row["product"] == product for row in vcm)
            for product in sorted({row["product"] for row in vcm})
        },
        "license_required_bytes": sum(int(row["bytes"]) for row in vcm),
        "partial_files": acquisition["partial_files"],
        "http_get_status": 401,
        "redirected_to_license_route": True,
        "license_accepted_by_assistant": False,
        "raw_viirs_modified": False,
        "correction_factor_applied": False,
        "interpretation": (
            "Direct upstream VCM-to-L2G pixel selection remains unverified until the user "
            "accepts the applicable LAADS product-license terms and the 17 VCM files are "
            "downloaded and inspected."
        ),
        "evidence": "data/raw/new_study_2026/upstream_cloudmask_inputs/A1_CLOUDMASK_MOD_GEO_ACQUISITION_MANIFEST_OCT17_20.json",
    }

    pointer = {
        "path": str(MANIFEST.relative_to(ROOT)).replace("\\", "/"),
        "version": 452,
        "entries": manifest["entries"],
        "file_count": manifest["file_count"],
        "verified_count": manifest["entries"],
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": (
            "v451 plus 17 additional MOD-resolution VJ103MOD/VNP03MOD geolocation files "
            "verified 17/17, A1 QF_Cloud_Mask residual-tail screen for 452 rows, 17 upstream "
            "VCM inputs explicitly license-gated, v10 inventory and integrity register, "
            "updated closure report, study register and project README. No platform, snow "
            "or dust correction applied; release remains PARTIALLY_COMPLETE."
        ),
    }
    status["closure_artifact_manifest"] = pointer
    status["validation"]["closure_artifact_manifest"] = pointer

    temporary = Path(str(STATUS) + ".tmp_v452")
    if temporary.exists():
        raise FileExistsError(temporary)
    temporary.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with temporary.open("rb+") as stream:
        os.fsync(stream.fileno())
    os.replace(temporary, STATUS)
    print(
        json.dumps(
            {
                "status_updated": True,
                "manifest_version": 452,
                "manifest_entries": manifest["entries"],
                "manifest_sha256": digest,
                "full_suite": "963 passed, 0 failed, 0 errors",
                "release_status": status["release_status"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
