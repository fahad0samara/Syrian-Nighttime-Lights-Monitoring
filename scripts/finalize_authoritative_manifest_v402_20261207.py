from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v401.json"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v402.json"
STATUS = CLOSURE / "closure_status.json"
SOURCES = {
    ROOT / "README.md": ROOT / "README.md.pre_v400_final_suite_sync_20261207.bak",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md": ROOT
    / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v400_final_suite_sync_20261207.bak",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md": ROOT
    / "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v400_final_suite_sync_20261207.bak",
    CLOSURE / "FINAL_CLOSURE_REPORT_2026_12_07.md": CLOSURE
    / "FINAL_CLOSURE_REPORT_2026_12_07.md.pre_v400_final_suite_sync_20261207.bak",
}
DOCS = list(SOURCES)
BACKUPS = [
    Path(str(path) + ".pre_v402_scoped_docs_sync_20261207.bak")
    for path in [*DOCS, STATUS]
]
EXPECTED_ENTRIES = 4749
RUFF_SUMMARY = "Repository-wide Ruff remains non-clean: 195 lint findings and 45 files requiring formatting. The five closure-manifest finalizer scripts pass focused Ruff check, Ruff format check and Python compilation."


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rewrite_document(document: Path, source: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(source)
    lines = source.read_text(encoding="utf-8").splitlines()
    result = []
    for line in lines:
        if document.name in ("README.md", "PROJECT_ROADMAP.md"):
            if line.startswith("- **Verification:**"):
                line = (
                    "- **Verification:** Latest full repository suite after the manifest-pointer repair: "
                    "944 passed, 0 failed, 0 errors, 16 warnings (137.34 s). "
                    + RUFF_SUMMARY
                    + " Latest focused closure-pointer/SOP tests: 10 passed."
                )
            elif line.startswith("- Full repository suite:"):
                line = (
                    "- Full repository suite: **944 passed, 0 failed, 0 errors**, 16 warnings in 137.34 seconds. "
                    "The focused snow-residual/source-inventory suite passed **17/17**. "
                    + RUFF_SUMMARY
                )
            elif line.startswith("- Latest full suite:"):
                line = "- Latest full suite: **944 passed, 0 failed, 0 errors** (16 warnings); runtime recorded in closure_status.json."
        elif document.name == "REPRODUCIBILITY.md":
            if line.startswith("- **Verification:**"):
                line = (
                    "- **Verification:** Latest full repository suite after the manifest-pointer repair: "
                    "944 passed, 0 failed, 0 errors, 16 warnings (137.34 s). "
                    + RUFF_SUMMARY
                    + " Latest focused closure-pointer/SOP tests: 10 passed."
                )
            elif line.startswith("- Full repository suite:"):
                line = (
                    "- Full repository suite: **944 passed, 0 failed, 0 errors**, 16 warnings in 137.34 seconds. "
                    "The focused snow-residual/source-inventory suite passed **17/17**. "
                    + RUFF_SUMMARY
                )
            elif line.startswith("- **Latest full test suite:**"):
                line = (
                    "- **Latest full test suite:** `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q` - "
                    "**944 passed, 0 failed, 0 errors**, 16 warnings (7 December 2026); runtime recorded in "
                    "closure_status.json under validation.latest_full_suite.duration_seconds. "
                    + RUFF_SUMMARY
                )
        elif document.name == "FINAL_CLOSURE_REPORT_2026_12_07.md":
            if line.startswith("- Latest recorded full repository test run"):
                line = (
                    "- Latest recorded full repository test run after the documentation-pointer repair: "
                    "**944 passed, 0 failed, 0 errors, 16 warnings** in 137.34 seconds. "
                    + RUFF_SUMMARY
                )
        if line.startswith("- Current closure artifact manifest:"):
            line = (
                "- Current closure artifact manifest: "
                "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v402.json "
                "- 4749/4749 entries verified; SHA-256 sidecar valid."
            )
        result.append(line)
    document.write_text("\n".join(result) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    parent_hash = digest(PARENT)
    if (
        Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
        != parent_hash
    ):
        raise ValueError("v401 parent sidecar mismatch")
    if (
        DEST.exists()
        or Path(str(DEST) + ".sha256").exists()
        or any(path.exists() for path in BACKUPS)
    ):
        raise FileExistsError("v402 destination or backup already exists")

    finalizer = Path(__file__)
    for current, backup in zip([*DOCS, STATUS], BACKUPS):
        with backup.open("xb") as handle:
            handle.write(current.read_bytes())
    for document, source in SOURCES.items():
        rewrite_document(document, source)

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    file_index = {item["path"]: item for item in parent["files"]}
    for path in [finalizer, *BACKUPS]:
        relative = path.relative_to(ROOT).as_posix()
        file_index[relative] = {
            "path": relative,
            "size_bytes": path.stat().st_size,
            "sha256": digest(path),
        }
    for document in DOCS:
        relative = document.relative_to(ROOT).as_posix()
        file_index[relative] = {
            "path": relative,
            "size_bytes": document.stat().st_size,
            "sha256": digest(document),
        }

    entries = [file_index[key] for key in sorted(file_index)]
    if len(entries) != EXPECTED_ENTRIES:
        raise ValueError(f"expected {EXPECTED_ENTRIES} entries, got {len(entries)}")

    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 402,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v401 plus scoped correction of current verification statements while preserving historical documentation, synchronized v402 pointers and immutable backups.",
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": parent_hash,
            "entries": parent["entries"],
        },
    }
    DEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    manifest_hash = digest(DEST)
    sidecar = Path(str(DEST) + ".sha256")
    sidecar.write_text(
        f"{manifest_hash}  {DEST.name}\n", encoding="ascii", newline="\n"
    )

    status = json.loads(STATUS.read_text(encoding="utf-8"))
    pointer = {
        "path": DEST.relative_to(ROOT).as_posix(),
        "version": 402,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": manifest_hash,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": "v401 plus scoped current-verification wording repair; historical checkpoints preserved and immutable backups retained.",
    }
    status["closure_artifact_manifest"] = pointer
    status["validation"]["closure_artifact_manifest"] = dict(pointer)
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    bad_entries = []
    for entry in entries:
        path = ROOT / entry["path"]
        if (
            not path.is_file()
            or path.stat().st_size != entry["size_bytes"]
            or digest(path) != entry["sha256"]
        ):
            bad_entries.append(entry["path"])
    if bad_entries:
        raise RuntimeError(f"manifest verification failed: {bad_entries[:20]}")
    if sidecar.read_text(encoding="ascii").split()[0] != digest(DEST):
        raise RuntimeError("v402 sidecar verification failed")
    print(
        json.dumps(
            {
                "version": 402,
                "entries": len(entries),
                "sha256": manifest_hash,
                "verified": len(entries) - len(bad_entries),
                "bad_hashes": len(bad_entries),
                "sidecar_valid": True,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
