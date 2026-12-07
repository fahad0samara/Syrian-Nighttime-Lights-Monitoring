from __future__ import annotations

try:
    from scripts.closure_status_io import write_json_with_exclusive_backup
except ModuleNotFoundError as exc:
    if exc.name not in {"scripts", "scripts.closure_status_io"}:
        raise
    # Preserve direct `python scripts/<name>.py` execution, where the scripts
    # directory (rather than the repository root) is sys.path[0].
    from closure_status_io import write_json_with_exclusive_backup

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATUS = ROOT / "data" / "readiness" / "project_closure_2026_11" / "closure_status.json"
EVIDENCE = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "mcd19a2_aod_range_discrepancy_diagnostic.json"
)


def main():
    status_backup = STATUS.with_name(
        "closure_status.json.20261203_pre_mcd19a2_range_discrepancy_update.bak"
    )
    if status_backup.exists():
        raise FileExistsError(
            f"Refusing to overwrite closure-status backup: {status_backup}"
        )
    if not STATUS.is_file() or not EVIDENCE.is_file():
        raise FileNotFoundError(
            "Required closure status or MCD19A2 discrepancy evidence is missing"
        )
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    status.setdefault("validation", {})["mcd19a2_aod_range_discrepancy"] = {
        "date": evidence["date"],
        "tiles": evidence["tiles"],
        "guide_table_range_raw": evidence["comparison"]["C6.1_user_guide_table_5_3"],
        "guide_narrative_max_aod_047": evidence["comparison"][
            "C6.1_user_guide_section_2_narrative_max_aod_047"
        ],
        "granule_sds_attribute_range_raw": evidence["comparison"][
            "pilot_granule_sds_valid_range_attribute"
        ],
        "pilot_raw_max_nonfill": max(
            x["raw_max_nonfill"] for x in evidence["granules"]
        ),
        "all_tile_records_6001_to_8000": evidence["totals"]["all_tile_6001_8000"],
        "all_tile_records_above_8000": evidence["totals"]["all_tile_gt_8000"],
        "syria_records_6001_to_8000": evidence["totals"]["syria_6001_8000"],
        "syria_strict_range_policy_difference_records": (
            evidence["totals"]["syria_strict_guide_valid"]
            - evidence["totals"]["syria_strict_file_valid"]
        ),
        "status": "GUIDE_INTERNAL_RANGE_INCONSISTENCY_CONFIRMED; NO_PILOT_COUNT_IMPACT; NASA_CLARIFICATION_REQUIRED",
        "interpretation": (
            "Collection 6.1 User Guide Table 5.3 lists raw AOD range -100..8000, "
            "but Section 2 states the maximum AOD at 0.47 um is 6.0; both pilot granules "
            "declare -100..6000. No non-fill pilot values exceeded raw 4000, and no "
            "Syria strict-population records differed between the 6000 and 8000 policies. "
            "Do not select a universal future range silently."
        ),
        "script": "scripts/diagnose_mcd19a2_aod_range_discrepancy.py",
        "evidence": "data/readiness/project_closure_2026_11/mcd19a2_aod_range_discrepancy_diagnostic.json",
        "raw_aerosol_modified": False,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
    }
    write_json_with_exclusive_backup(STATUS, status, status_backup)
    print("Updated closure status: MCD19A2 AOD range discrepancy recorded.")


if __name__ == "__main__":
    main()
