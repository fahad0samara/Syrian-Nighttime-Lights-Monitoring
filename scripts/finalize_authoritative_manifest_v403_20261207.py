from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v402.json"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v403.json"
STATUS = CLOSURE / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
BACKUPS = [
    Path(str(path) + ".pre_v403_sop_assertion_sync_20261207.bak")
    for path in [*DOCS, STATUS]
]
EXPECTED_ENTRIES = 4754
RUNTIME_NOTE = "Runtime in seconds is recorded in closure_status.json under validation.latest_full_suite.duration_seconds."


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parent_hash = digest(PARENT)
    if (
        Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
        != parent_hash
    ):
        raise ValueError("v402 parent sidecar mismatch")
    if (
        DEST.exists()
        or Path(str(DEST) + ".sha256").exists()
        or any(path.exists() for path in BACKUPS)
    ):
        raise FileExistsError("v403 destination or backup already exists")

    finalizer = Path(__file__)
    for source, backup in zip([*DOCS, STATUS], BACKUPS):
        with backup.open("xb") as handle:
            handle.write(source.read_bytes())

    for document in DOCS:
        lines = document.read_text(encoding="utf-8").splitlines()
        updated = []
        for line in lines:
            if line.startswith("- Current closure artifact manifest:"):
                line = (
                    "- Current closure artifact manifest: "
                    "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v403.json "
                    "- 4754/4754 entries verified; SHA-256 sidecar valid."
                )
            if document.name == "REPRODUCIBILITY.md" and line.startswith(
                "- **Latest full test suite:**"
            ):
                line = line.rstrip() + " " + RUNTIME_NOTE
            updated.append(line)
        document.write_text("\n".join(updated) + "\n", encoding="utf-8", newline="\n")

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    file_index = {item["path"]: item for item in parent["files"]}
    for path in [finalizer, *BACKUPS]:
        relative = path.relative_to(ROOT).as_posix()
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
        "version": 403,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v402 plus exact runtime-lineage wording required by the current reproducibility SOP regression test and synchronized v403 pointers.",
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
        "version": 403,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": manifest_hash,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": "v402 plus exact reproducibility-SOP runtime lineage wording and synchronized current-manifest pointers.",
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
        raise RuntimeError("v403 sidecar verification failed")
    print(
        json.dumps(
            {
                "version": 403,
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
