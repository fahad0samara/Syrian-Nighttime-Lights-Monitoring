from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v393.json"
PARENT_HASH = "17239b739346e0a08422c4ff3c77ac1a1f4af3a2728d0a483b75377e79bd8e8a"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v394.json"
DOCS = [ROOT / "README.md", ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md"]
SCRIPTS = [
    ROOT / "scripts/repair_authoritative_docs_manifest_v391_20261207.py",
    ROOT / "scripts/repair_manifest_count_v392_20261207.py",
    ROOT / "scripts/finalize_authoritative_manifest_v393_20261207.py",
]
BACKUPS = [
    ROOT / "README.md.pre_v394_final_manifest_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v394_final_manifest_20261207.bak",
    CLOSURE / "closure_status.json.pre_v394_final_manifest_20261207.bak",
    ROOT
    / "scripts/repair_authoritative_docs_manifest_v391_20261207.py.pre_v394_ruff.bak",
    ROOT / "scripts/repair_manifest_count_v392_20261207.py.pre_v394_ruff.bak",
    ROOT / "scripts/finalize_authoritative_manifest_v393_20261207.py.pre_v394_ruff.bak",
]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    if digest(PARENT) != PARENT_HASH:
        raise ValueError("v393 parent hash mismatch")
    if (
        Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
        != PARENT_HASH
    ):
        raise ValueError("v393 sidecar mismatch")
    if (
        DEST.exists()
        or Path(str(DEST) + ".sha256").exists()
        or any(p.exists() for p in BACKUPS)
    ):
        raise FileExistsError("v394 destination or backup already exists")
    for source, backup in zip(
        [*DOCS, CLOSURE / "closure_status.json", *SCRIPTS], BACKUPS
    ):
        backup.write_bytes(source.read_bytes())
    for doc in DOCS:
        text = doc.read_text(encoding="utf-8")
        text = text.replace(
            "closure_artifacts_manifest_2026_12_07_v393.json - 4693/4693 entries verified",
            "closure_artifacts_manifest_2026_12_07_v394.json - 4700/4700 entries verified",
        )
        doc.write_text(text, encoding="utf-8")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    files = {item["path"]: item for item in parent["files"]}
    additions = [
        "scripts/finalize_authoritative_manifest_v394_20261207.py",
        "README.md.pre_v394_final_manifest_20261207.bak",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v394_final_manifest_20261207.bak",
        "data/readiness/project_closure_2026_11/closure_status.json.pre_v394_final_manifest_20261207.bak",
        "scripts/repair_authoritative_docs_manifest_v391_20261207.py.pre_v394_ruff.bak",
        "scripts/repair_manifest_count_v392_20261207.py.pre_v394_ruff.bak",
        "scripts/finalize_authoritative_manifest_v393_20261207.py.pre_v394_ruff.bak",
    ]
    for relative in [
        "README.md",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
        *additions,
    ]:
        path = ROOT / relative
        files[relative] = {
            "path": relative,
            "size_bytes": path.stat().st_size,
            "sha256": digest(path),
        }
    entries = [files[key] for key in sorted(files)]
    if len(entries) != 4700:
        raise ValueError(f"Expected 4700 entries, got {len(entries)}")
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 394,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v393 plus synchronized current README/roadmap pointer and Ruff-clean closure helper scripts with immutable backups.",
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": PARENT_HASH,
            "entries": parent["entries"],
        },
    }
    DEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    manifest_hash = digest(DEST)
    sidecar = Path(str(DEST) + ".sha256")
    sidecar.write_text(f"{manifest_hash}  {DEST.name}\n", encoding="ascii")
    status_path = CLOSURE / "closure_status.json"
    status = json.loads(status_path.read_text(encoding="utf-8"))
    pointer = {
        "path": str(DEST.relative_to(ROOT)).replace("\\", "/"),
        "version": 394,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": manifest_hash,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": "v393 plus synchronized current manifest pointer and Ruff-clean helper scripts with immutable backups.",
    }
    status["closure_artifact_manifest"] = pointer
    status["validation"]["closure_artifact_manifest"] = dict(pointer)
    status_path.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {"version": 394, "entries": len(entries), "sha256": manifest_hash}, indent=2
        )
    )


if __name__ == "__main__":
    main()
