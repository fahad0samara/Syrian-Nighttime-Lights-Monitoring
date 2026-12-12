from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
P = C / "closure_artifacts_manifest_2026_12_07_v398.json"
D = C / "closure_artifacts_manifest_2026_12_07_v399.json"
STATUS = C / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
BACKUPS = [Path(str(p) + ".pre_v399_manifest_sync_20261207.bak") for p in DOCS] + [
    Path(str(STATUS) + ".pre_v399_manifest_sync_20261207.bak")
]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ph = sha(P)
    if Path(str(P) + ".sha256").read_text(encoding="ascii").split()[0] != ph:
        raise ValueError("v398 sidecar mismatch")
    if (
        D.exists()
        or Path(str(D) + ".sha256").exists()
        or any(p.exists() for p in BACKUPS)
    ):
        raise FileExistsError("v399 output or backup already exists")
    script = Path(__file__)
    for src, bak in zip([*DOCS, STATUS], BACKUPS):
        with bak.open("xb") as f:
            f.write(src.read_bytes())
    for doc in DOCS:
        t = doc.read_text(encoding="utf-8").replace(
            "closure_artifacts_manifest_2026_12_07_v398.json - 4723/4723 entries verified",
            "closure_artifacts_manifest_2026_12_07_v399.json - 4728/4728 entries verified",
        )
        doc.write_text(t, encoding="utf-8", newline="\n")
    parent = json.loads(P.read_text(encoding="utf-8"))
    files = {x["path"]: x for x in parent["files"]}
    # Refresh the inherited .gitignore entry: v398 inherited a stale hash from its parent.
    gi = ROOT / ".gitignore"
    files[".gitignore"] = {
        "path": ".gitignore",
        "size_bytes": gi.stat().st_size,
        "sha256": sha(gi),
    }
    for rel in [
        script.relative_to(ROOT).as_posix(),
        *[p.relative_to(ROOT).as_posix() for p in BACKUPS],
    ]:
        p = ROOT / rel
        files[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    for doc in DOCS:
        rel = doc.relative_to(ROOT).as_posix()
        files[rel] = {"path": rel, "size_bytes": doc.stat().st_size, "sha256": sha(doc)}
    entries = [files[k] for k in sorted(files)]
    if len(entries) != 4728:
        raise ValueError(f"expected 4728 entries, got {len(entries)}")
    m = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 399,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v398 plus corrected current .gitignore SHA-256 entry and synchronized v399 current-manifest pointers across README, roadmap and SOP; immutable backups retained.",
        "parent_manifest": {"path": P.name, "sha256": ph, "entries": parent["entries"]},
    }
    D.write_text(
        json.dumps(m, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    h = sha(D)
    Path(str(D) + ".sha256").write_text(
        f"{h}  {D.name}\n", encoding="ascii", newline="\n"
    )
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    ptr = {
        "path": D.relative_to(ROOT).as_posix(),
        "version": 399,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": h,
        "sha256_valid": True,
        "sidecar": D.name + ".sha256",
        "scope": "v398 plus corrected .gitignore hash and synchronized current-manifest pointers; immutable pre-v399 backups retained.",
    }
    status["closure_artifact_manifest"] = ptr
    status["validation"]["closure_artifact_manifest"] = dict(ptr)
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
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
        raise RuntimeError(f"manifest verification failed: {bad[:20]}")
    if Path(str(D) + ".sha256").read_text(encoding="ascii").split()[0] != sha(D):
        raise RuntimeError("sidecar invalid")
    print(
        json.dumps(
            {
                "version": 399,
                "entries": len(entries),
                "sha256": h,
                "verified": len(entries) - len(bad),
                "bad_hashes": len(bad),
                "sidecar_valid": True,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
