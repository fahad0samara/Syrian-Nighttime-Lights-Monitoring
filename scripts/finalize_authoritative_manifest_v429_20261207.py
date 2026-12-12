from __future__ import annotations
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v428.json"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v429.json"
STATUS = CLOSURE / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    CLOSURE / "FINAL_CLOSURE_REPORT_2026_12_07.md",
]
BACKUPS = [Path(str(p) + ".pre_v429_20261207.bak") for p in [*DOCS, STATUS]]
POINTER = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v429.json"

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def relative(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()

def main() -> None:
    parent_sidecar = Path(str(PARENT) + ".sha256")
    if sha(PARENT) != parent_sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v428 parent sidecar mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    for item in parent["files"]:
        p = ROOT / item["path"]
        if not p.is_file() or p.stat().st_size != item["size_bytes"] or sha(p) != item["sha256"]:
            raise RuntimeError(f"Parent v428 entry failed before synchronization: {item['path']}")
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError("v429 manifest already exists")
    if any(p.exists() for p in BACKUPS):
        raise FileExistsError("pre-v429 backup already exists")

    for source, backup in zip([*DOCS, STATUS], BACKUPS):
        with backup.open("xb") as handle:
            handle.write(source.read_bytes())

    for doc in DOCS[:3]:
        lines = doc.read_text(encoding="utf-8").splitlines()
        found = 0
        for i, line in enumerate(lines):
            if "Current closure artifact manifest:" in line or "Current closure manifest:" in line:
                label = line.split(":", 1)[0] + ":"
                lines[i] = f"{label} {POINTER} (COUNT/COUNT entries verified; SHA-256 sidecar valid)."
                found += 1
        if not found:
            raise RuntimeError(f"No current-manifest pointer found in {doc}")
        doc.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    report = DOCS[3]
    text = report.read_text(encoding="utf-8")
    old_header = "- Last verified closure artifact manifest: v428 (5013/5013 entries); SHA-256 sidecar valid."
    new_header = "- Last verified closure artifact manifest: v429 (COUNT/COUNT entries); SHA-256 sidecar valid."
    if old_header not in text:
        raise RuntimeError("Expected v428 report header missing")
    text = text.replace(old_header, new_header)
    old_gate = "| Artifact integrity | Manifest v427 verified; 4989/4989 entries and SHA-256 sidecar valid | Accept |"
    new_gate = "| Artifact integrity | Manifest v429 verified; COUNT/COUNT entries and SHA-256 sidecar valid | Accept |"
    if old_gate not in text:
        raise RuntimeError("Expected artifact-integrity release-gate row missing")
    text = text.replace(old_gate, new_gate)
    report.write_text(text, encoding="utf-8", newline="\n")

    excluded = {relative(p).casefold() for p in [*DOCS, STATUS]}
    index = {
        item["path"]: item
        for item in parent["files"]
        if item["path"].replace("\\", "/").casefold() not in excluded
    }
    extras = [
        ROOT / "scripts/finalize_authoritative_manifest_v429_20261207.py",
        *DOCS,
        *BACKUPS,
    ]
    for p in extras:
        if not p.is_file():
            raise FileNotFoundError(p)
        key = relative(p)
        index[key] = {"path": key, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    count = len(index)
    for doc in DOCS:
        content = doc.read_text(encoding="utf-8").replace("COUNT/COUNT", f"{count}/{count}")
        doc.write_text(content, encoding="utf-8", newline="\n")
        key = relative(doc)
        index[key] = {"path": key, "size_bytes": doc.stat().st_size, "sha256": sha(doc)}

    entries = [index[k] for k in sorted(index)]
    note = (
        "v428 plus synchronized replacement of all current documentation pointers to v429, "
        "corrected final-report artifact-integrity gate, and immutable pre-v429 backups. "
        "Daily A2 three-platform pilot evidence remains included; closure_status.json excluded to avoid self-reference."
    )
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 429,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": note,
        "parent_manifest": {"path": PARENT.name, "sha256": sha(PARENT), "entries": parent["entries"]},
    }
    DEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    sidecar = Path(str(DEST) + ".sha256")
    digest = sha(DEST)
    sidecar.write_text(f"{digest}  {DEST.name}\n", encoding="ascii", newline="\n")
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    record = {
        "path": POINTER, "version": 429, "entries": len(entries),
        "file_count": len(entries), "verified_count": len(entries),
        "bad_hashes": 0, "sha256": digest, "sha256_valid": True,
        "sidecar": sidecar.name, "scope": note,
    }
    status["closure_artifact_manifest"] = record
    status["validation"]["closure_artifact_manifest"] = dict(record)
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    bad = []
    for item in entries:
        p = ROOT / item["path"]
        if not p.is_file() or p.stat().st_size != item["size_bytes"] or sha(p) != item["sha256"]:
            bad.append(item["path"])
    if bad:
        raise RuntimeError(f"v429 verification failures: {bad[:20]}")
    if sha(DEST) != sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v429 sidecar mismatch")
    checked = json.loads(STATUS.read_text(encoding="utf-8"))
    if checked["closure_artifact_manifest"] != checked["validation"]["closure_artifact_manifest"]:
        raise RuntimeError("Root/nested pointers differ")
    sys.path.insert(0, str(ROOT))
    from scripts.audit_authoritative_manifest_pointer_consistency_20261204 import audit
    pointer_audit = audit()
    if pointer_audit["status"] != "PASS" or pointer_audit["passed"] != 7:
        raise RuntimeError(f"Current document pointer audit failed: {pointer_audit}")
    print(json.dumps({
        "version": 429, "entries": len(entries), "verified": len(entries)-len(bad),
        "bad_hashes": len(bad), "sidecar_valid": True,
        "root_nested_pointers_equal": True, "document_pointer_audit": pointer_audit["status"],
        "document_pointer_checks": pointer_audit["passed"], "release_status": checked["release_status"],
        "backup_files": len(BACKUPS),
    }, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
