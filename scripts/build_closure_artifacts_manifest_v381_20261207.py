from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
PARENT = C / "closure_artifacts_manifest_2026_12_07_v380.json"
PARENT_HASH = "928b61909f31f4fefd5c53f22eb1ef9f2ea2867f0d04137519216e69d00535ed"
DEST = C / "closure_artifacts_manifest_2026_12_07_v381.json"
NEW = [
    "README.md",
    "README.md.pre_v381_20261207.bak",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v381_20261207.bak",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v381_20261207.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v381_20261207.bak",
    "tests/test_current_closure_status_docs.py",
    "tests/test_current_closure_status_docs.py.pre_v381_20261207.bak",
    "scripts/update_closure_checkpoint_v381_20261207.py",
    "scripts/build_closure_artifacts_manifest_v381_20261207.py",
]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError(DEST)
    if sha(PARENT) != PARENT_HASH:
        raise ValueError("Parent hash mismatch")
    if (
        Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
        != PARENT_HASH
    ):
        raise ValueError("Parent sidecar mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    files = {x["path"]: x for x in parent["files"]}
    before = set(files)
    for rel in NEW:
        p = ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(p)
        files[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    entries = [files[k] for k in sorted(files)]
    if len(entries) != 4260:
        raise ValueError(f"Unexpected v381 entry count {len(entries)}")
    result = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 381,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v380 plus data-driven current closure-date test, refreshed 938-test full-suite result and synchronized documentation; production data unchanged.",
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
