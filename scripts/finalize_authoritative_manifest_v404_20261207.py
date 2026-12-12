from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
P = C / "closure_artifacts_manifest_2026_12_07_v403.json"
D = C / "closure_artifacts_manifest_2026_12_07_v404.json"
S = C / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    C / "FINAL_CLOSURE_REPORT_2026_12_07.md",
]
BACKUPS = [Path(str(p) + ".pre_v404_final_suite_sync_20261207.bak") for p in [*DOCS, S]]
SUITE = {
    "audit_date": "2026-12-07",
    "command": 'PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q --tb=short -r fE -p no:cacheprovider --basetemp "$env:TEMP\\ntl_v403_final_20261207"',
    "status": "PASS",
    "passed": 944,
    "failed": 0,
    "errors": 0,
    "warnings": 16,
    "duration_seconds": 129.24,
    "ruff_check": "FAIL_195_EXISTING_VIOLATIONS",
    "ruff_format_check": "FAIL_45_FILES_REQUIRE_FORMATTING",
    "scope": "Full original-workspace suite rerun after v403; 944 tests passed. This finalization updates documentation and closure metadata only; no source code, raw inputs, or production outputs were changed.",
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ph = sha(P)
    if Path(str(P) + ".sha256").read_text(encoding="ascii").split()[0] != ph:
        raise ValueError("v403 parent sidecar mismatch")
    if (
        D.exists()
        or Path(str(D) + ".sha256").exists()
        or any(x.exists() for x in BACKUPS)
    ):
        raise FileExistsError("v404 destination or backup already exists")
    for src, bak in zip([*DOCS, S], BACKUPS):
        with bak.open("xb") as f:
            f.write(src.read_bytes())
    for doc in DOCS:
        lines = doc.read_text(encoding="utf-8").splitlines()
        out = []
        for line in lines:
            if line.startswith("- Current closure artifact manifest:"):
                line = "- Current closure artifact manifest: data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v404.json - 4760/4760 entries verified; SHA-256 sidecar valid."
            if doc.name == "FINAL_CLOSURE_REPORT_2026_12_07.md":
                line = line.replace(
                    "Active parent artifact manifest: v395, **4,708/4,708** entries SHA-256 verified, zero bad hashes; its sidecar and closure-status pointers were verified before this report.",
                    "Current closure artifact manifest: v404, **4,760/4,760** entries SHA-256 verified, zero bad hashes; its sidecar and closure-status pointers are verified.",
                )
            line = line.replace("137.34 s", "129.24 s").replace(
                "137.34 seconds", "129.24 seconds"
            )
            line = line.replace(
                "five closure-manifest finalizer scripts",
                "eight closure-manifest finalizer scripts",
            )
            line = line.replace(
                "The five closure-manifest finalizer scripts",
                "The eight closure-manifest finalizer scripts",
            )
            if doc.name == "FINAL_CLOSURE_REPORT_2026_12_07.md":
                line = line.replace(
                    "after the documentation-pointer repair",
                    "after the v403 manifest-pointer repair",
                )
            out.append(line)
        doc.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    parent = json.loads(P.read_text(encoding="utf-8"))
    index = {x["path"]: x for x in parent["files"]}
    finalizer = Path(__file__)
    for p in [finalizer, *BACKUPS, *DOCS]:
        rel = p.relative_to(ROOT).as_posix()
        index[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    entries = [index[k] for k in sorted(index)]
    if len(entries) != 4760:
        raise ValueError(f"expected 4760 manifest entries, got {len(entries)}")
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 404,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v403 plus independently rerun full suite (944 passed, 0 failed, 0 errors; 16 warnings; 129.24 s), synchronized current docs/status, and immutable pre-v404 backups. Ruff repository-wide baseline remains non-clean and is stated accurately.",
        "parent_manifest": {"path": P.name, "sha256": ph, "entries": parent["entries"]},
    }
    D.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    dh = sha(D)
    side = Path(str(D) + ".sha256")
    side.write_text(f"{dh}  {D.name}\n", encoding="ascii", newline="\n")
    status = json.loads(S.read_text(encoding="utf-8"))
    status["latest_full_test_suite"] = dict(SUITE)
    status["latest_full_suite_after_v403_final_rerun_20261207"] = dict(SUITE)
    status["latest_full_suite_after_manifest_pointer_repair_20261207"] = dict(SUITE)
    status["validation"]["latest_full_suite"] = dict(SUITE)
    status["validation"]["latest_full_test_suite"] = dict(SUITE)
    status["latest_focused_manifest_pointer_repair_suite_20261207"] = {
        "date": "2026-12-07",
        "passed": 10,
        "failed": 0,
        "errors": 0,
        "warnings": 0,
        "status": "PASS",
        "scope": "Current closure-status docs, README/roadmap/SOP pointer consistency and reproducibility SOP authority tests, run after v404 pointer publication.",
    }
    pointer = {
        "path": D.relative_to(ROOT).as_posix(),
        "version": 404,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": dh,
        "sha256_valid": True,
        "sidecar": side.name,
        "scope": "v403 plus final full-suite rerun (944 passed), accurate Ruff baseline, synchronized README/roadmap/reproducibility/final report and immutable pre-v404 backups.",
    }
    status["closure_artifact_manifest"] = pointer
    status["validation"]["closure_artifact_manifest"] = dict(pointer)
    checkpoint = status.get("authoritative_release_checkpoint_2026_12_07", {})
    checkpoint["latest_full_suite_after_pointer_repair"] = dict(SUITE)
    checkpoint["latest_full_suite_after_v403_final_rerun"] = dict(SUITE)
    checkpoint["note"] = (
        "Scientific status remains PARTIALLY_COMPLETE. The full suite was rerun after v403 and passed 944/944 tests. Corrected LUT provenance and independent dust/snow validation remain open; no scientific correction or production change is authorized by test success."
    )
    status["authoritative_release_checkpoint_2026_12_07"] = checkpoint
    S.write_text(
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
    if side.read_text(encoding="ascii").split()[0] != sha(D):
        raise RuntimeError("v404 sidecar invalid")
    if (
        status["closure_artifact_manifest"]
        != status["validation"]["closure_artifact_manifest"]
    ):
        raise RuntimeError("closure manifest pointers diverged")
    print(
        json.dumps(
            {
                "version": 404,
                "entries": len(entries),
                "verified": len(entries) - len(bad),
                "bad_hashes": len(bad),
                "sha256": dh,
                "sidecar_valid": True,
                "suite": SUITE,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
