from __future__ import annotations

from closure_status_io import write_json_with_exclusive_backup

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
STATUS = CLOSURE / "closure_status.json"
EVIDENCE = CLOSURE / "vnp46a1_a2_cmr_event_metadata_v3.json"


def main() -> None:
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    products = {}
    for product, result in evidence["products"].items():
        products[product] = {
            "event_window": result["event_window"],
            "local_inputpointer_unique_granules": result[
                "local_unique_producer_granule_ids"
            ],
            "cmr_matched_granules": result["matched_local_ids"],
            "local_ids_missing_from_cmr": len(result["local_ids_missing_from_cmr"]),
            "pge_version_distribution": result[
                "pge_version_distribution_for_matched_local_ids"
            ],
            "production_datetime_filename_exact_matches": result[
                "filename_timestamp_vs_cmr_production_datetime"
            ]["exact_matches"],
            "production_datetime_filename_mismatches": result[
                "filename_timestamp_vs_cmr_production_datetime"
            ]["mismatches"],
            "provider_insert_date_distribution": result[
                "provider_insert_date_distribution"
            ],
            "provider_update_date_distribution": result[
                "provider_update_date_distribution"
            ],
        }

    status["validation"]["vnp46a1_a2_cmr_event_metadata"] = {
        "source": "NASA CMR public UMM granule metadata",
        "authentication": "No Earthdata token or authenticated download",
        "metadata_only": True,
        "products": products,
        "all_local_event_inputpointer_ids_found_in_cmr": evidence[
            "all_local_event_inputpointer_ids_found_in_cmr"
        ],
        "lut_version_exposed_by_cmr_umm": False,
        "corrected_lut_lineage_confirmed": False,
        "status": (
            "CMR_METADATA_MATCH_COMPLETE; PGE_AND_PRODUCTION_METADATA_RECONCILED; "
            "LUT_PROVENANCE_UNAVAILABLE"
        ),
        "interpretation": (
            "All 92 VNP46A1 and 104 VNP46A2 local event-window InputPointer granules "
            "were found in CMR UMM metadata. Filename production timestamps exactly "
            "match CMR ProductionDateTime for all matched records. PGEVersion is "
            "2.0.14 for all matched A1 records and 2.0.5 for all matched A2 records. "
            "Provider Insert/Update dates are catalogue lifecycle dates, not proof "
            "of calibration reprocessing. CMR UMM exposes no LUT identifier or "
            "corrected-LUT flag; calibration lineage remains unconfirmed."
        ),
        "script": "scripts/audit_vnp46a1_a2_cmr_event_metadata_v3.py",
        "evidence": "data/readiness/project_closure_2026_11/vnp46a1_a2_cmr_event_metadata_v3.json",
    }

    # Remove earlier full-calendar assumptions that were not validated requirements.
    for key in ("inputpointer_missing_vs_full_calendar_expectation",):
        status["validation"].get("known_calibration_event_2024", {}).pop(key, None)
        status["validation"].get("snpp_event_window_audit", {}).pop(key, None)

    lineage = status["validation"].get("vnp46a3_inputpointer_event_lineage", {})
    lineage.pop("missing_daily_input_records", None)
    lineage.pop("event_missing_input_records", None)
    lineage["theoretical_full_calendar_reference_count"] = 1460
    lineage["full_calendar_completeness_requirement_validated"] = False
    lineage["calendar_coverage_interpretation"] = (
        "The 1,460 full-calendar reference is theoretical only. NASA product "
        "documentation reviewed for this audit does not establish that every "
        "calendar day must appear in InputPointer. No missing-required-input count "
        "is asserted from that comparator."
    )
    lineage["status"] = (
        "INPUTPOINTERS_PARSED; CALENDAR_COMPLETENESS_REQUIREMENT_UNVERIFIED; "
        "CORRECTED_LUT_AND_SYRIA_SPATIAL_IMPACT_UNVERIFIED"
    )
    status["validation"]["vnp46a3_inputpointer_event_lineage"] = lineage

    for section in ("known_calibration_event_2024", "snpp_event_window_audit"):
        block = status["validation"].get(section, {})
        block["full_calendar_completeness_requirement_validated"] = False
        block["corrected_lut_lineage_confirmed"] = False
        status["validation"][section] = block

    lint = status.setdefault("validation", {}).setdefault("static_lint", {})
    lint_files = set(lint.get("files", []))
    lint_files.discard("scripts/audit_vnp46a1_a2_cmr_event_metadata.py")
    lint_files.discard("scripts/audit_vnp46a1_a2_cmr_event_metadata_v2.py")
    lint_files.update(
        {
            "scripts/audit_vnp46a1_a2_cmr_event_metadata_v3.py",
            "scripts/update_closure_status_cmr_event_metadata.py",
        }
    )
    lint["files"] = sorted(lint_files)

    status["release_status"] = "PARTIALLY_COMPLETE"
    backup_path = STATUS.with_name(
        "closure_status.json.cmr_event_metadata.pre_update.bak"
    )
    if backup_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite closure-status backup: {backup_path}"
        )
    write_json_with_exclusive_backup(STATUS, status, backup_path)
    print(
        "Updated closure status with CMR UMM event metadata and removed unvalidated full-calendar gap claims."
    )


if __name__ == "__main__":
    main()
