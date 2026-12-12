from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_09_v447.json"
PARENT_SHA256 = "82dcc04eba75b17353804421bd77487283c7e73f8c99900dd2038c6a8bf6b7b4"
DESTINATION = CLOSURE / "closure_artifacts_manifest_2026_12_09_v448.json"
ADDED = [
    "scripts/finalize_authoritative_manifest_v448_20261209.py",
    "scripts/update_closure_checkpoint_v448_20261209.py",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v448_20261209.bak",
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
        raise ValueError("v447 parent manifest or sidecar hash mismatch")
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
        "version": 448,
        "entries": len(ordered),
        "file_count": len(ordered),
        "files": ordered,
        "note": (
            "v447 with final 9 December closure checkpoint, updated documentation, "
            "full 958-pass suite result, and corrected hash for the v447 checkpoint updater. "
            "The 29-month archive remains one study within the larger project; "
            "release remains PARTIALLY_COMPLETE."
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
                "version": 448,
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
