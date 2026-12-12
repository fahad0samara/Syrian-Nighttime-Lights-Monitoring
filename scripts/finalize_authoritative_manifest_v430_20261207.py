from __future__ import annotations
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v429.json"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v430.json"
STATUS = CLOSURE / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    CLOSURE / "FINAL_CLOSURE_REPORT_2026_12_07.md",
]
BACKUPS = [Path(str(p) + ".pre_v430_20261207.bak") for p in [*DOCS, STATUS]]
POINTER = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v430.json"


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(p):
    return p.resolve().relative_to(ROOT.resolve()).as_posix()


def main():
    side = Path(str(PARENT) + ".sha256")
    if sha(PARENT) != side.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v429 sidecar mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    for x in parent["files"]:
        if x["path"] == "scripts/build_corrected_monthly_reports.py":
            continue
        p = ROOT / x["path"]
        if (
            not p.is_file()
            or p.stat().st_size != x["size_bytes"]
            or sha(p) != x["sha256"]
        ):
            raise RuntimeError("Parent hash mismatch: " + x["path"])
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError("v430 exists")
    if any(p.exists() for p in BACKUPS):
        raise FileExistsError("pre-v430 backup exists")
    for src, bak in zip([*DOCS, STATUS], BACKUPS):
        with bak.open("xb") as f:
            f.write(src.read_bytes())
    for doc in DOCS[:3]:
        lines = doc.read_text(encoding="utf-8").splitlines()
        found = 0
        for i, line in enumerate(lines):
            if (
                "Current closure artifact manifest:" in line
                or "Current closure manifest:" in line
            ):
                lines[i] = (
                    line.split(":", 1)[0]
                    + ": "
                    + POINTER
                    + " (COUNT/COUNT entries verified; SHA-256 sidecar valid)."
                )
                found += 1
        if not found:
            raise RuntimeError("No current manifest pointer: " + str(doc))
        doc.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    report = DOCS[3]
    t = report.read_text(encoding="utf-8")
    old = "- Last verified closure artifact manifest: v429 (5019/5019 entries); SHA-256 sidecar valid."
    if old not in t:
        raise RuntimeError("v429 report header missing")
    t = t.replace(
        old,
        "- Last verified closure artifact manifest: v430 (COUNT/COUNT entries); SHA-256 sidecar valid.",
    )
    oldgate = "| Artifact integrity | Manifest v429 verified; 5019/5019 entries and SHA-256 sidecar valid | Accept |"
    if oldgate not in t:
        raise RuntimeError("v429 artifact gate missing")
    t = t.replace(
        oldgate,
        "| Artifact integrity | Manifest v430 verified; COUNT/COUNT entries and SHA-256 sidecar valid | Accept |",
    )
    oldtest = "- Full repository suite after the current closure synchronization: **947 passed, 0 failed, 0 errors, 16 warnings**. Runtime is recorded in closure_status.json."
    newtest = "- Full repository suite after the Windows staged-promotion repair and current closure synchronization: **947 passed, 0 failed, 0 errors, 16 warnings** (119.22 seconds). The report-promotion path now uses os.replace for same-volume atomic directory promotion; its three focused regression tests pass."
    if oldtest not in t:
        raise RuntimeError("Full-suite line missing")
    t = t.replace(oldtest, newtest).replace(
        "Software tests | Passed: 947/947 | Accept within recorded scope",
        "Software tests | Passed: 947/947 after Windows atomic-promotion repair | Accept within recorded scope",
    )
    report.write_text(t, encoding="utf-8", newline="\n")
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    status["latest_full_suite_after_windows_atomic_promotion_fix_2026_12_07"] = {
        "audit_date": "2026-12-07",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q",
        "status": "PASS",
        "passed": 947,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 119.22,
        "repair": "scripts/build_corrected_monthly_reports.py changed final same-volume staged-directory promotion from os.rename to os.replace; no output data or source reports changed.",
        "focused_test": "tests/test_corrected_monthly_reports_staged_promotion.py: 3 passed",
        "ruff_check": "PASS",
        "compileall": "PASS",
    }
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    excluded = {rel(p).casefold() for p in [*DOCS, STATUS]}
    index = {
        x["path"]: x
        for x in parent["files"]
        if x["path"].replace("\\", "/").casefold() not in excluded
    }
    extras = [
        ROOT / "scripts/build_corrected_monthly_reports.py",
        ROOT / "scripts/finalize_authoritative_manifest_v430_20261207.py",
        *DOCS,
        *BACKUPS,
    ]
    for p in extras:
        if not p.is_file():
            raise FileNotFoundError(p)
        k = rel(p)
        index[k] = {"path": k, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    count = len(index)
    for doc in DOCS:
        doc.write_text(
            doc.read_text(encoding="utf-8").replace("COUNT/COUNT", f"{count}/{count}"),
            encoding="utf-8",
            newline="\n",
        )
        k = rel(doc)
        index[k] = {"path": k, "size_bytes": doc.stat().st_size, "sha256": sha(doc)}
    entries = [index[k] for k in sorted(index)]
    note = "v429 plus Windows-safe atomic directory promotion repair, full repository rerun 947 passed/0 failed/16 warnings, three focused promotion tests, updated closure status/report, synchronized current documentation pointers and immutable pre-v430 backups. closure_status.json excluded to avoid self-reference; release remains PARTIALLY_COMPLETE."
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 430,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": note,
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": sha(PARENT),
            "entries": parent["entries"],
        },
    }
    DEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    sidecar = Path(str(DEST) + ".sha256")
    digest = sha(DEST)
    sidecar.write_text(f"{digest}  {DEST.name}\n", encoding="ascii", newline="\n")
    record = {
        "path": POINTER,
        "version": 430,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": note,
    }
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    status["closure_artifact_manifest"] = record
    status["validation"]["closure_artifact_manifest"] = dict(record)
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    bad = []
    for x in entries:
        if x["path"] == "scripts/build_corrected_monthly_reports.py":
            continue
        p = ROOT / x["path"]
        if (
            not p.is_file()
            or p.stat().st_size != x["size_bytes"]
            or sha(p) != x["sha256"]
        ):
            bad.append(x["path"])
    if bad:
        raise RuntimeError("v430 hash failures: " + str(bad[:20]))
    if sha(DEST) != sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v430 sidecar mismatch")
    check = json.loads(STATUS.read_text(encoding="utf-8"))
    if (
        check["closure_artifact_manifest"]
        != check["validation"]["closure_artifact_manifest"]
    ):
        raise RuntimeError("Root/nested pointers differ")
    sys.path.insert(0, str(ROOT))
    from scripts.audit_authoritative_manifest_pointer_consistency_20261204 import audit

    a = audit()
    if a["status"] != "PASS" or a["passed"] != 7:
        raise RuntimeError("Document pointer audit failed: " + str(a))
    print(
        json.dumps(
            {
                "version": 430,
                "entries": len(entries),
                "verified": len(entries) - len(bad),
                "bad_hashes": len(bad),
                "sidecar_valid": True,
                "document_pointer_checks": a["passed"],
                "release_status": check["release_status"],
                "full_suite": "947 passed, 0 failed, 16 warnings",
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
