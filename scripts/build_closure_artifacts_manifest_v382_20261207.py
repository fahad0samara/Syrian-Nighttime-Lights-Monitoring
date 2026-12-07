from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
PARENT = C / "closure_artifacts_manifest_2026_12_07_v381.json"
PARENT_HASH = "93f2b1244cbf9d953734b91b8f4a6b7d2aa5a7ebac33da2e5584c941ff4d7a3c"
DEST = C / "closure_artifacts_manifest_2026_12_07_v382.json"
NEW = [
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v382_pge556_local_evidence_20261207.bak",
    "data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07/README.md",
    "data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07/pge556_build_suffix_local_evidence.json",
    "data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07/pge556_local_file_metadata.csv",
    "scripts/audit_pge556_build_suffix_local_evidence_20261207.py",
    "scripts/update_closure_checkpoint_v382_20261207.py",
    "scripts/build_closure_artifacts_manifest_v382_20261207.py",
    "tests/test_pge556_build_suffix_local_evidence_20261207.py",
]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError(DEST)
    if sha(PARENT) != PARENT_HASH:
        raise ValueError("v381 parent manifest hash mismatch")
    if (
        Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
        != PARENT_HASH
    ):
        raise ValueError("v381 parent sidecar mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    files = {x["path"]: x for x in parent["files"]}
    before = set(files)
    for rel in NEW:
        p = ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(p)
        files[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    entries = [files[k] for k in sorted(files)]
    if len(entries) != 4268:
        raise ValueError(f"Unexpected v382 entry count {len(entries)}")
    result = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 382,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v381 plus local read-only PGE556 2.0.5 build-suffix evidence review and regression test; production data unchanged.",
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
