from __future__ import annotations

import json
from pathlib import Path

try:
    from scripts.safe_acquisition_io import atomic_write_text
except ModuleNotFoundError:  # Direct execution
    from safe_acquisition_io import atomic_write_text

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"


def audit() -> dict:
    closure_status = json.loads(
        (CLOSURE / "closure_status.json").read_text(encoding="utf-8")
    )
    pointer = closure_status["closure_artifact_manifest"]
    active = Path(pointer["path"]).name
    expected_entries = pointer["entries"]
    checks = []
    for rel in [
        "README.md",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
        "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    ]:
        text = (ROOT / rel).read_text(encoding="utf-8")
        current_lines = [
            line
            for line in text.splitlines()
            if "Current closure artifact manifest:" in line
            or "Current closure manifest:" in line
        ]
        ok = bool(current_lines) and all(
            active in line
            and f"{expected_entries}/{expected_entries} entries verified" in line
            for line in current_lines
        )
        checks.append(
            {
                "check": f"{rel}_active_manifest_pointer",
                "status": "PASS" if ok else "FAIL",
                "active_pointer_lines": len(current_lines),
            }
        )
        stale = [line for line in current_lines if active not in line]
        checks.append(
            {
                "check": f"{rel}_no_stale_current_pointer",
                "status": "PASS" if not stale else "FAIL",
                "stale_current_pointer_lines": len(stale),
            }
        )
    ok = (
        pointer["entries"] == pointer["verified_count"] == expected_entries
        and pointer["bad_hashes"] == 0
        and pointer["sha256_valid"] is True
        and pointer["path"].endswith(active)
    )
    checks.append(
        {
            "check": "closure_status_manifest_pointer_and_integrity",
            "status": "PASS" if ok else "FAIL",
            "active_manifest": active,
            "entries": pointer["entries"],
            "verified": pointer["verified_count"],
        }
    )
    failed = [x for x in checks if x["status"] != "PASS"]
    return {
        "audit": "authoritative_document_current_manifest_pointer_consistency",
        "date": "2026-12-09",
        "status": "PASS" if not failed else "FAIL",
        "checks": len(checks),
        "passed": len(checks) - len(failed),
        "failed": len(failed),
        "active_manifest": active,
        "active_entries": expected_entries,
        "details": checks,
        "interpretation": "Only lines explicitly labelled Current were evaluated. Historical manifest checkpoints and historical test counts are retained as audit history and are not rewritten.",
    }


def main() -> None:
    result = audit()
    atomic_write_text(
        CLOSURE / "authoritative_manifest_pointer_consistency_2026_12_09_v454.json",
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
    )
    lines = [
        "# Authoritative current-manifest pointer consistency audit",
        "",
        f"- Result: **{result['status']}** ({result['passed']}/{result['checks']} checks passed)",
        f"- Active manifest: `{result['active_manifest']}` ({result['active_entries']} entries)",
        "",
        "| Check | Result |",
        "|---|---|",
    ]
    lines.extend(
        f"| {item['check']} | {item['status']} |" for item in result["details"]
    )
    lines.extend(
        [
            "",
            result["interpretation"],
            "",
            "No raw HDF5, production outputs, historical reports, or scientific gate dispositions were modified. Release remains PARTIALLY_COMPLETE.",
            "",
        ]
    )
    atomic_write_text(
        CLOSURE / "authoritative_manifest_pointer_consistency_2026_12_09_v454.md",
        "\n".join(lines),
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
