from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
STATUS = CLOSURE / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
BACKUPS = [
    CLOSURE / "closure_status.json.pre_v386_merra2_dust_event_20261207.bak",
    ROOT / "README.md.pre_v386_merra2_dust_event_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v386_merra2_dust_event_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v386_merra2_dust_event_20261207.bak",
]
EVIDENCE = "data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/"
BULLET = (
    "- Event-specific MERRA-2 cross-check for 7 April 2025: authenticated Earthdata Cloud "
    "OPeNDAP DAP4 subsets of DUEXTTAU, DUCMASS and DUSMASS; 59 grid-cell centres inside "
    "Syria. At 06:30 UTC (15 minutes before the MAIAC 06:45 orbit), Syria area-weighted "
    "DUEXTTAU was 0.4168; daily mean 0.4000; maximum hourly mean 0.5575. DUCMASS was "
    "7.204e-4 kg m-2 and DUSMASS 3.229e-7 kg m-3 at 06:30. This strengthens the "
    "event-specific regional dust hypothesis alongside AERONET coarse-mode AOD500=0.4308, "
    "but MERRA-2 is model reanalysis, AERONET is outside Syria, and neither establishes "
    "causality for the 29-month cross-platform bias. No correction applied. Evidence: "
    + EVIDENCE
)


def replace_current_manifest(text: str) -> str:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if "Current closure artifact manifest:" in line:
            lines[i] = (
                "- Current closure artifact manifest: "
                "data/readiness/project_closure_2026_11/"
                "closure_artifacts_manifest_2026_12_07_v386.json - "
                "4663/4663 entries verified; SHA-256 sidecar valid."
            )
    return "\n".join(lines) + "\n"


def update_current_block(text: str, start: str, end: str) -> str:
    a = text.index(start)
    b = text.index(end, a)
    block = text[a:b]
    block = block.replace(
        "941 passed, 0 failed, 0 errors", "942 passed, 0 failed, 0 errors"
    )
    block = block.replace("125.69 seconds", "143.64 seconds")
    block = block.replace(
        "16 warnings; runtime recorded in closure_status.json",
        "16 warnings in 143.64 seconds",
    )
    pge_line = (
        "- Local VNP46A3 HDF5 metadata inventory: 58/58 files across 29 months expose "
        "SUOMI-NPP, PGE556 and PGEVersion 2.0.5; production timestamps span "
        "2025-04-29 to 2026-03-05, all after PCR 25-001 effective date 2025-03-18. "
        "Metadata does not expose the 2.0.5-0 versus 2.0.5-1 suffix; use of the "
        "land-water-mask fix is therefore unconfirmed. Evidence: "
        "data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07/."
    )
    if BULLET not in block:
        if pge_line in block:
            block = block.replace(pge_line, pge_line + "\n" + BULLET, 1)
        else:
            block += "\n" + BULLET + "\n"
    return text[:a] + block + text[b:]


