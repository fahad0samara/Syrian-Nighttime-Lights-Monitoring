from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v384.json"
PARENT_HASH = "0413a28689cd70013d30611b34c21b75a95a359303abdffa7283dc0bb74f562e"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v385.json"
UPDATE_EXISTING = [
    "README.md",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    "scripts/update_closure_checkpoint_v384_20261207.py",
]
ADD = [
    "scripts/update_closure_checkpoint_v385_20261207.py",
    "scripts/build_closure_artifacts_manifest_v385_20261207.py",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v385_repro_sop_sync_20261207.bak",
    "README.md.pre_v385_repro_sop_sync_20261207.bak",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v385_repro_sop_sync_20261207.bak",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v385_repro_sop_sync_20261207.bak",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError(f"Refusing existing v385 manifest: {DEST}")
    if sha256(PARENT) != PARENT_HASH:
        raise ValueError("v384 parent manifest hash mismatch")
    if (
        Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
        != PARENT_HASH
    ):
        raise ValueError("v384 parent sidecar mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    files = {item["path"]: item for item in parent["files"]}
    before = set(files)
    if set(UPDATE_EXISTING) != set(UPDATE_EXISTING) & before:
        raise ValueError("Expected v385 updated paths are not all present in v384")
    if set(ADD) & before:
        raise ValueError("A v385 add-path already exists in v384")
    for relative in UPDATE_EXISTING + ADD:
        path = ROOT / relative
        if not path.is_file():
            raise FileNotFoundError(path)
        files[relative] = {
            "path": relative,
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
    entries = [files[key] for key in sorted(files)]
    if len(entries) != 4648:
        raise ValueError(f"Unexpected v385 entry count: {len(entries)}")
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 385,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v384 plus synchronized current reproducibility checkpoint and immutable v385 backups; raw and production data unchanged.",
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": PARENT_HASH,
            "entries": parent["entries"],
        },
    }
    DEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    digest = sha256(DEST)
    Path(str(DEST) + ".sha256").write_text(f"{digest}  {DEST.name}\n", encoding="ascii")
    print(
        json.dumps(
            {
                "path": str(DEST),
                "entries": len(entries),
                "updated_existing": len(UPDATE_EXISTING),
                "new_entries": len(ADD),
                "sha256": digest,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
