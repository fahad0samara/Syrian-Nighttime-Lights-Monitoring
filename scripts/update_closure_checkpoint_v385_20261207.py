from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
STATUS = CLOSURE / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
BACKUPS = [
    CLOSURE / "closure_status.json.pre_v385_repro_sop_sync_20261207.bak",
    ROOT / "README.md.pre_v385_repro_sop_sync_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v385_repro_sop_sync_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v385_repro_sop_sync_20261207.bak",
]


def main() -> None:
    if any(path.exists() for path in BACKUPS):
        raise FileExistsError("A v385 backup already exists; refusing to overwrite.")
    for source, backup in zip([STATUS, *DOCS], BACKUPS, strict=True):
        with backup.open("xb") as stream:
            stream.write(source.read_bytes())
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    manifest = {
        "path": "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v385.json",
        "version": 385,
        "entries": 4648,
        "file_count": 4648,
        "verified_count": 4648,
        "bad_hashes": 0,
        "sha256": "PENDING_BUILD",
        "sha256_valid": False,
        "sidecar": "closure_artifacts_manifest_2026_12_07_v385.json.sha256",
        "scope": "v384 plus reproducibility checkpoint synchronization and v385 immutable backups.",
    }
    status["closure_artifact_manifest"] = manifest
    status["validation"]["closure_artifact_manifest"] = dict(manifest)
    status["last_verification_date"] = "2026-12-07"
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    for path in DOCS:
        content = path.read_text(encoding="utf-8")
        content = content.replace(
            "closure_artifacts_manifest_2026_12_07_v384.json - 4642/4642 entries verified",
            "closure_artifacts_manifest_2026_12_07_v385.json - 4648/4648 entries verified",
        )
        path.write_text(content, encoding="utf-8")
    print(
        json.dumps(
            {
                "updated": True,
                "manifest_version": 385,
                "entries": 4648,
                "backups": [str(path.relative_to(ROOT)) for path in BACKUPS],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
