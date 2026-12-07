import json
import pytest
from scripts.audit_closure_status_integrity_20261205 import RECENT_KEYS, audit_status


def fixture(tmp_path, release="PARTIALLY_COMPLETE"):
    d = tmp_path / "data/readiness/project_closure_2026_11"
    d.mkdir(parents=True)
    for key in ("a", "b"):
        (d / f"{key}.json").write_text(json.dumps({"status": "PASS"}), encoding="utf-8")
        (d / f"{key}.md").write_text("audit", encoding="utf-8")
    manifest = {"files": [], "file_count": 0}
    (d / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    pointer = {
        "path": str(d / "manifest.json"),
        "entries": 0,
        "verified_count": 0,
        "bad_hashes": 0,
    }
    status = {
        "release_status": release,
        "closure_artifact_manifest": pointer,
        "validation": {"closure_artifact_manifest": pointer},
        "latest_full_test_suite": {
            "status": "PASS",
            "passed": 10,
            "failed": 0,
            "errors": 0,
            "command": "pytest",
        },
        "latest_focused_test_suite": {
            "status": "PASS",
            "passed": 2,
            "failed": 0,
            "errors": 0,
            "command": "pytest focused",
        },
        "qa_lwm_indicator_sensitivity_29_months_2026_12_04": {
            "evidence_json": str(d / "a.json"),
            "evidence_markdown": str(d / "a.md"),
        },
        "temporal_indicator_semantics_audit_2026_12_04": {
            "evidence_json": str(d / "b.json"),
            "evidence_markdown": str(d / "b.md"),
        },
    }
    for index, key in enumerate(RECENT_KEYS):
        stem = "a" if index % 2 == 0 else "b"
        status[key] = {
            "evidence_json": str(d / f"{stem}.json"),
            "evidence_markdown": str(d / f"{stem}.md"),
        }
    p = d / "closure_status.json"
    p.write_text(json.dumps(status), encoding="utf-8")
    return p


def test_consistent_status_passes(tmp_path):
    p = fixture(tmp_path)
    result = audit_status(tmp_path, p)
    assert result["status"] == "PASS"


def test_root_nested_pointer_mismatch_fails(tmp_path):
    p = fixture(tmp_path)
    d = json.loads(p.read_text())
    d["validation"]["closure_artifact_manifest"]["entries"] = 1
    p.write_text(json.dumps(d))
    result = audit_status(tmp_path, p)
    assert not next(
        x
        for x in result["checks"]
        if x["check"] == "root_nested_manifest_pointers_equal"
    )["passed"]


def test_release_must_remain_partial(tmp_path):
    p = fixture(tmp_path, "READY")
    result = audit_status(tmp_path, p)
    assert not next(
        x for x in result["checks"] if x["check"] == "release_remains_partial"
    )["passed"]


def test_missing_evidence_fails(tmp_path):
    p = fixture(tmp_path)
    d = json.loads(p.read_text())
    d["qa_lwm_indicator_sensitivity_29_months_2026_12_04"]["evidence_json"] = (
        "missing.json"
    )
    p.write_text(json.dumps(d))
    result = audit_status(tmp_path, p)
    assert not next(
        x
        for x in result["checks"]
        if x["check"] == "recent_evidence_references_exist_and_parse"
    )["passed"]


def test_duplicate_json_keys_rejected(tmp_path):
    p = fixture(tmp_path)
    p.write_text('{"release_status":"PARTIALLY_COMPLETE","release_status":"READY"}')
    with pytest.raises(ValueError, match="duplicate JSON object key"):
        audit_status(tmp_path, p)
