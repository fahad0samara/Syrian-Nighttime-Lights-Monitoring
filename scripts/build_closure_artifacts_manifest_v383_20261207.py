from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
PARENT = C / "closure_artifacts_manifest_2026_12_07_v382.json"
PARENT_HASH = "8ebe456f63d2a940b99dc8dfffc11e0bdda17a75b5be48f4157441be46af838f"
DEST = C / "closure_artifacts_manifest_2026_12_07_v383.json"
NEW = [
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v383_docs_sync_20261207.bak",
    "README.md",
    "README.md.pre_v383_docs_sync_20261207.bak",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v383_docs_sync_20261207.bak",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v383_docs_sync_20261207.bak",
    "scripts/update_closure_checkpoint_v383_20261207.py",
    "scripts/build_closure_artifacts_manifest_v383_20261207.py",
]


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def main():
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError(DEST)
    if sha(PARENT) != PARENT_HASH:
        raise ValueError("v382 parent manifest hash mismatch")
    if (
        Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
        != PARENT_HASH
    ):
        raise ValueError("v382 parent sidecar mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    files = {x["path"]: x for x in parent["files"]}
    before = set(files)
    for rel in NEW:
        p = ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(p)
        files[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    entries = [files[k] for k in sorted(files)]
    if len(entries) != 4274:
        raise ValueError(f"Unexpected v383 entry count {len(entries)}")
    result = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 383,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v382 plus current closure documentation synchronized to v383, local PGE556 build-suffix evidence and full-suite checkpoint; raw/production data unchanged.",
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": PARENT_HASH,
            "entries": parent["entries"],
        },
    }
    DEST.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    digest = sha(DEST)
    Path(str(DEST) + ".sha256").write_text(f"{digest}  {DEST.name}\n", encoding="ascii")
    print(
        json.dumps(
            {
                "path": str(DEST),
                "entries": len(entries),
                "new_entries": len(set(NEW) - before),
                "sha256": digest,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
