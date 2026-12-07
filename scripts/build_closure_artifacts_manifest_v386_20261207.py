from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v385.json"
PARENT_HASH = "b0f4c1a841cc5e6eec4bf39fcd8021f0270056ce8398dbe07446b1beb4fc99dc"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v386.json"
UPDATE_EXISTING = [
    "README.md",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
ADD = [
    "scripts/acquire_merra2_20250407_syria_dust_event_subset_20261207.py",
    "scripts/finalize_merra2_20250407_dust_event_crosscheck_20261207.py",
    "scripts/update_closure_checkpoint_v386_20261207.py",
    "scripts/build_closure_artifacts_manifest_v386_20261207.py",
    "tests/test_merra2_20250407_syria_dust_event_subset_20261207.py",
    "data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/merra2_20250407_syria_bbox_hourly_3vars.csv",
    "data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/merra2_20250407_syria_hourly_area_weighted_dust.csv",
    "data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/merra2_20250407_syria_dust_event_subset_summary.json",
    "data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/README.md",
    "data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/merra2_event_crosscheck_note.md",
    "data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/artifact_manifest.json",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v386_merra2_dust_event_20261207.bak",
    "README.md.pre_v386_merra2_dust_event_20261207.bak",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v386_merra2_dust_event_20261207.bak",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v386_merra2_dust_event_20261207.bak",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError(f"Refusing existing v386 manifest: {DEST}")
    if sha256(PARENT) != PARENT_HASH:
        raise ValueError("v385 parent manifest hash mismatch")
    if (
        Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
        != PARENT_HASH
    ):
        raise ValueError("v385 parent sidecar mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    files = {item["path"]: item for item in parent["files"]}
    before = set(files)
    overlap = set(UPDATE_EXISTING) & before
    if overlap != set(UPDATE_EXISTING):
        raise ValueError(
            f"Expected v386 updated docs are not all in v385: {sorted(overlap)}"
        )
    if set(ADD) & before:
        raise ValueError("A v386 add-path already exists in v385")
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
    if len(entries) != 4663:
        raise ValueError(f"Unexpected v386 entry count: {len(entries)}")
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 386,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v385 plus the authenticated event-specific MERRA-2 DAP4 Syria subset, event cross-check note, regression test and synchronized closure documentation. No production correction applied.",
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
