from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
PARENT = C / "closure_artifacts_manifest_2026_12_06_v379.json"
PARENT_HASH = "802139d816a07baba12655b356c94cf7af2967e6c1c5f0d5281ee81cf2ba7f25"
DEST = C / "closure_artifacts_manifest_2026_12_07_v380.json"
NEW = [
    "README.md",
    "README.md.pre_v380_20261207.bak",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v380_20261207.bak",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v380_20261207.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v380_20261207.bak",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/artifact_manifest.json",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_a1_brightness_stratified_summary.csv",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_a1_governorate_stratified_summary.csv",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_a1_pixel_and_cell_summary.csv",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_a2_snow_flag_and_residual_summary.csv",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_ims_cell_residuals.csv",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_time_qa_diagnostics.csv",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/daily_viirs_snow_event_pixel_residual_summary.json",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/README.md",
    "data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/snow_effect_decision_note.md",
    "data/readiness/project_closure_2026_11/independent_validation_source_inventory_2026_12_06_v1.json",
    "data/readiness/project_closure_2026_11/independent_validation_source_inventory_2026_12_06_v1.md",
    "scripts/audit_viirs_daily_snow_event_pixel_residual_2024_2025.py",
    "scripts/audit_independent_validation_source_inventory_20261206.py",
    "tests/test_viirs_daily_snow_event_pixel_residual_2024_2025.py",
    "tests/test_independent_validation_source_inventory.py",
    "scripts/update_closure_checkpoint_v380_20261207.py",
    "scripts/build_closure_artifacts_manifest_v380_20261207.py",
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError(DEST)
    if sha(PARENT) != PARENT_HASH:
        raise ValueError("Parent manifest hash mismatch")
    side = Path(str(PARENT) + ".sha256")
    if not side.is_file() or side.read_text(encoding="ascii").split()[0] != PARENT_HASH:
        raise ValueError("Parent sidecar mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    files = {item["path"]: item for item in parent["files"]}
    before = set(files)
    for rel in NEW:
        path = ROOT / rel
        if not path.is_file():
            raise FileNotFoundError(path)
        files[rel] = {
            "path": rel,
            "size_bytes": path.stat().st_size,
            "sha256": sha(path),
        }
    entries = [files[key] for key in sorted(files)]
    if len(entries) != 4253:
        raise ValueError(f"Unexpected v380 count: {len(entries)}")
    result = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 380,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v379 plus the three-event daily VIIRS snow residual analysis, refreshed 2026-12-06 source inventory, 938-test full-suite checkpoint, updated authoritative documentation and preserved pre-update backups. Production data unchanged.",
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
