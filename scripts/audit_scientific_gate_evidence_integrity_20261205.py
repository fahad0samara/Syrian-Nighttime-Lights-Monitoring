from __future__ import annotations
import hashlib
import json
from pathlib import Path
from typing import Any


def audit_gates(root: Path, status_path: Path | None = None) -> dict[str, Any]:
    root = Path(root)
    p = (
        Path(status_path)
        if status_path
        else root / "data/readiness/project_closure_2026_11/closure_status.json"
    )
    d = json.loads(p.read_text(encoding="utf-8"))
    rec = d.get("scientific_release_gate_reconciliation_2026_12_03", {})
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "passed": bool(ok), "detail": detail})

    gates = rec.get("gates", {})
    required = {
        "calibration_lut": "OPEN_NOT_CONFIRMED",
        "snow_residual": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
        "dust_residual": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
        "platform_comparability": "OPEN_NO_OVERLAP_DATA",
        "landwater_class5": "RESOLVED_SEMANTICS_AND_PARTITION",
        "qa_num_semantics": "RESOLVED_AS_SEPARATE_FIELDS",
    }
    add("all_six_scientific_gates_present", set(gates) == set(required), sorted(gates))
    add(
        "gate_dispositions_match_evidence_based_baseline",
        all(gates.get(k, {}).get("status") == v for k, v in required.items()),
        {k: gates.get(k, {}).get("status") for k in required},
    )
    evidence = rec.get("evidence", [])
    results = []
    for item in evidence:
        fp = root / item.get("path", "")
        exists = fp.is_file()
        size = fp.stat().st_size if exists else None
        sha = hashlib.sha256(fp.read_bytes()).hexdigest() if exists else None
        results.append(
            {
                "path": item.get("path"),
                "exists": exists,
                "size_match": size == item.get("size_bytes"),
                "sha256_match": sha == item.get("sha256"),
            }
        )
    add(
        "all_reconciliation_evidence_hashes_match",
        len(evidence) == 8
        and all(x["exists"] and x["size_match"] and x["sha256_match"] for x in results),
        results,
    )
    add(
        "preconditions_not_misrepresented_as_gate_closure",
        rec.get("all_preconditions_pass") is True
        and rec.get("overall_release_status") == "PARTIALLY_COMPLETE"
        and d.get("release_status") == "PARTIALLY_COMPLETE",
        {
            "all_preconditions_pass": rec.get("all_preconditions_pass"),
            "reconciliation_release": rec.get("overall_release_status"),
            "current_release": d.get("release_status"),
        },
    )
    add(
        "no_licensing_or_network_side_effect_claimed",
        rec.get("license_terms_accepted") is False
        and rec.get("network_access_performed") is False
        and rec.get("no_production_changes") is True,
        {
            "license_terms_accepted": rec.get("license_terms_accepted"),
            "network_access_performed": rec.get("network_access_performed"),
            "no_production_changes": rec.get("no_production_changes"),
        },
    )
    return {
        "audit": "scientific_gate_evidence_integrity",
        "status": "PASS" if all(x["passed"] for x in checks) else "FAIL",
        "checks_total": len(checks),
        "checks_passed": sum(x["passed"] for x in checks),
        "checks_failed": sum(not x["passed"] for x in checks),
        "checks": checks,
    }
