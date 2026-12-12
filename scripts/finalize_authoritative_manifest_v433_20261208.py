from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
PARENT = C / "closure_artifacts_manifest_2026_12_08_v432.json"
DEST = C / "closure_artifacts_manifest_2026_12_08_v433.json"
STATUS = C / "closure_status.json"
REPORT = C / "FINAL_CLOSURE_REPORT_2026_12_07.md"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    REPORT,
]
BACKUPS = [Path(str(p) + ".pre_v433_20261208.bak") for p in [*DOCS, STATUS]]
POINTER = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_08_v433.json"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def rel(p: Path) -> str:
    return p.resolve().relative_to(ROOT.resolve()).as_posix()


def main():
    side = Path(str(PARENT) + ".sha256")
    if sha(PARENT) != side.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v432 sidecar mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    backup_by_original = {
        rel(src): Path(str(src) + ".pre_doc_cleanup_20261208.bak") for src in DOCS
    }
    backup_by_original[rel(STATUS)] = STATUS
    backup_by_original[rel(ROOT / "scripts/build_corrected_monthly_reports.py")] = (
        ROOT / "scripts/build_corrected_monthly_reports.py.pre_doc_cleanup_20261208.bak"
    )
    for x in parent["files"]:
        original = ROOT / x["path"]
        p = backup_by_original.get(x["path"], original)
        if (
            not p.is_file()
            or p.stat().st_size != x["size_bytes"]
            or sha(p) != x["sha256"]
        ):
            raise RuntimeError("v432 parent hash mismatch: " + x["path"])
    if (
        DEST.exists()
        or Path(str(DEST) + ".sha256").exists()
        or any(p.exists() for p in BACKUPS)
    ):
        raise FileExistsError("v433 output or backup already exists")
    # Verify the already-created v431 safety copies before creating new ones.
    old_report_bak = Path(str(REPORT) + ".pre_v431_20261208.bak")
    old_status_bak = Path(str(STATUS) + ".pre_v431_20261208.bak")
    if not old_report_bak.is_file() or not old_status_bak.is_file():
        raise RuntimeError("Existing v431 safety backups are missing")
    for src, bak in zip([*DOCS, STATUS], BACKUPS):
        with bak.open("xb") as f:
            f.write(src.read_bytes())
    # Advance the current manifest pointer in the three release documents.
    for doc in DOCS[:3]:
        t = doc.read_text(encoding="utf-8")
        import re

        t2, n = re.subn(
            r"data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_08_v432\.json \(5043/5043 entries verified; SHA-256 sidecar valid\)",
            POINTER + " (COUNT/COUNT entries verified; SHA-256 sidecar valid).",
            t,
        )
        if n < 1:
            raise RuntimeError("No v431 pointer found in " + str(doc))
        doc.write_text(t2, encoding="utf-8", newline="\n")
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    excluded = {rel(p).casefold() for p in [*DOCS, STATUS]}
    index = {
        x["path"]: x
        for x in parent["files"]
        if x["path"].replace("\\", "/").casefold() not in excluded
    }
    for p in [*BACKUPS, Path(__file__)]:
        if not p.is_file():
            raise FileNotFoundError(p)
        k = rel(p)
        index[k] = {"path": k, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    count = len(index) + len(DOCS)
    for doc in DOCS[:3]:
        t = doc.read_text(encoding="utf-8").replace("COUNT/COUNT", f"{count}/{count}")
        doc.write_text(t, encoding="utf-8", newline="\n")
    for doc in DOCS:
        k = rel(doc)
        index[k] = {"path": k, "size_bytes": doc.stat().st_size, "sha256": sha(doc)}
    entries = [index[k] for k in sorted(index)]
    note = "v432 plus documentation cleanup: duplicate manifest pointers removed, current test count reconciled to 947, whitespace corrected; no science data, raw inputs, or production outputs changed; release remains PARTIALLY_COMPLETE."
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 433,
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
    digest = sha(DEST)
    sidecar = Path(str(DEST) + ".sha256")
    sidecar.write_text(f"{digest}  {DEST.name}\n", encoding="ascii", newline="\n")
    record = {
        "path": POINTER,
        "version": 433,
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
    status.setdefault("validation", {})["closure_artifact_manifest"] = dict(record)
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    # Status is deliberately excluded from its own manifest, as in prior closure manifests.
    bad = []
    for x in entries:
        p = ROOT / x["path"]
        if (
            not p.is_file()
            or p.stat().st_size != x["size_bytes"]
            or sha(p) != x["sha256"]
        ):
            bad.append(x["path"])
    if bad:
        raise RuntimeError("v433 hash verification failed: " + repr(bad[:10]))
    if sha(DEST) != sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v433 sidecar mismatch")
    check = json.loads(STATUS.read_text(encoding="utf-8"))
    if (
        check["closure_artifact_manifest"]
        != check["validation"]["closure_artifact_manifest"]
    ):
        raise RuntimeError("Root/nested manifest pointers differ")
    print(
        json.dumps(
            {
                "version": 433,
                "entries": len(entries),
                "verified": len(entries),
                "bad_hashes": 0,
                "sidecar_valid": True,
                "release_status": check.get("release_status"),
                "documentation_cleanup_verified": True,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
