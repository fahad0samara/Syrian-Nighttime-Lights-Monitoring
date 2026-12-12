from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_09_v446.json"
PARENT_SHA256 = "45a6115056a3e20fa9872691fe341886bb2b02d6a980b1c2ef62fdfc9feb75fd"
DESTINATION = CLOSURE / "closure_artifacts_manifest_2026_12_09_v447.json"
ADDED = [
    "scripts/audit_project_wide_inventory_20261209_v9.py",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v9.json",
    "data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v9.md",
    "data/readiness/project_closure_2026_11/new_study_2026_hdf5_integrity_2026_12_09_v9.json",
    "scripts/analyze_a1_l1b_to_a1_grid_collocation_oct17_20_v7.py",
    "outputs/new_study_2026/A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V7.json",
    "outputs/new_study_2026/A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V7.md",
    "tests/test_a1_l1b_source_collocation_oct17_20_v7.py",
    "data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_09.md",
    "data/raw/new_study_2026/upstream_geolocation_swaths/UPSTREAM_DNB_GEOLOCATION_ACQUISITION_MANIFEST_OCT17_20.json",
    "scripts/finalize_authoritative_manifest_v447_20261209.py",
    "scripts/update_closure_checkpoint_v447_20261209.py",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v447_20261209.bak",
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
        raise ValueError("v446 parent manifest or sidecar hash mismatch")

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    entries = {item["path"]: dict(item) for item in parent["files"]}
    if len(entries) != parent["entries"]:
        raise ValueError("Parent manifest contains duplicate paths")
    if set(ADDED) & set(entries):
        raise ValueError("An added path already exists in the parent manifest")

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
        raise ValueError(
            "closure_status.json must remain outside the manifest to avoid self-reference"
        )
    payload = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 447,
        "entries": len(ordered),
        "file_count": len(ordered),
        "files": ordered,
        "note": (
            "v446 plus the complete 9 December project-wide v9 inventory, 140-file "
            "October HDF5/NetCDF integrity register, 17 full-resolution geolocation "
            "swath acquisition manifest, 17-20 October A1-to-L1B source-grid diagnostic, "
            "full project-wide closure report, and refreshed source inventory regression tests. "
            "The 29-month archive remains one study within the larger project. "
            "No cross-platform, snow or dust correction is applied; release remains PARTIALLY_COMPLETE."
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
                "version": 447,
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
