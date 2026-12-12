from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v426.json"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v427.json"
STATUS = CLOSURE / "closure_status.json"
PACKAGE = CLOSURE / "laads_v2_a2_archive_gap_confirmation_2026_12_07"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    CLOSURE / "FINAL_CLOSURE_REPORT_2026_12_07.md",
]
BACKUPS = [Path(str(p) + ".pre_v427_20261207.bak") for p in [*DOCS, STATUS]]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def main() -> None:
    parent_sidecar = Path(str(PARENT) + ".sha256")
    if sha(PARENT) != parent_sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v426 manifest sidecar mismatch")
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError("v427 manifest already exists")
    if any(path.exists() for path in BACKUPS):
        raise FileExistsError("pre-v427 backup already exists")

    inventory = json.loads(
        (PACKAGE / "artifact_hashes.json").read_text(encoding="utf-8")
    )
    for item in inventory["artifacts"]:
        path = PACKAGE / item["path"]
        if (
            not path.is_file()
            or path.stat().st_size != item["size_bytes"]
            or sha(path) != item["sha256"]
        ):
            raise RuntimeError(f"LAADS evidence hash mismatch: {item['path']}")

    for source, backup in zip([*DOCS, STATUS], BACKUPS):
        with backup.open("xb") as handle:
            handle.write(source.read_bytes())

    pointer = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v427.json"
    for doc in DOCS:
        lines = []
        for line in doc.read_text(encoding="utf-8").splitlines():
            if "Last verified closure artifact manifest:" in line:
                line = "- Last verified closure artifact manifest: v427 (COUNT/COUNT entries); SHA-256 sidecar valid."
            if (
                "Current closure artifact manifest:" in line
                or "Current closure manifest:" in line
            ):
                line = f"- Current closure artifact manifest: {pointer} (COUNT/COUNT entries verified; SHA-256 sidecar valid)."
            lines.append(line)
        doc.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    report = DOCS[3]
    text = report.read_text(encoding="utf-8")
    old = "| Artifact integrity | Manifest v426 verified; 4983/4983 entries and SHA-256 sidecar valid | Accept |"
    new = "| Artifact integrity | Manifest v427 verified; COUNT/COUNT entries and SHA-256 sidecar valid | Accept |"
    if old not in text:
        raise RuntimeError("Expected v426 integrity row not found")
    report.write_text(text.replace(old, new), encoding="utf-8", newline="\n")

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    excluded = {relative(path).casefold() for path in [*DOCS, STATUS]}
    index = {
        item["path"]: item
        for item in parent["files"]
        if item["path"].replace("\\", "/").casefold() not in excluded
    }
    extras = [
        ROOT / "scripts/audit_laads_vj246a2_archive_gap_20261207.py",
        ROOT / "scripts/finalize_authoritative_manifest_v426_20261207.py",
        ROOT / "scripts/finalize_authoritative_manifest_v427_20261207.py",
        *[path for path in PACKAGE.iterdir() if path.is_file()],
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
        doc.write_text(
            doc.read_text(encoding="utf-8").replace("COUNT/COUNT", f"{count}/{count}"),
            encoding="utf-8",
            newline="\n",
        )
        key = relative(doc)
        index[key] = {
            "path": key,
            "size_bytes": doc.stat().st_size,
            "sha256": sha(doc),
        }

    entries = [index[key] for key in sorted(index)]
    note = (
        "v426 plus corrected archive-endpoint documentation, Ruff-clean LAADS audit/finalizer scripts, "
        "the six-response NOAA-20/NOAA-21 VJ146A2/VJ246A2 archive-gap evidence package, "
        "synchronized closure docs/status, and immutable pre-v427 backups; "
        "closure_status.json excluded to avoid self-reference."
    )
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 427,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": note,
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
    record = {
        "path": pointer,
        "version": 427,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": note,
    }
    status["closure_artifact_manifest"] = record
    status["validation"]["closure_artifact_manifest"] = dict(record)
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
        raise RuntimeError(f"Manifest verification failures: {bad[:20]}")
    if sha(DEST) != sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v427 sidecar mismatch")
    checked = json.loads(STATUS.read_text(encoding="utf-8"))
    if (
        checked["closure_artifact_manifest"]
        != checked["validation"]["closure_artifact_manifest"]
    ):
        raise RuntimeError("Root/nested manifest pointers differ")
    print(
        json.dumps(
            {
                "version": 427,
                "entries": len(entries),
                "verified": len(entries) - len(bad),
                "bad_hashes": len(bad),
                "sha256": digest,
                "sidecar_valid": True,
                "root_nested_pointers_equal": True,
                "release_status": checked["release_status"],
                "backup_files": len(BACKUPS),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
