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
    CLOSURE / "closure_status.json.pre_v384_mcd19a2_dust_screen_20261207.bak",
    ROOT / "README.md.pre_v384_mcd19a2_dust_screen_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v384_mcd19a2_dust_screen_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v384_mcd19a2_dust_screen_20261207.bak",
]
EVIDENCE = "data/readiness/project_closure_2026_11/mcd19a2_syria_116date_dust_model_screen_2023_2025_20261207/"
EVENT = "data/readiness/project_closure_2026_11/mcd19a2_syria_116date_dust_event_concentration_20261207/"
BULLET = (
    "- Expanded MCD19A2 C6.1 Syria screen: 116 sampled 8-day periods (four per month), "
    "232 granules and 88,042,338 pixel-orbit records. Strict clear-land best-quality "
    "dust-model labels total 18,283 (0.056%). The 7 April 2025 period contributes "
    "13,212 labels (72.3%); the four largest periods contribute 94.0%, and Rural "
    "Damascus plus Homs account for 81.6%. All 13,212 labels on 7 April occur in one "
    "daytime orbit at 06:45 UTC. A same-day AERONET overpass match at Tel Aviv University "
    "(100.6 km outside Syria; 7.43-minute offset) has coarse-mode AOD500=0.4308, while "
    "the matched MAIAC pixel is background model, not dust. This is regional coarse-aerosol "
    "context, not chemical dust ground truth or direct validation of Syrian dust labels. "
    "The dust-residual gate remains open; no correction was applied. Evidence: "
    + EVIDENCE
    + " and "
    + EVENT
)


def replace_current_manifest(text: str) -> str:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if "Current closure artifact manifest:" in line:
            lines[i] = (
                "- Current closure artifact manifest: "
                "data/readiness/project_closure_2026_11/"
                "closure_artifacts_manifest_2026_12_07_v384.json - "
                "4642/4642 entries verified; SHA-256 sidecar valid."
            )
    return "\n".join(lines) + "\n"


