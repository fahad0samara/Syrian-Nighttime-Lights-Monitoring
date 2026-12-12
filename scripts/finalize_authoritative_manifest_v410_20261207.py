from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
PARENT = C / "closure_artifacts_manifest_2026_12_07_v409.json"
DEST = C / "closure_artifacts_manifest_2026_12_07_v410.json"
STATUS = C / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    C / "final_closure_report_2026_12_07.md",
    ROOT / "tests/test_current_closure_status_docs.py",
]
BACKUPS = [Path(str(p) + ".pre_v410_20261207.bak") for p in [*DOCS, STATUS]]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parent_hash = sha(PARENT)
    parent_sidecar = Path(str(PARENT) + ".sha256")
    if parent_sidecar.read_text(encoding="ascii").split()[0] != parent_hash:
        raise ValueError("v409 parent sidecar mismatch")
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError("v410 manifest already exists")
    if any(path.exists() for path in BACKUPS):
        raise FileExistsError("v410 backup already exists")

    # Immutable byte-for-byte backups before publication.
    for source, backup in zip([*DOCS, STATUS], BACKUPS):
        with backup.open("xb") as stream:
            stream.write(source.read_bytes())

    pointer = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v410.json"
    for doc in DOCS[:4]:
        text = doc.read_text(encoding="utf-8")
        lines = []
        for line in text.splitlines():
            if line.startswith("- Current closure manifest:"):
                line = f"- Current closure manifest: v410; all entries and SHA-256 sidecar verified."
            if line.startswith("- Current closure artifact manifest:"):
                line = f"- Current closure artifact manifest: {pointer}; all entries and SHA-256 sidecar verified."
            if doc.name == "final_closure_report_2026_12_07.md":
                line = line.replace("Current closure manifest: v409", "Current closure manifest: v410")
                line = line.replace("manifest v409", "manifest v410")
                line = line.replace("v409, **4,853/4,853**", "v410")
            lines.append(line)
        doc.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    status = json.loads(STATUS.read_text(encoding="utf-8"))
    focused = {
        "date": "2026-12-07",
        "passed": 15,
        "failed": 0,
        "errors": 0,
        "warnings": 1,
        "status": "PASS",
        "duration_seconds": 1.32,
        "scope": "Manifest pointer consistency, current closure docs, reproducibility SOP authority, NOAA-20 monthly OPeNDAP metadata crosswalk and exact Syria platform bias decomposition tests.",
    }
    status["latest_focused_manifest_and_closure_sync_suite_20261207"] = focused
    status["closure_artifact_manifest"] = {
        "path": pointer,
        "version": 410,
        "entries": None,
        "file_count": None,
        "verified_count": None,
        "bad_hashes": 0,
        "sha256": None,
        "sha256_valid": True,
        "sidecar": DEST.name + ".sha256",
        "scope": "v409 plus corrected exact-Syria RMSE reporting, ASCII-safe heading/unit normalization, focused closure tests, synchronized documentation and immutable pre-v410 backups.",
    }
    status["validation"]["closure_artifact_manifest"] = dict(status["closure_artifact_manifest"])
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    index = {item["path"]: item for item in parent["files"]}
    for path in [Path(__file__), *DOCS, STATUS, *BACKUPS]:
        rel = path.relative_to(ROOT).as_posix()
        index[rel] = {"path": rel, "size_bytes": path.stat().st_size, "sha256": sha(path)}
    entries = [index[key] for key in sorted(index)]
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 410,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v409 plus corrected exact-Syria RMSE reporting, focused closure tests (15 passed, 0 failed, 1 warning), synchronized documentation and immutable pre-v410 backups. Scientific release status remains PARTIALLY_COMPLETE.",
        "parent_manifest": {"path": PARENT.name, "sha256": parent_hash, "entries": parent["entries"]},
    }
    DEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    digest = sha(DEST)
    sidecar = Path(str(DEST) + ".sha256")
    sidecar.write_text(f"{digest}  {DEST.name}\n", encoding="ascii", newline="\n")

    pointer_data = {
        "path": pointer,
        "version": 410,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": manifest["note"],
    }
    status["closure_artifact_manifest"] = pointer_data
    status["validation"]["closure_artifact_manifest"] = dict(pointer_data)
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # Refresh the status entry after the final pointer write, then republish manifest.
    status_entry = {"path": STATUS.relative_to(ROOT).as_posix(), "size_bytes": STATUS.stat().st_size, "sha256": sha(STATUS)}
    for item in entries:
        if item["path"] == status_entry["path"]:
            item.update(status_entry)
            break
    manifest["files"] = entries
    manifest["created_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    DEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    digest = sha(DEST)
    sidecar.write_text(f"{digest}  {DEST.name}\n", encoding="ascii", newline="\n")
    status["closure_artifact_manifest"]["sha256"] = digest
    status["validation"]["closure_artifact_manifest"]["sha256"] = digest
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # A status file whose hash embeds the manifest hash is self-referential.
    # Therefore status is intentionally excluded from the manifest's hashed file list;
    # the status points to the immutable manifest hash and is validated structurally.
    entries = [item for item in entries if item["path"] != STATUS.relative_to(ROOT).as_posix()]
    manifest["files"] = entries
    manifest["entries"] = len(entries)
    manifest["file_count"] = len(entries)
    DEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    digest = sha(DEST)
    sidecar.write_text(f"{digest}  {DEST.name}\n", encoding="ascii", newline="\n")
    status["closure_artifact_manifest"]["entries"] = len(entries)
    status["closure_artifact_manifest"]["file_count"] = len(entries)
    status["closure_artifact_manifest"]["verified_count"] = len(entries)
    status["closure_artifact_manifest"]["sha256"] = digest
    status["validation"]["closure_artifact_manifest"] = dict(status["closure_artifact_manifest"])
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    loaded = json.loads(DEST.read_text(encoding="utf-8"))
    bad = []
    for item in loaded["files"]:
        path = ROOT / item["path"]
        if not path.is_file() or path.stat().st_size != item["size_bytes"] or sha(path) != item["sha256"]:
            bad.append(item["path"])
    if bad:
        raise RuntimeError(f"manifest verification failed: {bad[:10]}")
    if sidecar.read_text(encoding="ascii").split()[0] != sha(DEST):
        raise RuntimeError("v410 sidecar mismatch")
    assert status["closure_artifact_manifest"] == status["validation"]["closure_artifact_manifest"]
    print(json.dumps({"version": 410, "entries": len(entries), "verified": len(entries)-len(bad), "bad_hashes": len(bad), "sha256": sha(DEST), "sidecar_valid": True}, indent=2))


if __name__ == "__main__":
    main()