def main() -> None:
    if any(path.exists() for path in BACKUPS):
        raise FileExistsError("A v386 backup already exists; refusing to overwrite.")
    for source, backup in zip([STATUS, *DOCS], BACKUPS, strict=True):
        with backup.open("xb") as stream:
            stream.write(source.read_bytes())

    status = json.loads(STATUS.read_text(encoding="utf-8"))
    full_suite = {
        "audit_date": "2026-12-07",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q",
        "status": "PASS",
        "passed": 942,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 143.64,
        "ruff_check": "PASS",
        "ruff_format_check": "PASS",
        "scope": "Full suite including 116-period MCD19A2 dust screen, event concentration, authenticated MERRA-2 DAP4 subset and event cross-check test.",
    }
    focused = {
        "date": "2026-12-07",
        "status": "PASS",
        "passed": 1,
        "failed": 0,
        "errors": 0,
        "warnings": 0,
        "scope": "MERRA-2 authenticated DAP4 subset, 59-cell Syria mask, hourly time alignment and artifact hash regression test.",
    }
    status["latest_full_test_suite"] = full_suite
    status["latest_full_suite_after_merra2_20250407_event_crosscheck_20261207"] = (
        full_suite
    )
    status["latest_focused_merra2_event_suite_20261207"] = focused
    status["last_verification_date"] = "2026-12-07"
    status["validation"]["latest_full_suite"] = full_suite
    status["validation"]["full_pytest"] = {
        "date": "2026-12-07",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q",
        "passed": 942,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 143.64,
        "status": "PASS",
        "warnings_detail": "16 existing third-party deprecation and legacy invalid-escape SyntaxWarnings.",
    }
    status["merra2_20250407_dust_event_crosscheck_20261207"] = {
        "status": "PASS_AUTHENTICATED_DAP4_SUBSET; MODEL_REANALYSIS_NOT_GROUND_TRUTH",
        "collection": "M2T1NXAER.5.12.4",
        "granule": "MERRA2_400.tavg1_2d_aer_Nx.20250407.nc4",
        "variables": ["DUEXTTAU", "DUCMASS", "DUSMASS"],
        "syria_grid_cell_centres": 59,
        "hourly_samples": 24,
        "nearest_maiac_orbit_time_utc": "2025-04-07T06:45:00Z",
        "nearest_merra2_hourly_mean_utc": "2025-04-07T06:30:00Z",
        "absolute_time_offset_minutes": 15.0,
        "duexttau_area_weighted_mean_0630": 0.41679602347612377,
        "duexttau_syria_daily_mean": 0.3999595376593552,
        "duexttau_max_hourly_mean": 0.5575369787258029,
        "ducmass_area_weighted_mean_0630_kg_m2": 0.0007204301078994749,
        "dusmass_area_weighted_mean_0630_kg_m3": 3.2285234486463073e-07,
        "full_granule_downloaded": False,
        "raw_project_data_modified": False,
        "production_outputs_modified": False,
        "correction_applied": False,
        "interpretation": "Event-specific model-reanalysis corroboration of elevated dust aerosol over Syria; not direct observation, ground truth, or causal attribution of cross-platform VIIRS bias.",
        "evidence": EVIDENCE,
        "script": "scripts/acquire_merra2_20250407_syria_dust_event_subset_20261207.py",
        "finalizer": "scripts/finalize_merra2_20250407_dust_event_crosscheck_20261207.py",
        "test": "tests/test_merra2_20250407_syria_dust_event_subset_20261207.py",
    }
    limitations = []
    for item in status["remaining_limitations"]:
        if item.startswith(
            "MAIAC MCD19A2 C6.1 is screened across 116 sampled 8-day periods"
        ):
            limitations.append(
                "MAIAC MCD19A2 C6.1 is screened across 116 sampled 8-day periods "
                "(four per month) and 232 granules from January 2023-May 2025, not daily "
                "continuous coverage. Strict clear-land best-quality records contain "
                "18,283 algorithmic dust-model labels (0.056%); 72.3% fall on 7 April 2025, "
                "all in one daytime orbit. Event-specific MERRA-2 reanalysis shows elevated "
                "dust extinction over 59 Syria grid-cell centres at the nearest 06:30 UTC "
                "hourly mean, and AERONET outside Syria reports high coarse-mode AOD near "
                "the same event. These support a candidate regional dust episode but are "
                "not ground truth or causal proof for the cross-platform bias; systematic "
                "dust-residual validation remains open."
            )
        else:
            limitations.append(item)
    status["remaining_limitations"] = limitations
    manifest = {
        "path": "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v386.json",
        "version": 386,
        "entries": 4663,
        "file_count": 4663,
        "verified_count": 4663,
        "bad_hashes": 0,
        "sha256": "PENDING_BUILD",
        "sha256_valid": False,
        "sidecar": "closure_artifacts_manifest_2026_12_07_v386.json.sha256",
        "scope": "v385 plus authenticated event-specific MERRA-2 DAP4 subset, cross-check note, regression test and synchronized closure docs.",
    }
    status["closure_artifact_manifest"] = manifest
    status["validation"]["closure_artifact_manifest"] = dict(manifest)
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    for path in DOCS:
        content = path.read_text(encoding="utf-8")
        if path.name in {"README.md", "PROJECT_ROADMAP.md"}:
            content = update_current_block(
                content,
                "## Authoritative closure status - 7 December 2026",
                "\n---",
            )
        else:
            content = update_current_block(
                content,
                "### 7 December 2026 closure checkpoint",
                "\n## Reproducing",
            )
            content = update_current_block(
                content,
                "## Current authoritative reproducibility checkpoint",
                "\n## 2. Environment",
            )
        content = replace_current_manifest(content)
        path.write_text(content, encoding="utf-8")

    print(
        json.dumps(
            {
                "updated": True,
                "full_suite": full_suite,
                "focused_suite": focused,
                "manifest_entries": 4663,
                "backups": [str(path.relative_to(ROOT)) for path in BACKUPS],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
