"""Build the authoritative local closure manifest v446 for 9 December 2026."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_09_v445.json"
OUTPUT = CLOSURE / "closure_artifacts_manifest_2026_12_09_v446.json"
STATUS = CLOSURE / "closure_status.json"

INCLUDED = [
    "scripts/finalize_authoritative_manifest_v446_20261209.py",
    "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_09_v445.json",
    "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_09_v445.json.sha256",
    "scripts/finalize_authoritative_manifest_v446_20261209.py",
    "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_09_v445.json",
    "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_09_v445.json.sha256",
    "scripts/finalize_authoritative_manifest_v446_20261209.py",
    "scripts/audit_project_wide_inventory_20261209_v3.py",
    "scripts/audit_project_wide_inventory_20261209_v4.py",
    "scripts/audit_project_wide_inventory_20261209_v5.py",
    "scripts/audit_project_wide_inventory_20261209_v6.py",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v3.json",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v3.md",
    "data/readiness/project_closure_2026_11/new_study_2026_hdf5_integrity_2026_12_09_v3.json",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v4.json",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v4.md",
    "data/readiness/project_closure_2026_11/new_study_2026_hdf5_integrity_2026_12_09_v4.json",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v5.json",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v5.md",
    "data/readiness/project_closure_2026_11/new_study_2026_hdf5_integrity_2026_12_09_v5.json",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v6.json",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v6.md",
    "data/readiness/project_closure_2026_11/new_study_2026_hdf5_integrity_2026_12_09_v6.json",
    "docs/PROJECT_STUDY_REGISTER_2026_12_09.md",
    "outputs/new_study_2026/README.md",
    "outputs/new_study_2026/DAILY_A2_ACQUISITION_STATUS_2026_12_08.md",
    "outputs/new_study_2026/UPSTREAM_A1_OCT01_08_FINDINGS.md",
    "outputs/new_study_2026/A1_OCT17_20_STAGE_REPORT.md",
    "outputs/new_study_2026/A1_OCT17_20_L1B_ACQUISITION_PROGRESS.json",
    "outputs/new_study_2026/download_a1_l1b_dnb_swaths_oct17_20_parallel.py",
    "data/raw/new_study_2026/upstream_l1b_dnb_swaths/UPSTREAM_L1B_DNB_SWATH_ACQUISITION_MANIFEST_OCT17_20.json",
    "data/readiness/project_closure_2026_11/project_wide_audit_findings_2026_12_09.json",
    "data/readiness/project_closure_2026_11/project_wide_audit_findings_2026_12_09.md",
    "tests/test_project_wide_inventory_20261209.py",
    "tests/test_independent_validation_source_inventory.py",
    "docs/release_candidate_2026_11/ISSUE871_COLLECTION2_LINEAGE_DECISION_2026_12_08.md",
    "data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_07.md",
    "README.md",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    "scripts/finalize_authoritative_manifest_v446_20261209.py",
    "tests/test_snpp_issue871_collection2_lineage_decision_20261208.py",
    "scripts/audit_project_wide_inventory_20261209.py",
    "scripts/audit_project_wide_inventory_20261209_v2.py",
    "scripts/audit_independent_validation_source_inventory_20261206.py",
    "tests/test_independent_validation_source_inventory.py",
    "tests/test_release_candidate_delivery_lineage.py",
    "tests/test_project_wide_inventory_20261209.py",
    "tests/test_current_closure_status_docs.py",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v1.json",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v1.md",
    "data/readiness/project_closure_2026_11/new_study_2026_hdf5_integrity_2026_12_09.json",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v2.json",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v2.md",
    "data/readiness/project_closure_2026_11/new_study_2026_hdf5_integrity_2026_12_09_v2.json",
    "data/readiness/project_closure_2026_11/project_wide_audit_findings_2026_12_09.json",
    "data/readiness/project_closure_2026_11/project_wide_audit_findings_2026_12_09.md",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_write(path: Path, payload: bytes) -> None:
    temporary = path.with_name(path.name + ".v446.tmp")
    temporary.write_bytes(payload)
    os.replace(temporary, path)


def main() -> None:
    parent_sidecar = Path(str(PARENT) + ".sha256")
    parent_digest = sha256(PARENT)
    if parent_digest != parent_sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v445 parent sidecar mismatch")
    if OUTPUT.exists() or Path(str(OUTPUT) + ".sha256").exists():
        raise FileExistsError(
            "Refusing to overwrite an existing v446 manifest or sidecar"
        )

    parent = json.loads(PARENT.read_text(encoding="utf-8-sig"))
    index = {item["path"]: dict(item) for item in parent["files"]}
    for relative in INCLUDED:
        path = ROOT / relative
        if not path.is_file():
            raise RuntimeError(f"missing artifact: {relative}")
        index[relative] = {
            "path": relative,
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path),
        }

    files = [index[key] for key in sorted(index)]
    if len({item["path"] for item in files}) != len(files):
        raise RuntimeError("duplicate paths in manifest")
    for item in files:
        relative = Path(item["path"])
        if relative.is_absolute():
            raise RuntimeError("absolute path remains")
        path = ROOT / relative
        if (
            not path.is_file()
            or path.stat().st_size != item["size_bytes"]
            or sha256(path) != item["sha256"]
        ):
            raise RuntimeError(f"artifact verification failed: {item['path']}")

    note = (
        "v445 plus 9 December 2026 project-wide local inventory, October 2026 "
        "HDF5/NetCDF integrity register, AERONET/OSM/GHSL and snow-data integrity "
        "findings, refreshed source inventory tests and current release documentation. "
        "The 29-month archive remains one study within the larger project; release "
        "remains PARTIALLY_COMPLETE. Raw and production data are not included in this "
        "closure evidence manifest unless explicitly listed."
    )
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 446,
        "entries": len(files),
        "file_count": len(files),
        "files": files,
        "note": note,
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": parent_digest,
            "entries": parent["entries"],
        },
    }
    payload = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode(
        "utf-8"
    )
    atomic_write(OUTPUT, payload)
    digest = sha256(OUTPUT)
    sidecar = Path(str(OUTPUT) + ".sha256")
    atomic_write(sidecar, f"{digest}  {OUTPUT.name}\n".encode("ascii"))

    status = json.loads(STATUS.read_text(encoding="utf-8-sig"))
    record = {
        "path": OUTPUT.relative_to(ROOT).as_posix(),
        "version": 446,
        "entries": len(files),
        "file_count": len(files),
        "verified_count": len(files),
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": note,
    }
    status["closure_artifact_manifest"] = record
    status.setdefault("validation", {})["closure_artifact_manifest"] = dict(record)
    atomic_write(
        STATUS,
        (json.dumps(status, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    )

    if sha256(OUTPUT) != sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v446 sidecar mismatch")
    final_status = json.loads(STATUS.read_text(encoding="utf-8-sig"))
    if (
        final_status["closure_artifact_manifest"]
        != final_status["validation"]["closure_artifact_manifest"]
        or final_status.get("release_status") != "PARTIALLY_COMPLETE"
    ):
        raise RuntimeError("closure status pointer mismatch")
    for item in files:
        path = ROOT / item["path"]
        if (
            not path.is_file()
            or path.stat().st_size != item["size_bytes"]
            or sha256(path) != item["sha256"]
        ):
            raise RuntimeError(f"post-publication mismatch: {item['path']}")

    print(
        json.dumps(
            {
                "version": 446,
                "entries": len(files),
                "new_or_refreshed_paths": len(INCLUDED),
                "unique_paths": len({item["path"] for item in files}),
                "absolute_paths": sum(
                    Path(item["path"]).is_absolute() for item in files
                ),
                "bad_hashes": 0,
                "sha256": digest,
                "sidecar_valid": True,
                "parent_v445_valid": sha256(PARENT) == parent_digest,
                "status_pointers_equal": True,
                "release_status": final_status.get("release_status"),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
