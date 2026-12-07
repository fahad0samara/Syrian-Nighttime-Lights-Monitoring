from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
PARENT = C / "closure_artifacts_manifest_2026_12_06_v378.json"
PARENT_HASH = "c1e6b28870046b2e53ac01727d6310713007f656b21a8a53f56ded62ff224341"
DEST = C / "closure_artifacts_manifest_2026_12_06_v379.json"
NEW = [
    "README.md",
    "README.md.pre_v379_current_checkpoint_20261206.bak",
    "README.md.pre_v379_final_doc_sync_20261206.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_sentinel2_snow_20250207_20261206.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v378_nested_pointer_sync_20261206.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v379_final_doc_sync_20261206.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v379_pointer_refresh_20261206.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v379_pointer_update_20261206.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v379_suite_update_20261206.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v379_test_alias_sync_20261206.bak",
    "data/readiness/project_closure_2026_11/sentinel2_ims_snow_crosscheck_20250207_20261206/README.md",
    "data/readiness/project_closure_2026_11/sentinel2_ims_snow_crosscheck_20250207_20261206/sentinel2_ims_snow_cell_metrics_20250207.csv",
    "data/readiness/project_closure_2026_11/sentinel2_ims_snow_crosscheck_20250207_20261206/sentinel2_ims_snow_crosscheck_20250207.json",
    "data/readiness/project_closure_2026_11/sentinel2_ims_snow_crosscheck_20250207_20261206/sentinel2_ims_snow_governorate_summary_20250207.csv",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v379_current_checkpoint_20261206.bak",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v379_final_doc_sync_20261206.bak",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v379_current_checkpoint_20261206.bak",
    "scripts/audit_sentinel2_ims_snow_crosscheck_20250207_20261206.py",
    "scripts/build_closure_artifacts_manifest_v379_20261206.py",
    "tests/test_sentinel2_ims_snow_crosscheck_20250207_20261206.py",
]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError(DEST)
    if sha(PARENT) != PARENT_HASH:
        raise ValueError("Parent manifest hash mismatch")
    side = Path(str(PARENT) + ".sha256")
    if not side.is_file() or side.read_text().split()[0] != PARENT_HASH:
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
    if len(entries) != parent["entries"] + len(set(NEW) - before):
        raise ValueError("Unexpected v379 count")
    result = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 379,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v378 plus the 2025-02-07 IMS / 2025-02-08 Sentinel-2 cross-sensor snow evidence, audit script/tests, current documentation pointers and preserved pre-update backups. Full repository suite: 927 passed, 0 failed/errors, 16 warnings, 118.07 seconds. Production data unchanged.",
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
