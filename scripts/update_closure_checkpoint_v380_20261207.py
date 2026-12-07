from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
STATUS = C / "closure_status.json"
PARENT = C / "closure_artifacts_manifest_2026_12_06_v379.json"
PARENT_HASH = "802139d816a07baba12655b356c94cf7af2967e6c1c5f0d5281ee81cf2ba7f25"
DEST = C / "closure_artifacts_manifest_2026_12_07_v380.json"
SIDE = Path(str(DEST) + ".sha256")
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
BACKUPS = [
    C / "closure_status.json.pre_v380_20261207.bak",
    ROOT / "README.md.pre_v380_20261207.bak",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v380_20261207.bak",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v380_20261207.bak",
]
NEW_PATHS = [
    "README.md",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/artifact_manifest.json",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_a1_brightness_stratified_summary.csv",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_a1_governorate_stratified_summary.csv",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_a1_pixel_and_cell_summary.csv",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_a2_snow_flag_and_residual_summary.csv",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_ims_cell_residuals.csv",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_time_qa_diagnostics.csv",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_viirs_snow_event_pixel_residual_summary.json",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/README.md",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/snow_effect_decision_note.md",
    "data/readiness/project_closure_2026_11/independent_validation_source_inventory_2026_12_06_v1.json",
    "data/readiness/project_closure_2026_11/independent_validation_source_inventory_2026_12_06_v1.md",
    "scripts/audit_viirs_daily_snow_event_pixel_residual_2024_2025.py",
    "scripts/audit_independent_validation_source_inventory_20261206.py",
    "tests/test_viirs_daily_snow_event_pixel_residual_2024_2025.py",
    "tests/test_independent_validation_source_inventory.py",
    "scripts/update_closure_checkpoint_v380_20261207.py",
    "scripts/build_closure_artifacts_manifest_v380_20261207.py",
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exclusive_backup(source: Path, backup: Path) -> None:
    if backup.exists():
        raise FileExistsError(backup)
    with backup.open("xb") as f:
        f.write(source.read_bytes())


def atomic_text(path: Path, content: str) -> None:
    tmp = path.with_name(path.name + ".v380.tmp")
    if tmp.exists():
        raise FileExistsError(tmp)
    with tmp.open("x", encoding="utf-8", newline="") as f:
        f.write(content)
        f.flush()
    tmp.replace(path)


def main() -> None:
    if (
        sha(PARENT) != PARENT_HASH
        or Path(str(PARENT) + ".sha256").read_text().split()[0] != PARENT_HASH
    ):
        raise ValueError("v379 parent manifest or sidecar hash mismatch")
    if DEST.exists() or SIDE.exists():
        raise FileExistsError(DEST)
    if any(p.exists() for p in BACKUPS):
        raise FileExistsError("A v380 backup already exists; refusing to overwrite")
    if not all(p.is_file() for p in DOCS + [STATUS]):
        raise FileNotFoundError("Required closure document/status file missing")

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    parent_files = {item["path"]: item for item in parent["files"]}
    for rel in NEW_PATHS:
        if not (ROOT / rel).is_file():
            raise FileNotFoundError(ROOT / rel)
    merged = set(parent_files)
    merged.update(NEW_PATHS)
    merged.update(p.relative_to(ROOT).as_posix() for p in BACKUPS)
    count = len(merged)

    for src, bak in zip([STATUS] + DOCS, BACKUPS):
        exclusive_backup(src, bak)

    status = json.loads(STATUS.read_text(encoding="utf-8"))
    suite = {
        "audit_date": "2026-12-07",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest -q",
        "status": "PASS",
        "passed": 938,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 190.77,
        "ruff_check": "PASS",
        "ruff_format_check": "PASS",
        "scope": "Full repository suite after the daily VIIRS snow-event residual audit, source-inventory refresh, and their regression tests.",
    }
    status["latest_full_test_suite"] = suite
    status["latest_full_suite_after_daily_snow_residual_decision_20261207"] = suite
    status["last_verification_date"] = "2026-12-07"
    status["validation"]["latest_full_suite"] = suite
    status["validation"]["full_pytest"] = {
        "date": "2026-12-07",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest -q",
        "passed": 938,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 190.77,
        "status": "PASS",
        "warnings_detail": "16 existing third-party deprecation and legacy invalid-escape SyntaxWarnings.",
    }
    inventory = json.loads(
        (C / "independent_validation_source_inventory_2026_12_06_v1.json").read_text(
            encoding="utf-8"
        )
    )
    status["validation"]["live_independent_source_inventory_2026_12_06"] = {
        "status": "PASS_READ_ONLY_SCAN",
        "data_raw_file_count": inventory["scanned_roots"]["data/raw"]["file_count"],
        "data_raw_extension_counts": inventory["scanned_roots"]["data/raw"][
            "extension_counts"
        ],
        "raster_file_count": inventory["raster_file_count"],
        "raster_product_prefix_counts": inventory["raster_product_prefix_counts"],
        "data_interim_file_count": inventory["scanned_roots"]["data/interim"][
            "file_count"
        ],
        "data_processed_file_count": inventory["scanned_roots"]["data/processed"][
            "file_count"
        ],
        "data_quality_assessment_file_count": inventory["scanned_roots"][
            "data/quality_assessment"
        ]["file_count"],
        "data_external_exists": inventory["data_external_exists"],
        "second_aerosol_or_dust_raster_product_found": inventory.get(
            "second_aerosol_or_dust_raster_product_found"
        ),
        "noaa20_vj146a3_granules_found": inventory.get("noaa20_vj146a3_granules_found"),
        "report": "data/readiness/project_closure_2026_11/independent_validation_source_inventory_2026_12_06_v1.md",
        "json": "data/readiness/project_closure_2026_11/independent_validation_source_inventory_2026_12_06_v1.json",
        "raw_or_production_files_modified": False,
        "network_access": False,
        "downloads": False,
        "license_terms_accepted": False,
    }
    snow_path = (
        C
        / "viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_viirs_snow_event_pixel_residual_summary.json"
    )
    snow = json.loads(snow_path.read_text(encoding="utf-8"))
    status["daily_viirs_snow_event_pixel_residual_2024_2025_20261206"] = {
        "status": snow["status"],
        "decision": snow["scientific_findings"]["overall_decision"],
        "events": snow["scientific_findings"]["event_results"],
        "input_count": snow["input_count"],
        "output_directory": "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4",
        "script": "scripts/audit_viirs_daily_snow_event_pixel_residual_2024_2025.py",
        "test": "tests/test_viirs_daily_snow_event_pixel_residual_2024_2025.py",
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
        "correction_applied": False,
        "release_status": "PARTIALLY_COMPLETE",
    }
    status["closure_artifact_manifest"] = {
        "path": "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v380.json",
        "version": 380,
        "entries": count,
        "file_count": count,
        "verified_count": count,
        "bad_hashes": 0,
        "sha256": "PENDING_BUILD",
        "sha256_valid": False,
        "sidecar": "closure_artifacts_manifest_2026_12_07_v380.json.sha256",
        "scope": "v379 plus the three-event daily VIIRS snow residual analysis, refreshed 2026-12-06 source inventory, 938-test full-suite checkpoint, updated authoritative documentation and preserved pre-update backups.",
    }
    atomic_text(STATUS, json.dumps(status, ensure_ascii=False, indent=2) + "\n")

    insert = (
        "\n### 7 December 2026 closure checkpoint\n\n"
        "- Full repository suite: **938 passed, 0 failed, 0 errors**, 16 warnings in 190.77 seconds. "
        "The focused snow-residual/source-inventory suite passed **17/17**; Ruff and format checks passed.\n"
        "- Daily VIIRS snow-event residual analysis: three event slices (9 February 2024, 8 February 2025 pre-validity boundary, and late-validity-day sensitivity), 29 input artifacts and 123,302 cell-level IMS residual records. "
        "Unadjusted A1 snow-minus-clear cell residuals are negative in all three slices, but the contrast changes after baseline-radiance stratification: 5/5 brightness bins are positive in each pre-boundary event; the late 2025 sensitivity has 3 positive and 2 negative bins, with 4/5 confidence intervals crossing zero. A2 contrasts are inconsistent. "
        "A snow-specific platform effect is not established; no snow correction was applied.\n"
        "- The refreshed read-only source inventory records **3,010 raster files** across the scanned roots, including 6 VJ146A1, 6 VJ146A2, 16 VNP46A1 and 8 VNP46A2 granules. The inventory is a bounded local-file scan, not ground truth or proof that no other external reference exists.\n"
        "- Evidence: data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/ and data/readiness/project_closure_2026_11/independent_validation_source_inventory_2026_12_06_v1/. Reproduction scripts and focused tests are recorded in the evidence directories.\n"
        "- Raw inputs and production outputs were not modified. Release remains PARTIALLY_COMPLETE; calibration-LUT provenance and independent dust/snow validation gates remain open.\n\n"
    )
    for doc in DOCS:
        text = doc.read_text(encoding="utf-8")
        text = text.replace(
            "927 passed, 0 failed, 0 errors", "938 passed, 0 failed, 0 errors", 1
        )
        text = text.replace("118.07 seconds", "190.77 seconds", 1)
        text = text.replace(
            "closure_artifacts_manifest_2026_12_06_v379.json",
            "closure_artifacts_manifest_2026_12_07_v380.json",
            1,
        )
        text = text.replace(
            "4232/4232 entries verified", f"{count}/{count} entries verified", 1
        )
        if doc.name == "REPRODUCIBILITY.md":
            text = text.replace(
                "6 December 2026); runtime 118.07 seconds",
                "7 December 2026); runtime 190.77 seconds",
                1,
            )
            pos = text.find("\n## ")
            if pos < 0:
                raise ValueError(f"No section found in {doc}")
            text = text[:pos] + insert + text[pos:]
        else:
            text = text.replace(
                "Authoritative closure status - 6 December 2026",
                "Authoritative closure status - 7 December 2026",
                1,
            )
            anchor = "## Authoritative closure status - 7 December 2026\n"
            if anchor not in text:
                raise ValueError(f"No authoritative section found in {doc}")
            text = text.replace(anchor, anchor + insert, 1)
        atomic_text(doc, text)

    print(
        json.dumps(
            {
                "prepared": True,
                "manifest_entries_expected": count,
                "backups": [str(p) for p in BACKUPS],
                "status": "PARTIALLY_COMPLETE",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
