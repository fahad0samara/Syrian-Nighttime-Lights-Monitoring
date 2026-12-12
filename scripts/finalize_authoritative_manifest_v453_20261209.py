from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_09_v452.json"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_09_v453.json"
PARENT_SHA = "9b15fb8cc3d70270d9cc6874995ced9c8e62a6c3701191fbcae1d73f3b478055"


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def main():
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError(DEST)
    if sha(PARENT) != PARENT_SHA:
        raise ValueError("v452 parent hash mismatch")
    side = Path(str(PARENT) + ".sha256")
    if side.read_text(encoding="ascii").split()[0] != PARENT_SHA:
        raise ValueError("v452 sidecar mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    entries = {x["path"]: dict(x) for x in parent["files"]}
    if len(entries) != parent["entries"]:
        raise ValueError("duplicate parent paths")
    candidates = set()
    explicit = [
        "scripts/audit_project_wide_inventory_20261209_v12.py",
        "scripts/audit_project_wide_inventory_20261209_v13.py",
        "scripts/audit_a1_upstream_pointer_references_oct01_20_v2.py",
        "scripts/audit_a1_upstream_pointer_local_coverage_oct01_20_v1.py",
        "tests/test_a1_upstream_pointer_reference_inventory_v2.py",
        "tests/test_a1_pointer_coverage_report_oct01_20.py",
        "tests/test_a1_upstream_pointer_local_coverage_oct01_20_v1.py",
        "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v13.json",
        "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v13.md",
        "data/readiness/project_closure_2026_11/new_study_2026_hdf5_integrity_2026_12_09_v13.json",
        "outputs/new_study_2026/A1_UPSTREAM_POINTER_REFERENCE_INVENTORY_OCT01_20_V2.csv",
        "outputs/new_study_2026/A1_UPSTREAM_POINTER_REFERENCE_INVENTORY_OCT01_20_V2.json",
        "outputs/new_study_2026/A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.csv",
        "outputs/new_study_2026/A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.json",
        "outputs/new_study_2026/A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.md",
        "README.md",
        "README.md.pre_v454_sync_20261209.bak",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v454_sync_20261209.bak",
        "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
        "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v454_sync_20261209.bak",
        "docs/PROJECT_STUDY_REGISTER_2026_12_09.md",
        "docs/PROJECT_STUDY_REGISTER_2026_12_09.md.pre_v454_sync_20261209.bak",
        "data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_09.md",
        "data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_09.md.pre_v454_sync_20261209.bak",
        "data/readiness/project_closure_2026_11/closure_status.json.pre_v454_20261209.bak",
        "scripts/audit_authoritative_manifest_pointer_consistency_2026_12_09_v453.py",
        "scripts/finalize_authoritative_manifest_v453_20261209.py",
        "scripts/update_closure_checkpoint_v453_20261209.py",
    ]
    for x in explicit:
        candidates.add(x)
    for pattern in (
        "scripts/*a1*pointer*",
        "scripts/*cldmsk*",
        "tests/*a1*pointer*",
        "tests/*cldmsk*",
        "outputs/new_study_2026/A1_PUBLIC_CLDMSK*",
        "outputs/new_study_2026/A1_UPSTREAM_POINTER*",
    ):
        for p in ROOT.glob(pattern):
            if p.is_file():
                candidates.add(p.relative_to(ROOT).as_posix())
    raw = ROOT / "data/raw/new_study_2026/public_cldmsk_l2_oct17_20"
    if raw.exists():
        for p in raw.rglob("*"):
            if p.is_file():
                candidates.add(p.relative_to(ROOT).as_posix())
    # Add only files not already represented by the parent.
    added = sorted(candidates - set(entries))
    changed = 0
    for rel, item in entries.items():
        p = ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(p)
        digest = sha(p)
        size = p.stat().st_size
        if digest != item["sha256"] or size != item["size_bytes"]:
            item["sha256"] = digest
            item["size_bytes"] = size
            changed += 1
    for rel in added:
        p = ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(p)
        entries[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    ordered = [entries[k] for k in sorted(entries)]
    payload = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 453,
        "entries": len(ordered),
        "file_count": len(ordered),
        "files": ordered,
        "note": "v452 plus complete 12-date A1 upstream pointer coverage audit, 13 independent public CLDMSK comparison granules and case-control evidence, v13 project-wide inventory and integrity register, updated study/closure documentation and backups. Original A1 VCM and L2G intermediates remain unresolved; project remains PARTIALLY_COMPLETE.",
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": PARENT_SHA,
            "entries": parent["entries"],
        },
    }
    DEST.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    digest = sha(DEST)
    Path(str(DEST) + ".sha256").write_text(f"{digest}  {DEST.name}\n", encoding="ascii")
    print(
        json.dumps(
            {
                "version": 453,
                "entries": len(ordered),
                "added_entries": len(added),
                "changed_existing_entries": changed,
                "sha256": digest,
                "added_paths": added,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
