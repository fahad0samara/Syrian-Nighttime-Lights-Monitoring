from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
P = C / "closure_artifacts_manifest_2026_12_07_v399.json"
D = C / "closure_artifacts_manifest_2026_12_07_v400.json"
STATUS = C / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    C / "FINAL_CLOSURE_REPORT_2026_12_07.md",
]
BACKUPS = [Path(str(p) + ".pre_v400_final_suite_sync_20261207.bak") for p in DOCS] + [
    Path(str(STATUS) + ".pre_v400_final_suite_sync_20261207.bak")
]
PASSED = 944
FAILED = 0
ERRORS = 0
WARNINGS = 16
DURATION = 137.34
RUFF = "Repository-wide Ruff is not clean: 195 existing lint violations and 45 files requiring formatting; no broad auto-fix was applied."


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ph = sha(P)
    if Path(str(P) + ".sha256").read_text(encoding="ascii").split()[0] != ph:
        raise ValueError("v399 sidecar mismatch")
    if (
        D.exists()
        or Path(str(D) + ".sha256").exists()
        or any(p.exists() for p in BACKUPS)
    ):
        raise FileExistsError("v400 destination or backup already exists")
    script = Path(__file__)
    for src, bak in zip([*DOCS, STATUS], BACKUPS):
        with bak.open("xb") as f:
            f.write(src.read_bytes())
    for doc in DOCS:
        t = doc.read_text(encoding="utf-8")
        t = t.replace(
            "closure_artifacts_manifest_2026_12_07_v399.json - 4728/4728 entries verified",
            "closure_artifacts_manifest_2026_12_07_v400.json - 4734/4734 entries verified",
        )
        t = (
            t.replace(
                "942 passed, 0 failed, 0 errors", "944 passed, 0 failed, 0 errors"
            )
            .replace("942 passed, 0 failed", "944 passed, 0 failed")
            .replace("143.64 s", "137.34 s")
            .replace("143.64 seconds", "137.34 seconds")
        )
        t = (
            t.replace("Ruff and format checks passed", RUFF)
            .replace("Ruff and Ruff format checks passed", RUFF)
            .replace(
                "Ruff check, Ruff format check, and Python compilation passed",
                RUFF + " Python compilation passed.",
            )
        )
        if doc.name in ("README.md", "PROJECT_ROADMAP.md"):
            t = t.replace(
                "Latest full repository suite before this documentation-only checkpoint:",
                "Latest full repository suite after the manifest-pointer repair:",
            )
            t = t.replace(
                "Latest full suite:", "Latest full suite after manifest-pointer repair:"
            )
            t = t.replace(
                "Latest focused closure-sync suite: 13 passed.",
                "Latest focused closure-pointer/SOP tests: 10 passed.",
            )
            t = t.replace(
                "This checkpoint does not claim a new full-suite run.",
                "The 7 December 2026 full-suite rerun completed after the pointer repair.",
            )
        if doc.name == "REPRODUCIBILITY.md":
            t = t.replace(
                "Latest full repository suite before this documentation-only checkpoint:",
                "Latest full repository suite after the manifest-pointer repair:",
            )
            t = t.replace(
                "Latest focused closure-sync suite: 13 passed. This checkpoint does not claim a new full-suite run.",
                "Latest focused closure-pointer/SOP tests: 10 passed. The full-suite rerun completed after the pointer repair.",
            )
        if doc.name == "FINAL_CLOSURE_REPORT_2026_12_07.md":
            t = t.replace(
                "This report is documentation-only; the full suite is not claimed to have been rerun after it.",
                "A full-suite rerun after the documentation-pointer repair completed successfully; this report records that result.",
            )
        doc.write_text(t, encoding="utf-8", newline="\n")
    parent = json.loads(P.read_text(encoding="utf-8"))
    files = {x["path"]: x for x in parent["files"]}
    for rel in [
        script.relative_to(ROOT).as_posix(),
        *[p.relative_to(ROOT).as_posix() for p in BACKUPS],
    ]:
        p = ROOT / rel
        files[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    for doc in DOCS:
        rel = doc.relative_to(ROOT).as_posix()
        files[rel] = {"path": rel, "size_bytes": doc.stat().st_size, "sha256": sha(doc)}
    entries = [files[k] for k in sorted(files)]
    if len(entries) != 4734:
        raise ValueError(f"expected 4734 entries, got {len(entries)}")
    m = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 400,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v399 plus verified full-suite rerun (944 passed), accurate repository-wide Ruff baseline, synchronized current docs/report and immutable pre-v400 backups.",
        "parent_manifest": {"path": P.name, "sha256": ph, "entries": parent["entries"]},
    }
    D.write_text(
        json.dumps(m, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    h = sha(D)
    Path(str(D) + ".sha256").write_text(
        f"{h}  {D.name}\n", encoding="ascii", newline="\n"
    )
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    suite = {
        "audit_date": "2026-12-07",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q --tb=short -r fE -p no:cacheprovider",
        "status": "PASS",
        "passed": PASSED,
        "failed": FAILED,
        "errors": ERRORS,
        "warnings": WARNINGS,
        "duration_seconds": DURATION,
        "ruff_check": "FAIL_195_EXISTING_VIOLATIONS",
        "ruff_format_check": "FAIL_45_FILES_REQUIRE_FORMATTING",
        "scope": "Full original-workspace suite after v399 current-manifest pointer repair; 944 tests passed. No source or production data changes were made by the pointer repair.",
    }
    status["latest_full_test_suite"] = dict(suite)
    status["validation"]["latest_full_suite"] = dict(suite)
    status["validation"]["latest_full_test_suite"] = dict(suite)
    status["latest_full_suite_after_manifest_pointer_repair_20261207"] = dict(suite)
    status["latest_focused_manifest_pointer_repair_suite_20261207"] = {
        "date": "2026-12-07",
        "passed": 10,
        "failed": 0,
        "errors": 0,
        "warnings": 0,
        "status": "PASS",
        "scope": "Current closure-status docs, README/roadmap/SOP pointer consistency and reproducibility SOP authority tests.",
    }
    ptr = {
        "path": D.relative_to(ROOT).as_posix(),
        "version": 400,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": h,
        "sha256_valid": True,
        "sidecar": D.name + ".sha256",
        "scope": "v399 plus full-suite 944/0 result, accurate Ruff baseline, synchronized README/roadmap/SOP/final report, and immutable pre-v400 backups.",
    }
    status["closure_artifact_manifest"] = ptr
    status["validation"]["closure_artifact_manifest"] = dict(ptr)
    checkpoint = status.get("authoritative_release_checkpoint_2026_12_07", {})
    checkpoint["latest_full_suite_after_pointer_repair"] = dict(suite)
    checkpoint["note"] = (
        "Scientific status remains PARTIALLY_COMPLETE. A full suite rerun after the documentation/manifest pointer repair completed 944/944 tests; unresolved calibration-LUT provenance and independent dust/snow validation remain open."
    )
    status["authoritative_release_checkpoint_2026_12_07"] = checkpoint
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    bad = []
    for x in entries:
        p = ROOT / x["path"]
        if (
            not p.is_file()
            or p.stat().st_size != x["size_bytes"]
            or sha(p) != x["sha256"]
        ):
            bad.append(x["path"])
    if bad:
        raise RuntimeError(f"manifest verification failed: {bad[:20]}")
    if Path(str(D) + ".sha256").read_text(encoding="ascii").split()[0] != sha(D):
        raise RuntimeError("sidecar invalid")
    print(
        json.dumps(
            {
                "version": 400,
                "entries": len(entries),
                "sha256": h,
                "verified": len(entries) - len(bad),
                "bad_hashes": len(bad),
                "sidecar_valid": True,
                "suite": suite,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
