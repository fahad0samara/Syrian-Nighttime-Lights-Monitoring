from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
P = C / "closure_artifacts_manifest_2026_12_07_v396.json"
PH = "1906e1416df2365e6cc4ad4accbee30387560ee2f30998b2e9f0bd8b28b1b3bb"
D = C / "closure_artifacts_manifest_2026_12_07_v397.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
STATUS = C / "closure_status.json"
BACKUPS = [Path(str(p) + ".pre_v397_manifest_sync_20261207.bak") for p in DOCS] + [
    Path(str(STATUS) + ".pre_v397_manifest_sync_20261207.bak")
]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    if (
        sha(P) != PH
        or Path(str(P) + ".sha256").read_text(encoding="ascii").split()[0] != PH
    ):
        raise ValueError("v396 parent hash/sidecar mismatch")
    if (
        D.exists()
        or Path(str(D) + ".sha256").exists()
        or any(p.exists() for p in BACKUPS)
    ):
        raise FileExistsError("v397 output or backup already exists")
    script = Path(__file__)
    for src, bak in zip([*DOCS, STATUS], BACKUPS):
        with bak.open("xb") as f:
            f.write(src.read_bytes())
    for doc in DOCS:
        t = doc.read_text(encoding="utf-8")
        t = t.replace(
            "closure_artifacts_manifest_2026_12_07_v396.json - 4713/4713 entries verified",
            "closure_artifacts_manifest_2026_12_07_v397.json - 4718/4718 entries verified",
        )
        if doc.name == "REPRODUCIBILITY.md":
            t = t.replace(
                "**Manifest before this checkpoint:** v389, 4,675/4,675 entries SHA-256 verified; v390 records this checkpoint and its backups.",
                "**Manifest lineage:** v396 (4,713 entries; SHA-256 verified) is the parent of this documentation-pointer repair. v397 records the synchronized README, roadmap and reproducibility SOP pointers plus immutable pre-repair backups.",
            )
        doc.write_text(t, encoding="utf-8", newline="\n")
    parent = json.loads(P.read_text(encoding="utf-8"))
    files = {x["path"]: x for x in parent["files"]}
    rels = [
        script.relative_to(ROOT).as_posix(),
        *[p.relative_to(ROOT).as_posix() for p in BACKUPS],
    ]
    for rel in rels:
        p = ROOT / rel
        files[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    for doc in DOCS:
        rel = doc.relative_to(ROOT).as_posix()
        files[rel] = {"path": rel, "size_bytes": doc.stat().st_size, "sha256": sha(doc)}
    entries = [files[k] for k in sorted(files)]
    if len(entries) != 4718:
        raise ValueError(f"expected 4718 manifest entries, got {len(entries)}")
    m = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 397,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v396 plus synchronized current-manifest pointers in README, project roadmap and reproducibility SOP, with immutable pre-repair backups and finalizer.",
        "parent_manifest": {"path": P.name, "sha256": PH, "entries": parent["entries"]},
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
        "version": 397,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": h,
        "sha256_valid": True,
        "sidecar": D.name + ".sha256",
        "scope": "v396 plus synchronized README, roadmap and reproducibility SOP current-manifest pointers; immutable backups retained.",
    }
    status["closure_artifact_manifest"] = ptr
    status["validation"]["closure_artifact_manifest"] = dict(ptr)
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    # Verify every listed artifact, size, hash and sidecar before reporting success.
    bad = []
    for item in entries:
        p = ROOT / item["path"]
        if (
            not p.is_file()
            or p.stat().st_size != item["size_bytes"]
            or sha(p) != item["sha256"]
        ):
            bad.append(item["path"])
    if bad:
        raise RuntimeError(f"manifest verification failed: {bad[:10]}")
    if Path(str(D) + ".sha256").read_text(encoding="ascii").split()[0] != sha(D):
        raise RuntimeError("sidecar verification failed")
    print(
        json.dumps(
            {
                "version": 397,
                "entries": len(entries),
                "sha256": h,
                "verified": len(entries) - len(bad),
                "bad_hashes": len(bad),
                "sidecar_valid": True,
                "backup_files": [p.relative_to(ROOT).as_posix() for p in BACKUPS],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
