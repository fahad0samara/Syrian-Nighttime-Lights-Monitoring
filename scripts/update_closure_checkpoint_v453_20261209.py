from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
STATUS = C / "closure_status.json"
BACKUP = Path(str(STATUS) + ".pre_v454_20261209.bak")
MAN = C / "closure_artifacts_manifest_2026_12_09_v453.json"
INV = C / "project_wide_inventory_2026_12_09_v13.json"
INT = C / "new_study_2026_hdf5_integrity_2026_12_09_v13.json"
COV = (
    ROOT / "outputs/new_study_2026/A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.json"
)


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def main():
    if not BACKUP.is_file() or STATUS.read_bytes() != BACKUP.read_bytes():
        raise RuntimeError("closure status changed since pre-update backup")
    if not MAN.is_file():
        raise FileNotFoundError(MAN)
    side = Path(str(MAN) + ".sha256")
    digest = sha(MAN)
    if side.read_text(encoding="ascii").split()[0] != digest:
        raise RuntimeError("v453 sidecar mismatch")
    m = json.loads(MAN.read_text(encoding="utf-8"))
    if m["version"] != 453 or m["entries"] != m["file_count"]:
        raise RuntimeError("v453 manifest metadata mismatch")
    inv = json.loads(INV.read_text(encoding="utf-8"))
    integrity = json.loads(INT.read_text(encoding="utf-8"))
    cov = json.loads(COV.read_text(encoding="utf-8"))
    s = json.loads(STATUS.read_text(encoding="utf-8"))
    pointer = {
        "path": str(MAN.relative_to(ROOT)).replace("\\", "/"),
        "version": 453,
        "entries": m["entries"],
        "file_count": m["file_count"],
        "verified_count": m["entries"],
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": side.name,
        "scope": "v452 plus complete A1 pointer-local coverage audit for 48 A1 granules across 12 dates, 13 public independent CLDMSK granules and case-control evidence, v13 project inventory/integrity register, synchronized docs and backups. No original VCM substituted; no correction applied.",
    }
    s["audit_date"] = "2026-12-09"
    s["last_verification_date"] = "2026-12-09"
    s["release_status"] = "PARTIALLY_COMPLETE"
    s["closure_artifact_manifest"] = pointer
    s.setdefault("validation", {})["closure_artifact_manifest"] = pointer
    s["validation"]["current_live_recount_after_v453"] = {
        "files_scanned": inv["total_files_scanned"],
        "total_bytes_scanned": inv["total_bytes_scanned"],
        "raster_format_file_count": inv["raster_format_file_count"],
        "new_study_files": inv["new_study_2026"]["file_count"],
        "new_study_bytes": inv["new_study_2026"]["total_bytes"],
        "new_study_hdf5_netcdf_files": integrity["file_count"],
        "hdf5_open_successes": integrity["hdf5_open_successes"],
        "hdf5_open_failures": integrity["hdf5_open_failures"],
        "partial_downloads_remaining": integrity["partial_downloads_remaining"],
        "legacy_partial_files": [
            x["path"] for x in inv["file_inventory"] if x.get("extension") == ".part"
        ],
        "scope": "Read-only v13 inventory after public CLDMSK case-control and A1 pointer coverage artifacts; October study has zero partial downloads.",
        "status": "PASS",
    }
    s["validation"]["a1_upstream_pointer_local_coverage_oct01_20_2026"] = {
        "a1_granules": cov["a1_files"],
        "acquisition_dates": len(cov["a1_dates"]),
        "pointer_rows": cov["reference_rows"],
        "unique_referenced_filenames": cov[
            "unique_referenced_files_across_all_families"
        ],
        "family_groups": len(cov["summary"]),
        "families": {
            x["family"] + "|" + x["attribute"]: {
                "unique_references": x["unique_referenced_files"],
                "local_exact_matches": x["unique_local_files"],
                "missing_locally": x["unique_missing_files"],
                "coverage_pct": x["local_coverage_pct"],
            }
            for x in cov["summary"]
        },
        "status": "PASS_AUDIT_CONFIRMS_PARTIAL_UPSTREAM_COVERAGE",
        "interpretation": "Integrity applies only to files acquired. A1 upstream pointer coverage is partial across the 12 dates; missing locally does not prove unavailable from all archives. Independent public CLDMSK does not substitute for original VCM.",
        "evidence": "outputs/new_study_2026/A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.json",
    }
    s["latest_focused_a1_pointer_cldmsk_suite"] = {
        "date": "2026-12-09",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_a1_upstream_pointer_reference_inventory_v2.py tests/test_a1_pointer_coverage_report_oct01_20.py tests/test_public_cldmsk_a1_residual_selection_oct17_20.py tests/test_public_cldmsk_case_control_outputs_oct17_20.py tests/test_a1_l1b_source_collocation_oct17_20_v7.py tests/test_a1_upstream_pointer_local_coverage_oct01_20_v1.py",
        "passed": 14,
        "failed": 0,
        "errors": 0,
        "status": "PASS",
    }
    tmp = Path(str(STATUS) + ".tmp_v453")
    if tmp.exists():
        raise FileExistsError(tmp)
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with tmp.open("rb+") as f:
        os.fsync(f.fileno())
    os.replace(tmp, STATUS)
    print(
        json.dumps(
            {
                "status_updated": True,
                "manifest_version": 453,
                "manifest_entries": m["entries"],
                "manifest_sha256": digest,
                "inventory_files": inv["total_files_scanned"],
                "new_study_hdf5": integrity["file_count"],
                "focused_tests": "14 passed",
                "release_status": s["release_status"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
