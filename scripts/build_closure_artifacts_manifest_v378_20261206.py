from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
PARENT = C / "closure_artifacts_manifest_2026_12_06_v377.json"
PARENT_HASH = "8c7a148d932a943e15cee55a0fcaace7b0d8d9f3e635050062464c79d01d7501"
DEST = C / "closure_artifacts_manifest_2026_12_06_v378.json"
NEW = [
    "README.md",
    "README.md.pre_earthcare_viirs_collocation_20261206.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_earthcare_viirs_profile_collocation_20261206.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v378_manifest_pointer_20261206.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v378_pointer_sync_20261206.bak",
    "data/readiness/project_closure_2026_11/earthcare_atlid_syria_pilot_20240820_20261206/ECA_EXBA_ATL_AER_2A_20240820T225749Z_20250904T170342Z_01307B.h5",
    "data/readiness/project_closure_2026_11/earthcare_atlid_syria_pilot_20240820_20261206/ECA_EXBA_ATL_AER_2A_20240820T225749Z_20250904T170342Z_01307B.h5.metadata.json",
    "data/readiness/project_closure_2026_11/earthcare_atlid_syria_pilot_20240820_20261206/earthcare_20240820_download_report.json",
    "data/readiness/project_closure_2026_11/earthcare_atlid_syria_pilot_20240923_20261206/ECA_EXBA_ATL_AER_2A_20240923T225504Z_20250906T200747Z_01836B.h5",
    "data/readiness/project_closure_2026_11/earthcare_atlid_syria_pilot_20240923_20261206/ECA_EXBA_ATL_AER_2A_20240923T225504Z_20250906T200747Z_01836B.h5.metadata.json",
    "data/readiness/project_closure_2026_11/earthcare_atlid_syria_pilot_20240923_20261206/earthcare_20240923_download_report.json",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_20261206/README.md",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_20261206/earthcare_viirs_profile_level_pixel_matches_20240820.csv",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_20261206/earthcare_viirs_profile_level_pixel_matches_20240820_20261206.json",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_v2_20261206/README.md",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_v2_20261206/earthcare_viirs_profile_level_pixel_matches_20240820.csv",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_v2_20261206/earthcare_viirs_profile_level_pixel_matches_20240820_20261206.json",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_v3_20261206/README.md",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_v3_20261206/earthcare_viirs_profile_level_pixel_matches_20240820.csv",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_v3_20261206/earthcare_viirs_profile_level_pixel_matches_20240820_20261206.json",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_v4_20261206/README.md",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_v4_20261206/earthcare_viirs_profile_level_pixel_matches_20240820.csv",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_v4_20261206/earthcare_viirs_profile_level_pixel_matches_20240820_20261206.json",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240923_20261206/README.md",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240923_20261206/earthcare_viirs_profile_level_pixel_matches_20240923.csv",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240923_20261206/earthcare_viirs_profile_level_pixel_matches_20240923_20261206.json",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240923_v2_20261206/README.md",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240923_v2_20261206/earthcare_viirs_profile_level_pixel_matches_20240923.csv",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240923_v2_20261206/earthcare_viirs_profile_level_pixel_matches_20240923_20261206.json",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240923_v3_20261206/README.md",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240923_v3_20261206/earthcare_viirs_profile_level_pixel_matches_20240923.csv",
    "data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240923_v3_20261206/earthcare_viirs_profile_level_pixel_matches_20240923_20261206.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VJ146A1.A2024233.h21v05.002.2024234070831.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VJ146A1.A2024233.h21v05.002.2024234070831.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VJ146A1.A2024233.h22v05.002.2024234070831.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VJ146A1.A2024233.h22v05.002.2024234070831.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VJ146A2.A2024233.h21v05.002.2024247202419.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VJ146A2.A2024233.h21v05.002.2024247202419.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VJ146A2.A2024233.h22v05.002.2024247202056.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VJ146A2.A2024233.h22v05.002.2024247202056.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VNP46A1.A2024233.h21v05.002.2025014133551.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VNP46A1.A2024233.h21v05.002.2025014133551.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VNP46A1.A2024233.h22v05.002.2025014133553.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VNP46A1.A2024233.h22v05.002.2025014133553.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VNP46A2.A2024233.h21v05.002.2025042000150.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VNP46A2.A2024233.h21v05.002.2025042000150.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VNP46A2.A2024233.h22v05.002.2025042000202.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206/VNP46A2.A2024233.h22v05.002.2025042000202.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VJ146A1.A2024267.h21v05.002.2024268073401.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VJ146A1.A2024267.h21v05.002.2024268073401.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VJ146A1.A2024267.h22v05.002.2024268073403.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VJ146A1.A2024267.h22v05.002.2024268073403.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VJ146A2.A2024267.h21v05.002.2024275170553.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VJ146A2.A2024267.h21v05.002.2024275170553.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VJ146A2.A2024267.h22v05.002.2024275174256.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VJ146A2.A2024267.h22v05.002.2024275174256.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VNP46A1.A2024267.h21v05.002.2024338132343.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VNP46A1.A2024267.h21v05.002.2024338132343.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VNP46A1.A2024267.h22v05.002.2024338132808.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VNP46A1.A2024267.h22v05.002.2024338132808.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VNP46A2.A2024267.h21v05.002.2025043005418.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VNP46A2.A2024267.h21v05.002.2025043005418.h5.metadata.json",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VNP46A2.A2024267.h22v05.002.2025042233041.h5",
    "data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206/VNP46A2.A2024267.h22v05.002.2025042233041.h5.metadata.json",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_earthcare_viirs_collocation_20261206.bak",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_earthcare_viirs_collocation_20261206.bak",
    "scripts/audit_earthcare_viirs_profile_pixel_collocation_20240820_20261206.py",
    "scripts/audit_earthcare_viirs_profile_pixel_collocation_20240923_20261206.py",
    "scripts/build_closure_artifacts_manifest_v378_20261206.py",
    "tests/test_earthcare_viirs_profile_pixel_collocation_20240820_20261206.py",
    "tests/test_earthcare_viirs_profile_pixel_collocation_20240923_20261206.py",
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
        raise ValueError("Unexpected v378 count")
    result = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 378,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v377 plus authenticated 20 Aug and 23 Sep 2024 EarthCARE/VIIRS daily HDF5 inputs, sidecars, profile-level CSV/JSON evidence, audit scripts/tests, updated interpretation docs and exclusive closure-status backups. Full suite: 924 passed, zero failed/errors, 16 warnings, 125.31 seconds. Production data unchanged.",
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
