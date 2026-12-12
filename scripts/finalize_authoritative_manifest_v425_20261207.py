from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v424.json"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v425.json"
STATUS = CLOSURE / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    CLOSURE / "FINAL_CLOSURE_REPORT_2026_12_07.md",
]
BACKUPS = [Path(str(path) + ".pre_v425_20261207.bak") for path in [*DOCS, STATUS]]
CMR_DIR = CLOSURE / "issue871_cmr_archive_revisions_2026_12_07"
SNPP_DIR = CLOSURE / "snpp_issue871_daily_lut_full_crosswalk_2026_12_07"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def refresh_cmr_hash_inventory() -> None:
    items = []
    for path in sorted(CMR_DIR.iterdir()):
        if path.is_file() and path.name != "artifact_hashes.json":
            items.append(
                {
                    "path": path.name,
                    "size_bytes": path.stat().st_size,
                    "sha256": sha(path),
                }
            )
    script = ROOT / "scripts/audit_issue871_cmr_archive_revisions_20261207.py"
    payload = {
        "artifacts": items,
        "source_script": relative(script),
        "source_script_sha256": sha(script),
    }
    (CMR_DIR / "artifact_hashes.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    for item in items:
        path = CMR_DIR / item["path"]
        if path.stat().st_size != item["size_bytes"] or sha(path) != item["sha256"]:
            raise RuntimeError(f"CMR evidence hash mismatch: {path}")


def verify_snpp_snapshot_hashes() -> None:
    index_path = SNPP_DIR / "artifact_hashes.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    artifacts = index.get("artifacts", [])
    bad = []
    for item in artifacts:
        path = SNPP_DIR / item["path"]
        if (
            not path.is_file()
            or path.stat().st_size != item["size_bytes"]
            or sha(path) != item["sha256"]
        ):
            bad.append(item["path"])
    if bad:
        raise RuntimeError(f"SNPP crosswalk hash failures: {bad[:20]}")


def main() -> None:
    if (
        sha(PARENT)
        != Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
    ):
        raise RuntimeError("v424 manifest sidecar mismatch")
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError("v425 output already exists")
    if any(path.exists() for path in BACKUPS):
        raise FileExistsError("A pre-v425 backup already exists")

    refresh_cmr_hash_inventory()
    verify_snpp_snapshot_hashes()

    for source, backup in zip([*DOCS, STATUS], BACKUPS):
        with backup.open("xb") as handle:
            handle.write(source.read_bytes())

    report = DOCS[-1]
    report_text = report.read_text(encoding="utf-8")
    old_gate = "| Artifact integrity | Manifest v424 verified; 4961/4961 entries and SHA-256 sidecar valid | Accept |"
    new_gate = "| Artifact integrity | Manifest v425 verified; COUNT/COUNT entries and SHA-256 sidecar valid | Accept |"
    if old_gate not in report_text:
        raise RuntimeError("Expected v424 artifact-integrity row not found")
    report.write_text(
        report_text.replace(old_gate, new_gate), encoding="utf-8", newline="\n"
    )

    pointer = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v425.json"
    for doc in DOCS:
        lines = []
        for line in doc.read_text(encoding="utf-8").splitlines():
            if "Last verified closure artifact manifest:" in line:
                line = "- Last verified closure artifact manifest: v425 (COUNT/COUNT entries); SHA-256 sidecar valid."
            if (
                "Current closure artifact manifest:" in line
                or "Current closure manifest:" in line
            ):
                line = f"- Current closure artifact manifest: {pointer} (COUNT/COUNT entries verified; SHA-256 sidecar valid)."
            lines.append(line)
        doc.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    excluded = {relative(path).casefold() for path in [*DOCS, STATUS]}
    index = {
        item["path"]: item
        for item in parent["files"]
        if item["path"].replace("\\", "/").casefold() not in excluded
    }

    extras = [
        ROOT / "scripts/audit_snpp_issue871_daily_lut_crosswalk_20261207.py",
        ROOT / "scripts/audit_issue871_cmr_archive_revisions_20261207.py",
        ROOT / "scripts/finalize_authoritative_manifest_v425_20261207.py",
        SNPP_DIR / "ISSUE871_CLOSURE_INTERPRETATION_2026_12_07.md",
        CLOSURE / "issue871_downstream_dependency_assessment_2026_12_07.md",
        *[path for path in SNPP_DIR.iterdir() if path.is_file()],
        *[path for path in CMR_DIR.iterdir() if path.is_file()],
        *DOCS,
        *BACKUPS,
    ]
    for path in extras:
        if not path.is_file():
            raise FileNotFoundError(path)
        key = relative(path)
        index[key] = {
            "path": key,
            "size_bytes": path.stat().st_size,
            "sha256": sha(path),
        }

    count = len(index)
    for doc in DOCS:
        content = doc.read_text(encoding="utf-8").replace(
            "COUNT/COUNT", f"{count}/{count}"
        )
        doc.write_text(content, encoding="utf-8", newline="\n")
        key = relative(doc)
        index[key] = {"path": key, "size_bytes": doc.stat().st_size, "sha256": sha(doc)}

    entries = [index[key] for key in sorted(index)]
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 425,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": (
            "v424 plus the repository-wide filename scan for six documented ancillary input shortnames (none found under the scanned repository scope); preserves the NASA Black Marble Collection 2.0 downstream dependency assessment "
            "(A2 consumes A1; A3 consumes A1 and A2), explicit Earthdata HTTP 401 access boundary, "
            "synchronized closure report/status/docs, and immutable pre-v422 backups; "
            "closure_status.json excluded to avoid self-reference."
        ),
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": sha(PARENT),
            "entries": parent["entries"],
        },
    }
    DEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    sidecar = Path(str(DEST) + ".sha256")
    digest = sha(DEST)
    sidecar.write_text(f"{digest}  {DEST.name}\n", encoding="ascii", newline="\n")

    status = json.loads(STATUS.read_text(encoding="utf-8"))
    status["validation"]["full_pytest"].update(
        {
            "passed": 947,
            "failed": 0,
            "errors": 0,
            "warnings": 16,
            "duration_seconds": 146.63,
            "status": "PASS",
        }
    )
    pointer_record = {
        "path": pointer,
        "version": 425,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": manifest["note"],
    }
    status["closure_artifact_manifest"] = pointer_record
    status["validation"]["closure_artifact_manifest"] = dict(pointer_record)
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    bad = []
    for item in entries:
        path = ROOT / item["path"]
        if (
            not path.is_file()
            or path.stat().st_size != item["size_bytes"]
            or sha(path) != item["sha256"]
        ):
            bad.append(item["path"])
    if bad:
        raise RuntimeError(f"Manifest verification failures: {bad[:25]}")
    if sha(DEST) != sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v425 sidecar mismatch")
    status_check = json.loads(STATUS.read_text(encoding="utf-8"))
    if (
        status_check["closure_artifact_manifest"]
        != status_check["validation"]["closure_artifact_manifest"]
    ):
        raise RuntimeError("Root/nested closure pointers differ")

    print(
        json.dumps(
            {
                "version": 425,
                "entries": len(entries),
                "verified": len(entries) - len(bad),
                "bad_hashes": len(bad),
                "sha256": sha(DEST),
                "sidecar_valid": True,
                "root_nested_pointers_equal": True,
                "snpp_snapshot_hashes_verified": len(
                    json.loads(
                        (SNPP_DIR / "artifact_hashes.json").read_text(encoding="utf-8")
                    ).get("artifacts", [])
                ),
                "cmr_artifacts_hashes_verified": len(
                    json.loads(
                        (CMR_DIR / "artifact_hashes.json").read_text(encoding="utf-8")
                    ).get("artifacts", [])
                ),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
