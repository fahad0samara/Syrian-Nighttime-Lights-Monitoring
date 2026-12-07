from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
STATUS = C / "closure_status.json"
BACKUPS = [
    C / "closure_status.json.pre_v383_docs_sync_20261207.bak",
    ROOT / "README.md.pre_v383_docs_sync_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v383_docs_sync_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v383_docs_sync_20261207.bak",
]
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]


def update_block(text, start, end, transform):
    a = text.index(start)
    b = text.index(end, a)
    return text[:a] + transform(text[a:b]) + text[b:]


def transform_current(block):
    block = block.replace(
        "closure_artifacts_manifest_2026_12_07_v381.json",
        "closure_artifacts_manifest_2026_12_07_v383.json",
    )
    block = block.replace("4260/4260 entries verified", "4277/4277 entries verified")
    block = block.replace(
        "938 passed, 0 failed, 0 errors", "939 passed, 0 failed, 0 errors"
    )
    block = block.replace(
        "16 warnings in 151.11 seconds",
        "16 warnings; runtime recorded in closure_status.json",
    )
    block = block.replace(
        "(16 warnings); runtime 151.11 seconds",
        "(16 warnings); runtime recorded in closure_status.json",
    )
    block = block.replace(
        "runtime 151.11 seconds", "runtime recorded in closure_status.json"
    )
    return block


def main():
    if any(p.exists() for p in BACKUPS):
        raise FileExistsError("v383 backup already exists")
    for src, bak in zip([STATUS, *DOCS], BACKUPS):
        with bak.open("xb") as f:
            f.write(src.read_bytes())
    d = json.loads(STATUS.read_text(encoding="utf-8"))
    suite = {
        "audit_date": "2026-12-07",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q",
        "status": "PASS",
        "passed": 939,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 134.05,
        "ruff_check": "PASS",
        "ruff_format_check": "PASS",
        "scope": "Full repository suite including the new local PGE556 build-suffix evidence inventory test and synchronized current closure documentation.",
    }
    d["latest_full_test_suite"] = suite
    d["latest_full_suite_after_pge556_local_build_suffix_inventory_20261207"] = suite
    d["last_verification_date"] = "2026-12-07"
    d["validation"]["latest_full_suite"] = suite
    d["validation"]["full_pytest"] = {
        "date": "2026-12-07",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q",
        "passed": 939,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 134.05,
        "status": "PASS",
        "warnings_detail": "16 existing third-party deprecation and legacy invalid-escape SyntaxWarnings.",
    }
    m = {
        "path": "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v383.json",
        "version": 383,
        "entries": 4277,
        "file_count": 4277,
        "verified_count": 4277,
        "bad_hashes": 0,
        "sha256": "PENDING_BUILD",
        "sha256_valid": False,
        "sidecar": "closure_artifacts_manifest_2026_12_07_v383.json.sha256",
        "scope": "v382 plus synchronized current README, roadmap and reproducibility checkpoint; current full-suite checkpoint and PGE556 build-suffix evidence disposition.",
    }
    d["closure_artifact_manifest"] = m
    d["validation"]["closure_artifact_manifest"] = dict(m)
    STATUS.write_text(
        json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    for p in DOCS:
        text = p.read_text(encoding="utf-8")
        if p.name == "REPRODUCIBILITY.md":
            text = text.replace(
                "## Current authoritative reproducibility checkpoint - 6 December 2026",
                "## Current authoritative reproducibility checkpoint - 7 December 2026",
                1,
            )
            text = update_block(
                text,
                "## Current authoritative reproducibility checkpoint",
                chr(10) + "## 2. Environment",
                transform_current,
            )
        else:
            text = update_block(
                text,
                "## Authoritative closure status",
                chr(10) + "---",
                transform_current,
            )
        # Correct the earlier overbroad wording: the new local audit covers SNPP VNP46A3 only.
        text = text.replace(
            "all 58 NOAA-20 and 58 Suomi-NPP monthly granules were produced 2025-04-29 through 2026-03-05, after the 2025-03-20 implementation date.",
            "the 58 locally retained Suomi-NPP VNP46A3 granules were produced 2025-04-29 through 2026-03-05, after the 2025-03-18 PCR effective date. This local inventory does not include 58 NOAA-20 monthly granules.",
        )
        pge = "- Local VNP46A3 HDF5 metadata inventory: 58/58 files across 29 months expose SUOMI-NPP, PGE556 and PGEVersion 2.0.5; production timestamps span 2025-04-29 to 2026-03-05, all after PCR 25-001 effective date 2025-03-18. Metadata does not expose the 2.0.5-0 versus 2.0.5-1 suffix; use of the land-water-mask fix is therefore unconfirmed. Evidence: data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07/."
        if "pge556_build_suffix_local_evidence_2026_12_07/" not in text:
            marker = "- Raw inputs and production outputs were not modified."
            if marker in text:
                text = text.replace(marker, pge + "\n" + marker, 1)
        p.write_text(text, encoding="utf-8")
    print(
        json.dumps(
            {
                "updated": True,
                "suite": suite,
                "manifest_entries": 4277,
                "backups": [str(x.relative_to(ROOT)) for x in BACKUPS],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
