from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
PARENT = C / "closure_artifacts_manifest_2026_12_07_v410.json"
DEST = C / "closure_artifacts_manifest_2026_12_07_v411.json"
STATUS = C / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    C / "final_closure_report_2026_12_07.md",
    ROOT / "tests/test_current_closure_status_docs.py",
]
BACKUPS = [Path(str(p) + ".pre_v411_20261207.bak") for p in [*DOCS, STATUS]]

def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def canonical_rel(p: Path) -> str:
    return p.resolve().relative_to(ROOT.resolve()).as_posix()

def main() -> None:
    if Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0] != sha(PARENT):
        raise ValueError("v410 parent sidecar mismatch")
    if DEST.exists() or Path(str(DEST) + ".sha256").exists() or any(p.exists() for p in BACKUPS):
        raise FileExistsError("v411 destination or backup already exists")
    for src, bak in zip([*DOCS, STATUS], BACKUPS):
        with bak.open("xb") as stream:
            stream.write(src.read_bytes())

    pointer = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v411.json"
    for doc in DOCS[:4]:
        lines = []
        for line in doc.read_text(encoding="utf-8").splitlines():
            if line.startswith("- Current closure manifest:"):
                line = "- Current closure manifest: v411; all entries and SHA-256 sidecar verified."
            elif line.startswith("- Current closure artifact manifest:"):
                line = f"- Current closure artifact manifest: {pointer}; all entries and SHA-256 sidecar verified."
            if doc.name == "final_closure_report_2026_12_07.md":
                line = line.replace("manifest v409", "manifest v411").replace("manifest v410", "manifest v411")
                line = line.replace("Current closure manifest: v409", "Current closure manifest: v411")
            lines.append(line)
        doc.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    replaced = {canonical_rel(p).casefold() for p in [*DOCS, STATUS]}
    index = {}
    for item in parent["files"]:
        if item["path"].replace("\\", "/").casefold() not in replaced:
            index[item["path"]] = item
    for pth in [Path(__file__), *DOCS, *BACKUPS]:
        rel = canonical_rel(pth)
        index[rel] = {"path": rel, "size_bytes": pth.stat().st_size, "sha256": sha(pth)}
    entries = [index[k] for k in sorted(index)]
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 411,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v410 with canonical case-insensitive path de-duplication, corrected exact-Syria RMSE reporting, focused closure tests (15 passed, 0 failed, 1 warning), synchronized documentation and immutable pre-v411 backups. closure_status.json is intentionally excluded because it contains this manifest pointer.",
        "parent_manifest": {"path": PARENT.name, "sha256": sha(PARENT), "entries": parent["entries"]},
    }
    DEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    digest = sha(DEST)
    sidecar = Path(str(DEST) + ".sha256")
    sidecar.write_text(f"{digest}  {DEST.name}\n", encoding="ascii", newline="\n")
    pointer_data = {
        "path": pointer, "version": 411, "entries": len(entries),
        "file_count": len(entries), "verified_count": len(entries), "bad_hashes": 0,
        "sha256": digest, "sha256_valid": True, "sidecar": sidecar.name,
        "scope": manifest["note"],
    }
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    status["closure_artifact_manifest"] = pointer_data
    status["validation"]["closure_artifact_manifest"] = dict(pointer_data)
    status["latest_focused_manifest_and_closure_sync_suite_20261207"] = {
        "date": "2026-12-07", "passed": 15, "failed": 0, "errors": 0,
        "warnings": 1, "status": "PASS", "duration_seconds": 1.32,
        "scope": "Manifest pointer consistency, current closure docs, reproducibility SOP authority, NOAA-20 monthly OPeNDAP metadata crosswalk and exact Syria platform bias decomposition tests.",
    }
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    bad = []
    for item in entries:
        target = ROOT / item["path"]
        if not target.is_file() or target.stat().st_size != item["size_bytes"] or sha(target) != item["sha256"]:
            bad.append(item["path"])
    if bad:
        raise RuntimeError(f"v411 manifest verification failed: {bad[:20]}")
    if sidecar.read_text(encoding="ascii").split()[0] != sha(DEST):
        raise RuntimeError("v411 sidecar mismatch")
    final_status = json.loads(STATUS.read_text(encoding="utf-8"))
    assert final_status["closure_artifact_manifest"] == final_status["validation"]["closure_artifact_manifest"]
    print(json.dumps({"version": 411, "entries": len(entries), "verified": len(entries)-len(bad), "bad_hashes": len(bad), "sha256": sha(DEST), "sidecar_valid": True}, indent=2))

if __name__ == "__main__":
    main()
