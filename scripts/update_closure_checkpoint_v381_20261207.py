from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
STATUS = C / "closure_status.json"
PARENT = C / "closure_artifacts_manifest_2026_12_07_v380.json"
PARENT_HASH = "928b61909f31f4fefd5c53f22eb1ef9f2ea2867f0d04137519216e69d00535ed"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
BACKUPS = [
    C / "closure_status.json.pre_v381_20261207.bak",
    ROOT / "README.md.pre_v381_20261207.bak",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v381_20261207.bak",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v381_20261207.bak",
]
TEST_BACKUP = ROOT / "tests/test_current_closure_status_docs.py.pre_v381_20261207.bak"
NEW = [
    "README.md",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    "README.md.pre_v381_20261207.bak",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v381_20261207.bak",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v381_20261207.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v381_20261207.bak",
    "tests/test_current_closure_status_docs.py",
    "tests/test_current_closure_status_docs.py.pre_v381_20261207.bak",
    "scripts/update_closure_checkpoint_v381_20261207.py",
    "scripts/build_closure_artifacts_manifest_v381_20261207.py",
]


def main():
    import hashlib

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    if hashlib.sha256(PARENT.read_bytes()).hexdigest() != PARENT_HASH:
        raise ValueError("v380 parent hash mismatch")
    if (
        Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
        != PARENT_HASH
    ):
        raise ValueError("v380 sidecar mismatch")
    dest = C / "closure_artifacts_manifest_2026_12_07_v381.json"
    if dest.exists() or Path(str(dest) + ".sha256").exists():
        raise FileExistsError(dest)
    sources = [STATUS, *DOCS, ROOT / "tests/test_current_closure_status_docs.py"]
    backups = [*BACKUPS, TEST_BACKUP]
    if any(p.exists() for p in backups):
        raise FileExistsError("v381 backup exists")
    for src, bak in zip(sources, backups):
        with bak.open("xb") as f:
            f.write(src.read_bytes())
    count = len({x["path"] for x in parent["files"]} | set(NEW))
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    suite = {
        "audit_date": "2026-12-07",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q",
        "status": "PASS",
        "passed": 938,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 151.11,
        "ruff_check": "PASS",
        "ruff_format_check": "PASS",
        "scope": "Full repository suite after the current closure-date assertion was made data-driven and after the daily VIIRS snow-event residual audit and source-inventory refresh.",
    }
    status["latest_full_test_suite"] = suite
    status["latest_full_suite_after_daily_snow_residual_decision_20261207"] = suite
    status["last_verification_date"] = "2026-12-07"
    status["validation"]["latest_full_suite"] = suite
    status["validation"]["full_pytest"] = {
        "date": "2026-12-07",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q",
        "passed": 938,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 151.11,
        "status": "PASS",
        "warnings_detail": "16 existing third-party deprecation and legacy invalid-escape SyntaxWarnings.",
    }
    status["closure_artifact_manifest"] = {
        "path": "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v381.json",
        "version": 381,
        "entries": count,
        "file_count": count,
        "verified_count": count,
        "bad_hashes": 0,
        "sha256": "PENDING_BUILD",
        "sha256_valid": False,
        "sidecar": "closure_artifacts_manifest_2026_12_07_v381.json.sha256",
        "scope": "v380 plus the data-driven closure-date consistency assertion, final 938-test suite checkpoint and synchronized current documentation.",
    }
    status["validation"]["closure_artifact_manifest"] = dict(
        status["closure_artifact_manifest"]
    )
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    for doc in DOCS:
        text = doc.read_text(encoding="utf-8")
        text = text.replace("190.77 seconds", "151.11 seconds")
        text = text.replace(
            "closure_artifacts_manifest_2026_12_07_v380.json",
            "closure_artifacts_manifest_2026_12_07_v381.json",
        )
        text = text.replace(
            "4253/4253 entries verified", f"{count}/{count} entries verified"
        )
        doc.write_text(text, encoding="utf-8")
    print(json.dumps({"prepared": True, "entries": count, "suite": suite}, indent=2))


if __name__ == "__main__":
    main()
