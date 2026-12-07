from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v383.json"
PARENT_HASH = "d3a61d76d1b5be16fa7affce23e9ac2478707bc5052a7975aa27925a758f2754"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v384.json"
SCREEN = CLOSURE / "mcd19a2_syria_116date_dust_model_screen_2023_2025_20261207"
EVENT = CLOSURE / "mcd19a2_syria_116date_dust_event_concentration_20261207"
EXPLICIT = [
    "scripts/audit_mcd19a2_syria_116date_dust_model_screen_20261207.py",
    "scripts/summarize_mcd19a2_syria_116date_dust_model_screen_20261207.py",
    "scripts/update_closure_checkpoint_v384_20261207.py",
    "scripts/build_closure_artifacts_manifest_v384_20261207.py",
    "tests/test_mcd19a2_syria_116date_dust_model_screen_20261207.py",
    "tests/test_mcd19a2_syria_116date_dust_event_concentration_20261207.py",
    "README.md",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v384_mcd19a2_dust_screen_20261207.bak",
    "README.md.pre_v384_mcd19a2_dust_screen_20261207.bak",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v384_mcd19a2_dust_screen_20261207.bak",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v384_mcd19a2_dust_screen_20261207.bak",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError(f"Refusing existing v384 manifest: {DEST}")
    if sha256(PARENT) != PARENT_HASH:
        raise ValueError("v383 parent manifest hash mismatch")
    sidecar = Path(str(PARENT) + ".sha256")
    if sidecar.read_text(encoding="ascii").split()[0] != PARENT_HASH:
        raise ValueError("v383 parent sidecar mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    files = {item["path"]: item for item in parent["files"]}
    before = set(files)
    screen_files = sorted(path for path in SCREEN.rglob("*") if path.is_file())
    event_files = sorted(path for path in EVENT.rglob("*") if path.is_file())
    if len(screen_files) != 352:
        raise ValueError(
            f"Expected 352 MCD19A2 screen artifacts, found {len(screen_files)}"
        )
    if len(event_files) != 6:
        raise ValueError(
            f"Expected 6 event-concentration artifacts, found {len(event_files)}"
        )
    new_paths = [
        path.relative_to(ROOT).as_posix() for path in (*screen_files, *event_files)
    ] + EXPLICIT
    if len(new_paths) != 371 or len(set(new_paths)) != 371:
        raise ValueError(
            f"Unexpected v384 new-path count or duplicates: {len(new_paths)}"
        )
    overlap = set(new_paths) & before
    expected_overlap = {
        "README.md",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
        "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    }
    if overlap != expected_overlap:
        raise ValueError(f"Unexpected v384 parent overlap: {sorted(overlap)}")
    for relative in new_paths:
        path = ROOT / relative
        if not path.is_file():
            raise FileNotFoundError(path)
        files[relative] = {
            "path": relative,
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
    entries = [files[key] for key in sorted(files)]
    if len(entries) != 4642:
        raise ValueError(f"Unexpected v384 entry count: {len(entries)}")
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 384,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": (
            "v383 plus the 116-period MCD19A2 Syria dust-model screen, event-concentration "
            "and near-border AERONET cross-check evidence, regression tests and synchronized "
            "current closure documentation. Raw and production data unchanged."
        ),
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
                "new_entries": len(new_paths) - len(overlap),
                "screen_files": len(screen_files),
                "event_files": len(event_files),
                "sha256": digest,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
