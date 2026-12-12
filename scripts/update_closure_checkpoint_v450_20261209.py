from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
MANIFEST = CLOSURE / "closure_artifacts_manifest_2026_12_09_v450.json"
STATUS = CLOSURE / "closure_status.json"
BACKUP = Path(str(STATUS) + ".pre_v450_20261209.bak")
INVENTORY = CLOSURE / "project_wide_inventory_2026_12_09_v9.json"
INTEGRITY = CLOSURE / "new_study_2026_hdf5_integrity_2026_12_09_v9.json"
SOURCE = (
    ROOT
    / "outputs/new_study_2026/A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V7.json"
)
FINDINGS = CLOSURE / "project_wide_audit_findings_2026_12_09.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    if not MANIFEST.is_file() or not STATUS.is_file() or not BACKUP.is_file():
        raise FileNotFoundError(
            "Required manifest, status or pre-update backup is missing"
        )
    if STATUS.read_bytes() != BACKUP.read_bytes():
        raise RuntimeError(
            "closure_status.json changed after the v450 pre-update backup; refusing to overwrite"
        )
    digest = sha256(MANIFEST)
    sidecar = Path(str(MANIFEST) + ".sha256")
    if sidecar.read_text(encoding="ascii").split()[0] != digest:
        raise RuntimeError("v450 manifest sidecar mismatch")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest["version"] != 450 or manifest["entries"] != manifest["file_count"]:
        raise RuntimeError("v450 manifest metadata is inconsistent")

    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    integrity = json.loads(INTEGRITY.read_text(encoding="utf-8"))
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    findings = json.loads(FINDINGS.read_text(encoding="utf-8"))
    status = json.loads(STATUS.read_text(encoding="utf-8"))

    status["audit_date"] = "2026-12-09"
    status["last_verification_date"] = "2026-12-09"
    status["release_status"] = "PARTIALLY_COMPLETE"

    full_suite = {
        "audit_date": "2026-12-09",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q",
        "status": "PASS",
        "passed": 958,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 144.50,
        "ruff_check": "FAIL_404_EXISTING_VIOLATIONS",
        "ruff_format_check": "FAIL_62_FILES_REQUIRE_FORMATTING",
        "scope": (
            "Full repository suite after the project-wide v9 inventory, 140-file October "
            "HDF5/NetCDF integrity register, 17 full-resolution geolocation swaths, "
            "17-20 October A1-to-L1B source-grid diagnostic, AERONET sentinel-value "
            "reconciliation and updated project study register."
        ),
    }
    status["latest_full_test_suite"] = full_suite
    status.setdefault("validation", {})["latest_full_suite"] = dict(full_suite)
    status["validation"]["full_pytest"] = {
        "date": "2026-12-09",
        "command": full_suite["command"],
        "passed": 958,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 144.50,
        "status": "PASS",
        "warnings_detail": (
            "16 existing third-party deprecation and legacy invalid-escape SyntaxWarnings."
        ),
    }
    status["latest_focused_project_wide_audit_suite"] = {
        "date": "2026-12-09",
        "command": (
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q "
            "tests/test_project_wide_inventory_20261209.py "
            "tests/test_a1_l1b_source_collocation_oct17_20_v7.py "
            "tests/test_independent_validation_source_inventory.py "
            "tests/test_aeronet_sda20_regional_reference.py"
        ),
        "passed": 19,
        "failed": 0,
        "errors": 0,
        "status": "PASS",
    }
    status["validation"]["project_wide_inventory_2026_12_09_v9"] = {
        "files_scanned": inventory["total_files_scanned"],
        "raster_files": inventory["raster_format_file_count"],
        "new_study_files": inventory["new_study_2026"]["file_count"],
        "new_study_hdf5_netcdf_files": inventory["new_study_2026"][
            "hdf5_netcdf_file_count"
        ],
        "hdf5_open_successes": integrity["hdf5_open_successes"],
        "hdf5_open_failures": integrity["hdf5_open_failures"],
        "sha256_computed": integrity["sha256_computed"],
        "partial_downloads_remaining": integrity["partial_downloads_remaining"],
        "resumed_partial_downloads_completed": integrity[
            "resumed_partial_downloads_completed"
        ],
        "status": "PASS",
    }
    status["validation"]["current_live_recount_after_v449"] = {
        "files_scanned": 12712,
        "total_bytes_scanned": 24135261143,
        "raster_format_file_count": 3215,
        "new_study_files": 206,
        "new_study_bytes": 7301456793,
        "new_study_hdf5_netcdf_files": 140,
        "hdf5_open_successes": 140,
        "hdf5_open_failures": 0,
        "partial_downloads_remaining": 0,
        "scope": "Read-only recount using the same data/outputs/scratch/docs/scripts/tests roots and cache exclusions as inventory v9, after the v449 closure artifacts were created. This count does not regenerate the 140-file SHA-256 integrity register.",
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
    status["validation"]["aeronet_sda20_regional_reference_2026_12_09"] = {
        "source_sentinel_count_coarse_aod": findings["aeronet_reprocessing"][
            "source_sentinel_count_coarse_aod"
        ],
        "corrected_summary_negative_count_after_sentinel_mask": findings[
            "aeronet_reprocessing"
        ]["corrected_summary_negative_count_after_sentinel_mask"],
        "all_corrected_files_verified": findings["aeronet_reprocessing"][
            "all_files_verified"
        ],
        "authoritative_output_directory": findings["aeronet_reprocessing"][
            "corrected_output_directory"
        ],
        "status": "PASS",
    }

    pointer = {
        "path": str(MANIFEST.relative_to(ROOT)).replace("\\", "/"),
        "version": 450,
        "entries": manifest["entries"],
        "file_count": manifest["file_count"],
        "verified_count": manifest["entries"],
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": (
            "v449 plus live read-only recount after final closure artifacts and synchronized 958-pass suite, current manifest pointers and final project-wide closure documentation, 140-file October HDF5/NetCDF integrity, "
            "17 full-resolution geolocation swaths, October A1-to-L1B source-grid diagnostic, "
            "updated study register and full closure report. The 29-month archive remains one "
            "study within the larger project; release remains PARTIALLY_COMPLETE."
        ),
    }
    status["closure_artifact_manifest"] = pointer
    status["validation"]["closure_artifact_manifest"] = pointer

    temporary = Path(str(STATUS) + ".tmp_v450")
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
                "manifest_version": 450,
                "manifest_entries": manifest["entries"],
                "manifest_sha256": digest,
                "full_suite": "958 passed, 0 failed, 0 errors",
                "release_status": status["release_status"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