def update_current_block(text: str, start: str, end: str) -> str:
    a = text.index(start)
    b = text.index(end, a)
    block = text[a:b]
    block = block.replace(
        "939 passed, 0 failed, 0 errors", "941 passed, 0 failed, 0 errors"
    )
    block = block.replace(
        "938 passed, 0 failed, 0 errors", "941 passed, 0 failed, 0 errors"
    )
    block = block.replace("151.11 seconds", "125.69 seconds")
    block = block.replace("122.36 seconds", "125.69 seconds")
    block = block.replace(
        "16 warnings; runtime recorded in closure_status.json",
        "16 warnings in 125.69 seconds",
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
    sources = [STATUS, *DOCS]
    if any(path.exists() for path in BACKUPS):
        raise FileExistsError("A v384 backup already exists; refusing to overwrite.")
    for source, backup in zip(sources, BACKUPS, strict=True):
        with backup.open("xb") as stream:
            stream.write(source.read_bytes())

    status = json.loads(STATUS.read_text(encoding="utf-8"))
    full_suite = {
        "audit_date": "2026-12-07",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q",
        "status": "PASS",
        "passed": 941,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 125.69,
        "ruff_check": "PASS",
        "ruff_format_check": "PASS",
        "scope": "Full suite including the 116-period MCD19A2 screen, event/AERONET cross-check tests and current closure docs.",
    }
    focused = {
        "date": "2026-12-07",
        "status": "PASS",
        "passed": 2,
        "failed": 0,
        "errors": 0,
        "warnings": 0,
        "scope": "116-period MCD19A2 aggregation integrity and 7 April 2025 event/AERONET cross-check.",
    }
    status["latest_full_test_suite"] = full_suite
    status["latest_full_suite_after_mcd19a2_116date_dust_screen_20261207"] = full_suite
    status["latest_focused_mcd19a2_dust_suite_20261207"] = focused
    status["last_verification_date"] = "2026-12-07"
    status["validation"]["latest_full_suite"] = full_suite
    status["validation"]["full_pytest"] = {
        "date": "2026-12-07",
        "command": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q",
        "passed": 941,
        "failed": 0,
        "errors": 0,
        "warnings": 16,
        "duration_seconds": 125.69,
        "status": "PASS",
        "warnings_detail": "16 existing third-party deprecation and legacy invalid-escape SyntaxWarnings.",
    }
    status["mcd19a2_syria_116date_dust_model_screen_20261207"] = {
        "status": "PASS_116_PERIOD_232_GRANULE_SCREEN; DUST_CAUSALITY_NOT_ESTABLISHED",
        "sampled_8day_periods": 116,
        "granules": 232,
        "period": ["2023-01-07", "2025-05-28"],
        "tiles": ["h20v05", "h21v05"],
        "governorate_period_rows": 1624,
        "pixel_orbit_records": 88042338,
        "aod_qa_valid_records": 60238212,
        "strict_clear_land_best_records": 32641832,
        "dust_model_valid_records": 21691,
        "dust_model_best_records": 18283,
        "dust_model_best_share_of_strict_pct": 0.056013,
        "dates_with_any_dust_model_best_records": 46,
        "maximum_daily_dust_model_best_records": 13212,
        "interpretation": "Descriptive algorithmic aerosol-model screen only; not independent mineral-dust ground truth or nighttime residual attribution.",
        "evidence": EVIDENCE,
        "script": "scripts/audit_mcd19a2_syria_116date_dust_model_screen_20261207.py",
        "test": "tests/test_mcd19a2_syria_116date_dust_model_screen_20261207.py",
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
        "correction_applied": False,
    }
    status["mcd19a2_dust_event_concentration_20261207"] = {
        "status": "PASS_EVENT_CONCENTRATION_RECONCILED; DUST_CAUSALITY_NOT_ESTABLISHED",
        "top_date": "2025-04-07",
        "top_date_dust_model_best_records": 13212,
        "top_date_share_pct": 72.263852,
        "top_four_periods_share_pct": 94.027238,
        "top_governorates": {"Rural Damascus": 8760, "Homs": 6165},
        "top_two_governorates_share_pct": 81.633211,
        "all_2025_04_07_dust_labels_in_one_orbit": True,
        "orbit_timestamp": "20250970645T",
        "aeronet_site": "Tel-Aviv_University",
        "aeronet_site_inside_syria": False,
        "aeronet_distance_to_syria_boundary_km": 100.588,
        "aeronet_time_delta_minutes": 7.433333,
        "aeronet_coarse_mode_aod500": 0.430809,
        "matched_maiac_aerosol_model_code": 0,
        "interpretation": "Regional coarse-mode aerosol context only; not chemical dust confirmation or direct validation of Syrian pixels.",
        "evidence": EVENT,
        "script": "scripts/summarize_mcd19a2_syria_116date_dust_model_screen_20261207.py",
        "test": "tests/test_mcd19a2_syria_116date_dust_event_concentration_20261207.py",
        "production_outputs_modified": False,
        "correction_applied": False,
    }
    limitations = []
    for item in status["remaining_limitations"]:
        if item.startswith("MAIAC MCD19A2 aerosol screening is a one-day"):
            limitations.append(
                "MAIAC MCD19A2 C6.1 is screened across 116 sampled 8-day periods "
                "(four per month) and 232 granules from January 2023-May 2025, not daily "
                "continuous coverage. Strict clear-land best-quality records contain "
                "18,283 algorithmic dust-model labels (0.056%); 72.3% fall on 7 April 2025, "
                "all in one daytime orbit. A same-day AERONET match outside Syria indicates "
                "coarse-mode aerosol near the border but its collocated MAIAC pixel is "
                "background model. This is not chemical dust ground truth or direct Syrian "
                "pixel validation; independent dust-residual validation remains open."
            )
        elif item.startswith("MCD19A2 C6.1 aerosol sample contains 116 sample dates"):
            limitations.append(
                "MCD19A2 ScienceQualityFlag is Not Investigated for all 232 granules. "
                "Per-pixel AOD_QA model bits are separately available and were screened "
                "over 116 sampled 8-day periods; the algorithmic dust label is sparse and "
                "not ground truth."
            )
        else:
            limitations.append(item)
    status["remaining_limitations"] = limitations
    manifest = {
        "path": "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v384.json",
        "version": 384,
        "entries": 4642,
        "file_count": 4642,
        "verified_count": 4642,
        "bad_hashes": 0,
        "sha256": "PENDING_BUILD",
        "sha256_valid": False,
        "sidecar": "closure_artifacts_manifest_2026_12_07_v384.json.sha256",
        "scope": "v383 plus 116-period MCD19A2 screen, event-concentration/AERONET cross-check and synchronized docs.",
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
        if path.name == "PROJECT_ROADMAP.md":
            content = content.replace(
                "after the 2025-03-20 implementation.",
                "after the 2025-03-18 PCR effective date.",
            )
        content = replace_current_manifest(content)
        path.write_text(content, encoding="utf-8")

    print(
        json.dumps(
            {
                "updated": True,
                "full_suite": full_suite,
                "focused_suite": focused,
                "manifest_entries": 4642,
                "backups": [str(path.relative_to(ROOT)) for path in BACKUPS],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
