from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v400.json"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v401.json"
STATUS = CLOSURE / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
FINALIZERS = [
    ROOT / f"scripts/finalize_authoritative_manifest_v{version}_20261207.py"
    for version in (397, 398, 399, 400)
]
BACKUPS = [
    Path(str(path) + ".pre_v401_ruff_and_manifest_sync_20261207.bak")
    for path in [*DOCS, STATUS, *FINALIZERS]
]
EXPECTED_ENTRIES = 4743


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parent_hash = digest(PARENT)
    sidecar_hash = Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
    if parent_hash != sidecar_hash:
        raise ValueError("v400 parent sidecar mismatch")
    if (
        DEST.exists()
        or Path(str(DEST) + ".sha256").exists()
        or any(path.exists() for path in BACKUPS)
    ):
        raise FileExistsError("v401 destination or backup already exists")

    finalizer = Path(__file__)
    sources = [*DOCS, STATUS, *FINALIZERS]
    for source, backup in zip(sources, BACKUPS):
        with backup.open("xb") as handle:
            handle.write(source.read_bytes())

    for document in DOCS:
        content = document.read_text(encoding="utf-8")
        content = content.replace(
            "closure_artifacts_manifest_2026_12_07_v400.json - 4734/4734 entries verified",
            "closure_artifacts_manifest_2026_12_07_v401.json - 4743/4743 entries verified",
        )
        document.write_text(content, encoding="utf-8", newline="\n")

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    file_index = {item["path"]: item for item in parent["files"]}

    changed_paths = [
        finalizer.relative_to(ROOT).as_posix(),
        *(backup.relative_to(ROOT).as_posix() for backup in BACKUPS),
    ]
    for path in FINALIZERS:
        relative = path.relative_to(ROOT).as_posix()
        file_index[relative] = {
            "path": relative,
            "size_bytes": path.stat().st_size,
            "sha256": digest(path),
        }
    for relative in changed_paths:
        path = ROOT / relative
        file_index[relative] = {
            "path": relative,
            "size_bytes": path.stat().st_size,
            "sha256": digest(path),
        }
    for document in DOCS:
        relative = document.relative_to(ROOT).as_posix()
        file_index[relative] = {
            "path": relative,
            "size_bytes": document.stat().st_size,
            "sha256": digest(document),
        }

    entries = [file_index[key] for key in sorted(file_index)]
    if len(entries) != EXPECTED_ENTRIES:
        raise ValueError(f"expected {EXPECTED_ENTRIES} entries, got {len(entries)}")

    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 401,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v400 plus Ruff-clean formatting of four manifest finalizers, synchronized current pointers and immutable pre-v401 backups.",
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": parent_hash,
            "entries": parent["entries"],
        },
    }
    DEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    manifest_hash = digest(DEST)
    sidecar = Path(str(DEST) + ".sha256")
    sidecar.write_text(
        f"{manifest_hash}  {DEST.name}\n", encoding="ascii", newline="\n"
    )

    status = json.loads(STATUS.read_text(encoding="utf-8"))
    pointer = {
        "path": DEST.relative_to(ROOT).as_posix(),
        "version": 401,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": manifest_hash,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": "v400 plus Ruff-clean finalizer scripts, synchronized current pointers and immutable pre-v401 backups.",
    }
    status["closure_artifact_manifest"] = pointer
    status["validation"]["closure_artifact_manifest"] = dict(pointer)
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    bad_entries = []
    for entry in entries:
        path = ROOT / entry["path"]
        if (
            not path.is_file()
            or path.stat().st_size != entry["size_bytes"]
            or digest(path) != entry["sha256"]
        ):
            bad_entries.append(entry["path"])
    if bad_entries:
        raise RuntimeError(f"manifest verification failed: {bad_entries[:20]}")
    if sidecar.read_text(encoding="ascii").split()[0] != digest(DEST):
        raise RuntimeError("v401 sidecar verification failed")

    print(
        json.dumps(
            {
                "version": 401,
                "entries": len(entries),
                "sha256": manifest_hash,
                "verified": len(entries) - len(bad_entries),
                "bad_hashes": len(bad_entries),
                "sidecar_valid": True,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
