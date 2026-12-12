from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_09_v451.json"
PARENT_SHA256 = "090de500c97b7b24c8ad2b25acc5d2f36c52a749faed2e139b5959781bd1d05b"
DESTINATION = CLOSURE / "closure_artifacts_manifest_2026_12_09_v452.json"
ADDED = [
    "scripts/audit_project_wide_inventory_20261209_v10.py",
    "scripts/download_vnp03mod_geolocation_oct17_20.py",
    "scripts/screen_a1_qf_cloud_mask_residual_tail_oct17_20.py",
    "scripts/verify_a1_upstream_geolocation_inputs_oct17_20.py",
    "scripts/update_oct17_20_cloudmask_closure_docs_20261209.py",
    "tests/test_a1_mod_geolocation_cloudmask_gate_20261209.py",
    "scripts/finalize_authoritative_manifest_v452_20261209.py",
    "scripts/update_closure_checkpoint_v452_20261209.py",
    "data/raw/new_study_2026/upstream_cloudmask_inputs/A1_CLOUDMASK_MOD_GEO_ACQUISITION_MANIFEST_OCT17_20.json",
    "outputs/new_study_2026/A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.csv",
    "outputs/new_study_2026/A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.json",
    "outputs/new_study_2026/A1_UPSTREAM_GEOLOCATION_VERIFICATION_OCT17_20_V1.json",
    "outputs/new_study_2026/A1_UPSTREAM_GEOLOCATION_VERIFICATION_OCT17_20_V1.md",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v10.json",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v10.md",
    "data/readiness/project_closure_2026_11/new_study_2026_hdf5_integrity_2026_12_09_v10.json",
    "data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_09.md.pre_mod_geolocation_20261209.bak",
    "docs/PROJECT_STUDY_REGISTER_2026_12_09.md.pre_mod_geolocation_20261209.bak",
    "README.md.pre_mod_geolocation_20261209.bak",
    "outputs/new_study_2026/README.md.pre_mod_geolocation_20261209.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v452_20261209.bak",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v452_sync_20261209.bak",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v452_sync_20261209.bak",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    if DESTINATION.exists() or Path(str(DESTINATION) + ".sha256").exists():
        raise FileExistsError(DESTINATION)
    parent_digest = sha256(PARENT)
    sidecar = Path(str(PARENT) + ".sha256")
    if (
        parent_digest != PARENT_SHA256
        or sidecar.read_text(encoding="ascii").split()[0] != PARENT_SHA256
    ):
        raise ValueError("v451 parent manifest or sidecar hash mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    entries = {item["path"]: dict(item) for item in parent["files"]}
    if len(entries) != parent["entries"] or set(ADDED) & set(entries):
        raise ValueError("Parent manifest duplicate paths or added-path overlap")

    changed_existing = 0
    for relative, item in entries.items():
        path = ROOT / relative
        if not path.is_file():
            raise FileNotFoundError(path)
        current_hash = sha256(path)
        current_size = path.stat().st_size
        if item["sha256"] != current_hash or item["size_bytes"] != current_size:
            changed_existing += 1
            item["sha256"] = current_hash
            item["size_bytes"] = current_size

    for relative in ADDED:
        path = ROOT / relative
        if not path.is_file():
            raise FileNotFoundError(path)
        entries[relative] = {
            "path": relative,
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path),
        }

    ordered = [entries[key] for key in sorted(entries)]
    if "data/readiness/project_closure_2026_11/closure_status.json" in entries:
        raise ValueError("closure_status.json must remain outside the manifest")
    payload = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 452,
        "entries": len(ordered),
        "file_count": len(ordered),
        "files": ordered,
        "note": (
            "v451 plus October 17-20 MOD-resolution geolocation acquisition and independent "
            "17-file integrity verification, A1 output-mask residual-tail screen, explicit "
            "VCM license gate, refreshed v10 project inventory/integrity register and "
            "synchronized closure documentation. Project remains PARTIALLY_COMPLETE."
        ),
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": PARENT_SHA256,
            "entries": parent["entries"],
        },
    }
    DESTINATION.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    digest = sha256(DESTINATION)
    Path(str(DESTINATION) + ".sha256").write_text(
        f"{digest}  {DESTINATION.name}\n", encoding="ascii"
    )
    print(
        json.dumps(
            {
                "version": 452,
                "entries": len(ordered),
                "changed_existing_entries": changed_existing,
                "added_entries": len(ADDED),
                "sha256": digest,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
