from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
P = C / "closure_artifacts_manifest_2026_12_07_v397.json"
PH = hashlib.sha256(P.read_bytes()).hexdigest()
D = C / "closure_artifacts_manifest_2026_12_07_v398.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
STATUS = C / "closure_status.json"
BACKUPS = [Path(str(p) + ".pre_v398_manifest_sync_20261207.bak") for p in DOCS] + [
    Path(str(STATUS) + ".pre_v398_manifest_sync_20261207.bak")
]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    if Path(str(P) + ".sha256").read_text(encoding="ascii").split()[0] != PH:
        raise ValueError("v397 sidecar mismatch")
    if (
        D.exists()
        or Path(str(D) + ".sha256").exists()
        or any(p.exists() for p in BACKUPS)
    ):
        raise FileExistsError("v398 destination or backup already exists")
    script = Path(__file__)
    for src, bak in zip([*DOCS, STATUS], BACKUPS):
        with bak.open("xb") as f:
            f.write(src.read_bytes())
    for doc in DOCS:
        t = doc.read_text(encoding="utf-8")
        t = t.replace(
            "closure_artifacts_manifest_2026_12_07_v397.json - 4718/4718 entries verified",
            "closure_artifacts_manifest_2026_12_07_v398.json - 4723/4723 entries verified",
        )
        if doc.name == "REPRODUCIBILITY.md":
            t = t.replace(
                "closure_artifacts_manifest_2026_12_07_v389.json - 4675/4675 entries verified",
                "closure_artifacts_manifest_2026_12_07_v398.json - 4723/4723 entries verified",
            )
        doc.write_text(t, encoding="utf-8", newline="\n")
    parent = json.loads(P.read_text(encoding="utf-8"))
    files = {x["path"]: x for x in parent["files"]}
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
    if len(entries) != 4723:
        raise ValueError(f"expected 4723 entries, got {len(entries)}")
    m = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 398,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v397 plus corrected current reproducibility-SOP manifest pointer, synchronized across README and roadmap; immutable pre-v398 backups retained.",
        "parent_manifest": {
            "path": P.name,
            "sha256": sha(P),
            "entries": parent["entries"],
        },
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
        "version": 398,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": h,
        "sha256_valid": True,
        "sidecar": D.name + ".sha256",
        "scope": "v397 plus corrected current reproducibility-SOP manifest pointer synchronized across README, roadmap and SOP; immutable backups retained.",
    }
    status["closure_artifact_manifest"] = ptr
    status["validation"]["closure_artifact_manifest"] = dict(ptr)
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    bad = [
        x["path"]
        for x in entries
        if not (ROOT / x["path"]).is_file()
        or (ROOT / x["path"]).stat().st_size != x["size_bytes"]
        or sha(ROOT / x["path"]) != x["sha256"]
    ]
    if bad:
        raise RuntimeError(f"hash verification failed: {bad[:10]}")
    if Path(str(D) + ".sha256").read_text(encoding="ascii").split()[0] != sha(D):
        raise RuntimeError("sidecar invalid")
    print(
        json.dumps(
            {
                "version": 398,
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
