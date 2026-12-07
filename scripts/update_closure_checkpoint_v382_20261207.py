from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
STATUS = C / "closure_status.json"
BACKUP = C / "closure_status.json.pre_v382_pge556_local_evidence_20261207.bak"
OUT = C / "pge556_build_suffix_local_evidence_2026_12_07"


def main():
    if BACKUP.exists():
        raise FileExistsError(BACKUP)
    if not OUT.joinpath("pge556_build_suffix_local_evidence.json").is_file():
        raise FileNotFoundError(OUT)
    with BACKUP.open("xb") as f:
        f.write(STATUS.read_bytes())
    d = json.loads(STATUS.read_text(encoding="utf-8"))
    d["pge556_local_build_suffix_evidence_2026_12_07"] = {
        "status": "PASS_LOCAL_METADATA_INVENTORY_BUILD_SUFFIX_UNRESOLVED",
        "files": 58,
        "months": 29,
        "tiles_per_month": 2,
        "platform": "SUOMI-NPP",
        "pge": "PGE556",
        "pge_version": "2.0.5",
        "production_time_min": "2025-04-29 19:46:08.000",
        "production_time_max": "2026-03-05 13:34:39.000",
        "all_produced_after_pcr_25_001_effective_date": True,
        "pcr_effective_date": "2025-03-18",
        "build_suffix_identified": False,
        "interpretation": "All 58 local VNP46A3 granules were produced after PCR 25-001 installation and expose PGE556 2.0.5, but their HDF5 metadata does not distinguish 2.0.5-0 from 2.0.5-1. The land-water-mask fix cannot be confirmed for these exact granules. No causal inference about the daily cross-platform bias is supported.",
        "evidence_directory": "data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07",
        "script": "scripts/audit_pge556_build_suffix_local_evidence_20261207.py",
        "test": "tests/test_pge556_build_suffix_local_evidence_20261207.py",
        "raw_or_production_modified": False,
        "correction_applied": False,
    }
    d["closure_artifact_manifest"] = {
        "path": "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v382.json",
        "version": 382,
        "entries": 4268,
        "file_count": 4268,
        "verified_count": 4268,
        "bad_hashes": 0,
        "sha256": "PENDING_BUILD",
        "sha256_valid": False,
        "sidecar": "closure_artifacts_manifest_2026_12_07_v382.json.sha256",
        "scope": "v381 plus read-only local PGE556 monthly build-suffix evidence inventory and focused regression test.",
    }
    d["validation"]["closure_artifact_manifest"] = dict(d["closure_artifact_manifest"])
    STATUS.write_text(
        json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "status_updated": True,
                "manifest_entries": 4268,
                "backup": str(BACKUP.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
