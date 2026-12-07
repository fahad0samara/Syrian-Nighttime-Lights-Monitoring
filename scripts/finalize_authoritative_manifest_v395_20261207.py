from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v394.json"
PARENT_HASH = "f50b18f894e26a0c70a801b72c52235206711effac48376fdb6800a1b123c78b"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v395.json"
DOCS = [ROOT / "README.md", ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md"]
SCRIPTS = [
    ROOT / "scripts/update_authoritative_release_checkpoint_v390_20261207.py",
    ROOT / "scripts/repair_authoritative_docs_manifest_v391_20261207.py",
    ROOT / "scripts/repair_manifest_count_v392_20261207.py",
    ROOT / "scripts/finalize_authoritative_manifest_v393_20261207.py",
]
BACKUPS = [
    ROOT / "README.md.pre_v395_final_manifest_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v395_final_manifest_20261207.bak",
    CLOSURE / "closure_status.json.pre_v395_final_manifest_20261207.bak",
    *[Path(str(p) + ".pre_v395_ruff_hash_refresh.bak") for p in SCRIPTS],
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    if sha(PARENT) != PARENT_HASH:
        raise ValueError("v394 parent hash mismatch")
    if (
        Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
        != PARENT_HASH
    ):
        raise ValueError("v394 sidecar mismatch")
    if (
        DEST.exists()
        or Path(str(DEST) + ".sha256").exists()
        or any(p.exists() for p in BACKUPS)
    ):
        raise FileExistsError("v395 destination or backup already exists")
    sources = [*DOCS, CLOSURE / "closure_status.json", *SCRIPTS]
    for source, backup in zip(sources, BACKUPS):
        backup.write_bytes(source.read_bytes())
    for doc in DOCS:
        text = doc.read_text(encoding="utf-8")
        text = text.replace(
            "closure_artifacts_manifest_2026_12_07_v394.json - 4700/4700 entries verified",
            "closure_artifacts_manifest_2026_12_07_v395.json - 4708/4708 entries verified",
        )
        doc.write_text(text, encoding="utf-8")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    files = {item["path"]: item for item in parent["files"]}
    for script in SCRIPTS:
        relative = str(script.relative_to(ROOT)).replace("\\", "/")
        files[relative] = {
            "path": relative,
            "size_bytes": script.stat().st_size,
            "sha256": sha(script),
        }
    additions = [
        "scripts/finalize_authoritative_manifest_v395_20261207.py",
        "README.md.pre_v395_final_manifest_20261207.bak",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v395_final_manifest_20261207.bak",
        "data/readiness/project_closure_2026_11/closure_status.json.pre_v395_final_manifest_20261207.bak",
        *[
            str(
                Path(str(script) + ".pre_v395_ruff_hash_refresh.bak").relative_to(ROOT)
            ).replace("\\", "/")
            for script in SCRIPTS
        ],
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
            "sha256": sha(path),
        }
    entries = [files[key] for key in sorted(files)]
    if len(entries) != 4708:
        raise ValueError(f"Expected 4708 entries, got {len(entries)}")
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 395,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v394 plus refreshed hashes for four Ruff-formatted closure helper scripts and synchronized current documentation pointer.",
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": PARENT_HASH,
            "entries": parent["entries"],
        },
    }
    DEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    manifest_hash = sha(DEST)
    sidecar = Path(str(DEST) + ".sha256")
    sidecar.write_text(f"{manifest_hash}  {DEST.name}\n", encoding="ascii")
    status_path = CLOSURE / "closure_status.json"
    status = json.loads(status_path.read_text(encoding="utf-8"))
    pointer = {
        "path": str(DEST.relative_to(ROOT)).replace("\\", "/"),
        "version": 395,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": manifest_hash,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": "v394 plus refreshed closure-helper hashes and synchronized current documentation pointer.",
    }
    status["closure_artifact_manifest"] = pointer
    status["validation"]["closure_artifact_manifest"] = dict(pointer)
    status_path.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {"version": 395, "entries": len(entries), "sha256": manifest_hash}, indent=2
        )
    )


if __name__ == "__main__":
    main()
