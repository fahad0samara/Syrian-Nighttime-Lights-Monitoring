from __future__ import annotations

import hashlib
import json
from pathlib import Path

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution: python scripts/<audit>.py
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
STATUS_PATH = CLOSURE / "closure_status.json"
RECON_JSON = CLOSURE / "scientific_release_gate_reconciliation_2026_12_03.json"
RECON_MD = CLOSURE / "scientific_release_gate_reconciliation_2026_12_03.md"
EXPECTED = {
    "calibration_lut": "OPEN_NOT_CONFIRMED",
    "snow_residual": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
    "dust_residual": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
    "platform_comparability": "OPEN_NO_OVERLAP_DATA",
    "landwater_class5": "RESOLVED_SEMANTICS_AND_PARTITION",
    "qa_num_semantics": "RESOLVED_AS_SEPARATE_FIELDS",
}


def audit() -> dict:
    status = json.loads(STATUS_PATH.read_text(encoding="utf-8-sig"))
    machine = json.loads(RECON_JSON.read_text(encoding="utf-8-sig"))
    report = RECON_MD.read_text(encoding="utf-8")
    gates = machine["gates"]
    checks: dict[str, bool] = {}
    checks["overall_status_partially_complete"] = (
        status["release_status"] == "PARTIALLY_COMPLETE"
        and machine["overall_release_status"] == "PARTIALLY_COMPLETE"
    )
    checks["six_expected_gate_names"] = set(gates) == set(EXPECTED)
    checks["six_gate_dispositions_match"] = all(
        gates[name]["status"] == disposition for name, disposition in EXPECTED.items()
    )
    checks["all_audit_preconditions_pass"] = machine[
        "all_preconditions_pass"
    ] is True and all(machine["checks"].values())
    checks["preconditions_not_misrepresented_as_gate_closure"] = (
        "all_preconditions_pass" in machine
        and all(
            gates[name]["status"].startswith("OPEN_")
            for name in (
                "calibration_lut",
                "snow_residual",
                "dust_residual",
                "platform_comparability",
            )
        )
    )
    checks["report_contains_all_six_dispositions"] = all(
        f"`{disposition}`" in report for disposition in EXPECTED.values()
    ) and all(
        label in report
        for label in (
            "Corrected calibration LUT",
            "Residual snow",
            "Residual dust",
            "SNPP vs NOAA-20/21",
            "Land/Water class 5",
            "QA vs Num",
        )
    )
    checks["report_preserves_no_ministry_approval"] = (
        "not ministry" in report.lower() or "ministry approval" not in report.lower()
    )
    checks["report_keeps_no_production_change"] = (
        machine["no_production_changes"] is True
    )
    checks["license_not_accepted_and_no_network"] = (
        machine["license_terms_accepted"] is False
        and machine["network_access_performed"] is False
    )
    checks["all_listed_evidence_files_match_hash_and_size"] = True
    evidence_results = []
    for item in machine["evidence"]:
        path = ROOT / item["path"]
        valid = path.is_file() and path.stat().st_size == item["size_bytes"]
        if valid:
            valid = hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
        evidence_results.append({"path": item["path"], "exists_size_hash_match": valid})
        checks["all_listed_evidence_files_match_hash_and_size"] &= valid
    checks["resolved_class5_evidence_is_scoped"] = (
        gates["landwater_class5"]["status"] == EXPECTED["landwater_class5"]
        and "258,654" in gates["landwater_class5"]["supporting_evidence"]
        and "145" in gates["landwater_class5"]["supporting_evidence"]
    )
    checks["qa_num_no_deterministic_mapping_claim"] = (
        "No deterministic QA-to-Num threshold"
        in gates["qa_num_semantics"]["remaining_gap"]
        and "descriptive only" in gates["qa_num_semantics"]["disposition"]
    )
    checks["snow_dust_not_independently_validated"] = all(
        gates[name]["status"] == EXPECTED[name]
        for name in ("snow_residual", "dust_residual")
    )
    checks["platform_gap_not_claimed_as_failure_or_success"] = (
        gates["platform_comparability"]["status"] == EXPECTED["platform_comparability"]
        and "No cross-platform comparability claim"
        in gates["platform_comparability"]["disposition"]
    )
    checks["lut_lineage_not_claimed_confirmed"] = (
        gates["calibration_lut"]["status"] == EXPECTED["calibration_lut"]
        and "Do not claim corrected-LUT provenance"
        in gates["calibration_lut"]["disposition"]
    )
    return {
        "audit_date": "2026-12-04",
        "status": "PASS" if all(checks.values()) else "FAIL",
        "check_count": len(checks),
        "checks_passed": sum(checks.values()),
        "checks_failed": sum(not value for value in checks.values()),
        "checks": checks,
        "gate_dispositions": {name: gates[name]["status"] for name in gates},
        "evidence_files": evidence_results,
        "interpretation": "This is a consistency and evidence-integrity audit of the existing scientific gate record. It is not new scientific validation and does not close any open gate. all_preconditions_pass means the audit prerequisites passed, not that every scientific gate is closed.",
        "release_status": status["release_status"],
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "network_access": False,
        "downloads": False,
        "license_terms_accepted": False,
    }


def write_outputs(result: dict, json_path: Path, md_path: Path) -> None:
    json_path = Path(json_path)
    md_path = Path(md_path)
    if json_path.parent.resolve() != md_path.parent.resolve():
        raise ValueError(
            "Scientific gate audit JSON and Markdown must share one output directory"
        )

    rows = [
        "# Scientific gate consistency audit ? 4 December 2026",
        "",
        f"**Result: {result['status']} ? {result['checks_passed']}/{result['check_count']} checks passed.**",
        "",
        result["interpretation"],
        "",
        "## Gate dispositions",
        "",
        "| Gate | Disposition |",
        "|---|---|",
    ]
    rows += [
        f"| `{name}` | `{value}` |"
        for name, value in result["gate_dispositions"].items()
    ]
    rows += ["", "## Checks", ""] + [
        f"- {'PASS' if ok else 'FAIL'} ? `{name}`"
        for name, ok in result["checks"].items()
    ]
    rows += ["", "## Evidence file integrity", ""] + [
        f"- {'PASS' if item['exists_size_hash_match'] else 'FAIL'} ? `{item['path']}`"
        for item in result["evidence_files"]
    ]
    rows += [
        "",
        "## Safeguards",
        "",
        "- Read-only with respect to raw HDF5 and production outputs.",
        "- No network, downloads, or license acceptance.",
        "- No scientific gate was closed by this audit.",
        "",
    ]

    def build(stage: Path) -> None:
        (stage / json_path.name).write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (stage / md_path.name).write_text("\n".join(rows), encoding="utf-8")

    publication = run_staged_output_set(
        json_path.parent,
        "scientific_gate_consistency_audit_2026_12_04",
        [json_path.name, md_path.name],
        build,
    )
    print(f"staged scientific gate audit output pair: {publication}")


def main() -> None:
    result = audit()
    json_path = CLOSURE / "scientific_gate_consistency_audit_2026_12_04.json"
    md_path = CLOSURE / "scientific_gate_consistency_audit_2026_12_04.md"
    write_outputs(result, json_path, md_path)
    print(
        json.dumps(
            {
                "status": result["status"],
                "checks_passed": result["checks_passed"],
                "checks_failed": result["checks_failed"],
                "json": str(json_path),
                "markdown": str(md_path),
            },
            indent=2,
        )
    )
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
