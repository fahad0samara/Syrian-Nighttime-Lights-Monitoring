"""Build local closure manifest v442 after Issue 871 / C2 lineage decision."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_08_v440.json"
OUTPUT = CLOSURE / "closure_artifacts_manifest_2026_12_08_v442.json"
STATUS = CLOSURE / "closure_status.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_write(path: Path, payload: bytes) -> None:
    temporary = path.with_name(path.name + ".v442.tmp")
    temporary.write_bytes(payload)
    os.replace(temporary, path)


def main() -> None:
    parent_sidecar = Path(str(PARENT) + ".sha256")
    if sha256(PARENT) != parent_sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v439 sidecar mismatch")

    parent = json.loads(PARENT.read_text(encoding="utf-8-sig"))
    index = {item["path"]: dict(item) for item in parent["files"]}
    included = [
        "docs/release_candidate_2026_11/ISSUE871_COLLECTION2_LINEAGE_DECISION_2026_12_08.md",
        "data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_07.md",
        "README.md",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
        "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
        "scripts/finalize_authoritative_manifest_v442_20261208.py",
        "data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_07.md",
        "tests/test_snpp_issue871_collection2_lineage_decision_20261208.py",
    ]
    for relative in included:
        path = ROOT / relative
        if not path.is_file():
            raise RuntimeError(f"missing artifact: {relative}")
        index[relative] = {
            "path": relative,
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path),
        }

    files = [index[key] for key in sorted(index)]
    if any(Path(item["path"]).is_absolute() for item in files):
        raise RuntimeError("absolute path remains")
    for item in files:
        path = ROOT / item["path"]
        if (
            not path.is_file()
            or path.stat().st_size != item["size_bytes"]
            or sha256(path) != item["sha256"]
        ):
            raise RuntimeError(f"artifact verification failed: {item['path']}")

    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 442,
        "entries": len(files),
        "file_count": len(files),
        "files": files,
        "note": (
            "v439 plus 8 December 2026 Collection 2 / Issue 871 lineage decision, "
            "corrected family-level LUT interpretation and focused regression test; "
            "release remains PARTIALLY_COMPLETE; closure_status and manifest/sidecar "
            "excluded to avoid self-reference."
        ),
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": sha256(PARENT),
            "entries": parent["entries"],
        },
    }
    payload = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode(
        "utf-8"
    )
    atomic_write(OUTPUT, payload)
    digest = sha256(OUTPUT)
    sidecar = Path(str(OUTPUT) + ".sha256")
    atomic_write(sidecar, f"{digest}  {OUTPUT.name}\n".encode("ascii"))

    status = json.loads(STATUS.read_text(encoding="utf-8-sig"))
    record = {
        "path": OUTPUT.relative_to(ROOT).as_posix(),
        "version": 442,
        "entries": len(files),
        "file_count": len(files),
        "verified_count": len(files),
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": manifest["note"],
    }
    status["closure_artifact_manifest"] = record
    status.setdefault("validation", {})["closure_artifact_manifest"] = dict(record)
    atomic_write(
        STATUS,
        (json.dumps(status, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    )

    if sha256(OUTPUT) != sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v442 sidecar mismatch")
    final_status = json.loads(STATUS.read_text(encoding="utf-8-sig"))
    if (
        final_status["closure_artifact_manifest"]
        != final_status["validation"]["closure_artifact_manifest"]
        or final_status.get("release_status") != "PARTIALLY_COMPLETE"
    ):
        raise RuntimeError("closure status pointer mismatch")
    for item in files:
        path = ROOT / item["path"]
        if (
            not path.is_file()
            or path.stat().st_size != item["size_bytes"]
            or sha256(path) != item["sha256"]
        ):
            raise RuntimeError(f"post-publication mismatch: {item['path']}")

    print(
        json.dumps(
            {
                "version": 442,
                "entries": len(files),
                "unique_paths": len({item["path"] for item in files}),
                "absolute_paths": sum(
                    Path(item["path"]).is_absolute() for item in files
                ),
                "bad_hashes": 0,
                "sha256": digest,
                "sidecar_valid": True,
                "parent_v440_valid": sha256(PARENT)
                == parent_sidecar.read_text(encoding="ascii").split()[0],
                "status_pointers_equal": True,
                "release_status": final_status.get("release_status"),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
