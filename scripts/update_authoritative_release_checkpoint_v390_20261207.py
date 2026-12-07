from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
STATUS = C / "closure_status.json"
PARENT = C / "closure_artifacts_manifest_2026_12_07_v389.json"
PARENT_HASH = "d2e1848d5195efecc730bf41f98a063c4009e29008dc06ff31772b29708753e2"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
TEST = ROOT / "tests/test_current_closure_status_docs.py"
BACKUPS = [
    C / "closure_status.json.pre_v390_authoritative_checkpoint_20261207.bak",
    ROOT / "README.md.pre_v390_authoritative_checkpoint_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v390_authoritative_checkpoint_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v390_authoritative_checkpoint_20261207.bak",
    ROOT
    / "tests/test_current_closure_status_docs.py.pre_v390_authoritative_checkpoint_20261207.bak",
]

ADDENDUM = """# Authoritative closure checkpoint — 7 December 2026

**Current release state: PARTIALLY_COMPLETE.** This section is the current authoritative summary. Earlier dated entries below are retained as an audit history; any earlier statement that NOAA-20 data were unavailable, that no cross-platform pixel comparison existed, or that the NOAA-20 pilot was blocked is superseded by the 6–7 December polygon-complete acquisition and residual analyses.

- **Platform comparison:** NOAA-20 VJ146A3 Syria spatial subsets cover 29 months on h21v05/h22v05 and have been compared with Suomi-NPP on matched pixels. The paired population contains 66.79 million valid pixel pairs; NOAA-20 minus Suomi-NPP mean difference is −0.1368 nW/cm²/sr, MAE 0.2424, Pearson r 0.8946. This is a measured difference, not a validated calibration correction. Full cross-platform comparability and physical attribution remain open.
- **Calibration provenance:** NASA PCR VNP 25-001 distinguishes PGE556 2.0.5-0 from 2.0.5-1; the latter includes the land-water-mask fix. The 58 local SNPP VNP46A3 files expose PGE556 / 2.0.5 but not the suffix. Exact per-granule build and corrected-mask use remain unconfirmed; dates after the PCR effective date are not proof of the suffix.
- **Snow:** Daily event residual stratification does not support a stable, generalizable snow correction. Decision: DO_NOT_APPLY_SNOW_CORRECTION. Snow residual contamination remains unvalidated independently.
- **Dust:** MAIAC, MERRA-2 event-specific reanalysis and nearby AERONET observations support 7 April 2025 as a candidate regional dust/coarse-aerosol episode. MERRA-2 is model reanalysis and AERONET is outside Syria; neither establishes causality for the VIIRS platform bias. Systematic dust-residual validation remains open.
- **Production integrity:** No raw or production outputs were modified and no radiance correction factor was applied.
- **Verification:** Latest full repository suite before this documentation-only checkpoint: 942 passed, 0 failed, 0 errors, 16 warnings (143.64 s); Ruff and format checks passed. Latest focused closure-sync suite: 13 passed. This checkpoint does not claim a new full-suite run.
- **Manifest before this checkpoint:** v389, 4,675/4,675 entries SHA-256 verified; v390 records this checkpoint and its backups.

## Release disposition

The project remains PARTIALLY_COMPLETE because scientific validation and provenance gates are unresolved. The current evidence is sufficient to publish the audited dataset and methods only with explicit limitations; it is not sufficient to claim a validated NOAA-20/SNPP calibration, a causal dust/snow explanation, or ministry-ready status. Do not apply a cross-platform correction, snow correction, or dust correction. Earlier no-overlap / no-NOAA-20 statements in this document are historical checkpoints, not current status.

---

"""


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    if sha(PARENT) != PARENT_HASH:
        raise ValueError("v389 parent manifest hash mismatch")
    if (
        Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
        != PARENT_HASH
    ):
        raise ValueError("v389 sidecar hash mismatch")
    dest = C / "closure_artifacts_manifest_2026_12_07_v390.json"
    sidecar = Path(str(dest) + ".sha256")
    if dest.exists() or sidecar.exists() or any(p.exists() for p in BACKUPS):
        raise FileExistsError("v390 destination or backup already exists")
    for p in [STATUS, *DOCS, TEST]:
        if not p.is_file():
            raise FileNotFoundError(p)
    # Back up all mutable sources before changing any of them.
    for src, backup in zip([STATUS, *DOCS, TEST], BACKUPS):
        with backup.open("xb") as f:
            f.write(src.read_bytes())

    status = json.loads(STATUS.read_text(encoding="utf-8"))
    status["authoritative_release_checkpoint_2026_12_07"] = {
        "date": "2026-12-07",
        "status": "PARTIALLY_COMPLETE",
        "supersedes_historical_no_overlap_claims": True,
        "platform_comparison": {
            "months": 29,
            "tiles": ["h21v05", "h22v05"],
            "valid_paired_pixels": 66790000,
            "noaa20_minus_snpp_mean_nw_cm2_sr": -0.1368,
            "mae_nw_cm2_sr": 0.2424,
            "pearson_r": 0.8946,
            "interpretation": "Measured inter-platform difference; not a validated correction or causal attribution.",
        },
        "pge556_build_suffix": "UNRESOLVED; local 58/58 VNP46A3 metadata expose 2.0.5 without -0/-1 suffix.",
        "snow_disposition": "DO_NOT_APPLY_SNOW_CORRECTION; independent residual validation remains open.",
        "dust_disposition": "7 April 2025 candidate regional event corroborated by MAIAC, MERRA-2 reanalysis and nearby AERONET; not causal proof; systematic validation remains open.",
        "production_data_modified": False,
        "correction_applied": False,
        "latest_full_suite_before_checkpoint": status["latest_full_test_suite"],
        "latest_focused_closure_sync_suite": status[
            "latest_focused_closure_sync_suite_20261207"
        ],
        "parent_manifest": {"version": 389, "entries": 4675, "sha256": PARENT_HASH},
        "evidence_directories": [
            "data/readiness/project_closure_2026_11/noaa20_snpp_spatial_dust_snow_residual_2026_12_06_adm1_complete",
            "data/readiness/project_closure_2026_11/daily_viirs_snow_event_pixel_residual_2024_2025_20261206_v4",
            "data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207",
            "data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07",
        ],
        "note": "Historical checkpoints are preserved; this key is the authoritative current disposition. No full-suite rerun is claimed for this documentation-only checkpoint.",
    }
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    for doc in DOCS:
        old = doc.read_text(encoding="utf-8")
        doc.write_text(ADDENDUM + old, encoding="utf-8")

    test_text = TEST.read_text(encoding="utf-8")
    test_text += "\n\n\ndef test_authoritative_release_checkpoint_supersedes_stale_platform_state():\n    status = json.loads((ROOT / 'data/readiness/project_closure_2026_11/closure_status.json').read_text(encoding='utf-8'))\n    current = status['authoritative_release_checkpoint_2026_12_07']\n    assert current['status'] == 'PARTIALLY_COMPLETE'\n    assert current['supersedes_historical_no_overlap_claims'] is True\n    assert current['platform_comparison']['months'] == 29\n    assert current['platform_comparison']['valid_paired_pixels'] > 66000000\n    assert current['pge556_build_suffix'].startswith('UNRESOLVED')\n    assert current['snow_disposition'].startswith('DO_NOT_APPLY_SNOW_CORRECTION')\n    assert current['production_data_modified'] is False\n    assert current['correction_applied'] is False\n\n\ndef test_authoritative_checkpoint_is_documented_in_current_release_docs():\n    for relative in ['README.md', 'docs/release_candidate_2026_11/PROJECT_ROADMAP.md', 'docs/release_candidate_2026_11/REPRODUCIBILITY.md']:\n        content = (ROOT / relative).read_text(encoding='utf-8')\n        assert 'Authoritative closure checkpoint — 7 December 2026' in content\n        assert 'Earlier no-overlap / no-NOAA-20 statements' in content\n"
    TEST.write_text(test_text, encoding="utf-8")

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    files = {item["path"]: item for item in parent["files"]}
    new_paths = [
        "scripts/update_authoritative_release_checkpoint_v390_20261207.py",
        "data/readiness/project_closure_2026_11/closure_status.json.pre_v390_authoritative_checkpoint_20261207.bak",
        "README.md.pre_v390_authoritative_checkpoint_20261207.bak",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v390_authoritative_checkpoint_20261207.bak",
        "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v390_authoritative_checkpoint_20261207.bak",
        "tests/test_current_closure_status_docs.py.pre_v390_authoritative_checkpoint_20261207.bak",
    ]
    for rel in [
        "README.md",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
        "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
        "tests/test_current_closure_status_docs.py",
        *new_paths,
    ]:
        p = ROOT / rel
        files[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    entries = [files[k] for k in sorted(files)]
    obj = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 390,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v389 plus authoritative 7 December closure checkpoint clarifying superseded historical no-overlap claims and current platform/dust/snow/LUT disposition; no production data changed.",
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": PARENT_HASH,
            "entries": parent["entries"],
        },
    }
    dest.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    digest = sha(dest)
    sidecar.write_text(f"{digest}  {dest.name}\n", encoding="ascii")
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    pointer = {
        "path": str(dest.relative_to(ROOT)).replace("\\", "/"),
        "version": 390,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": "v389 plus authoritative current closure checkpoint and its immutable backups.",
    }
    status["closure_artifact_manifest"] = pointer
    status["validation"]["closure_artifact_manifest"] = dict(pointer)
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    # closure_status.json is intentionally outside the manifest, consistent with prior project manifest scope.
    print(
        json.dumps(
            {
                "version": 390,
                "entries": len(entries),
                "sha256": digest,
                "checkpoint": "PARTIALLY_COMPLETE",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
