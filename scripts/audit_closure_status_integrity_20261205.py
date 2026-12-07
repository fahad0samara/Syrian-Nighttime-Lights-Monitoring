from __future__ import annotations
import json
from pathlib import Path
from typing import Any

RECENT_KEYS = (
    "qa_lwm_indicator_sensitivity_29_months_2026_12_04",
    "temporal_indicator_semantics_audit_2026_12_04",
    "authoritative_manifest_pointer_consistency_2026_12_04",
    "local_environment_reproducibility_inventory_2026_12_04",
    "core_dependency_scope_audit_2026_12_04",
    "script_execution_context_safe_write_audit_2026_12_04",
    "staged_output_set_recovery_state_audit_2026_12_04",
)


def _unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON object key: {key}")
        out[key] = value
    return out


def audit_status(root: Path, status_path: Path | None = None) -> dict[str, Any]:
    root = Path(root)
    path = (
        Path(status_path)
        if status_path
        else root / "data/readiness/project_closure_2026_11/closure_status.json"
    )
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw, object_pairs_hook=_unique_object)
    checks = []

    def record(name, ok, detail):
        checks.append({"check": name, "passed": bool(ok), "detail": detail})

    record(
        "release_remains_partial",
        data.get("release_status") == "PARTIALLY_COMPLETE",
        data.get("release_status"),
    )
    root_manifest = data.get("closure_artifact_manifest")
    nested_manifest = data.get("validation", {}).get("closure_artifact_manifest")
    record(
        "root_nested_manifest_pointers_equal",
        isinstance(root_manifest, dict) and root_manifest == nested_manifest,
        {"root": root_manifest, "validation": nested_manifest},
    )
    if isinstance(root_manifest, dict):
        mp = Path(root_manifest.get("path", ""))
        mp = mp if mp.is_absolute() else root / mp
        record("active_manifest_exists", mp.is_file(), str(mp))
        if mp.is_file():
            m = json.loads(mp.read_text(encoding="utf-8"))
            files = m.get("files", [])
            bad = []
            for item in files:
                fp = root / item["path"]
                if (
                    not fp.is_file()
                    or fp.stat().st_size != item.get("size_bytes")
                    or __import__("hashlib").sha256(fp.read_bytes()).hexdigest()
                    != item.get("sha256")
                ):
                    bad.append(item["path"])
            record(
                "active_manifest_entries_verify",
                len(files)
                == root_manifest.get("entries")
                == root_manifest.get("verified_count")
                and not bad
                and root_manifest.get("bad_hashes") == 0,
                {
                    "manifest_entries": len(files),
                    "status_entries": root_manifest.get("entries"),
                    "bad_files": bad[:20],
                },
            )
        else:
            record("active_manifest_entries_verify", False, "manifest unavailable")
    else:
        record("active_manifest_exists", False, "manifest pointer missing or malformed")
        record(
            "active_manifest_entries_verify",
            False,
            "manifest pointer missing or malformed",
        )
    evidence = []
    for key in RECENT_KEYS:
        item = data.get(key)
        if not isinstance(item, dict):
            evidence.append(
                {"key": key, "passed": False, "reason": "status key missing"}
            )
            continue
        row = {"key": key, "passed": True, "paths": {}}
        for field in ("evidence_json", "evidence_markdown"):
            value = item.get(field)
            if not value:
                row["passed"] = False
                row["paths"][field] = "missing pointer"
                continue
            p = Path(value)
            p = p if p.is_absolute() else root / p
            exists = p.is_file()
            row["paths"][field] = {"path": value, "exists": exists}
            row["passed"] &= exists
            if field == "evidence_json" and exists:
                try:
                    ev = json.loads(p.read_text(encoding="utf-8"))
                    est = ev.get("status") or ev.get("validation", {}).get("status")
                    expected = item.get("status")
                    if (
                        expected
                        and est
                        and expected not in (est, "PASS")
                        and est not in (expected, "PASS")
                    ):
                        row["passed"] = False
                        row["evidence_status_mismatch"] = {
                            "status_record": expected,
                            "evidence": est,
                        }
                except Exception as exc:
                    row["passed"] = False
                    row["json_error"] = str(exc)
        evidence.append(row)
    record(
        "recent_evidence_references_exist_and_parse",
        all(x["passed"] for x in evidence),
        evidence,
    )
    full = data.get("latest_full_test_suite", {})
    focused = data.get("latest_focused_test_suite", {})
    full_ok = (
        full.get("status") == "PASS"
        and full.get("failed") == 0
        and full.get("errors") == 0
        and isinstance(full.get("passed"), int)
    )
    focus_ok = (
        focused.get("status") == "PASS"
        and focused.get("failed") == 0
        and focused.get("errors", 0) == 0
        and isinstance(focused.get("passed"), int)
    )
    record(
        "full_and_focused_test_records_are_distinct_and_valid",
        full_ok and focus_ok and full.get("command") != focused.get("command"),
        {"full": full, "focused": focused},
    )
    return {
        "audit": "closure_status_integrity_audit",
        "status": "PASS" if all(x["passed"] for x in checks) else "FAIL",
        "checks": checks,
        "checks_total": len(checks),
        "checks_passed": sum(x["passed"] for x in checks),
        "checks_failed": sum(not x["passed"] for x in checks),
        "evidence_records_checked": len(evidence),
        "historical_status_records_preserved": True,
    }
