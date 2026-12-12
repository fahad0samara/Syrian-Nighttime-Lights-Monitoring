import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def test_readme_and_release_roadmap_show_current_authoritative_status():
    status = json.loads((BASE / "closure_status.json").read_text(encoding="utf-8"))
    assert status["release_status"] == "PARTIALLY_COMPLETE"
    validation = status["validation"]
    root_manifest = status["closure_artifact_manifest"]
    nested_manifest = validation["closure_artifact_manifest"]
    manifest_name = Path(root_manifest["path"]).name
    assert manifest_name == Path(nested_manifest["path"]).name
    assert manifest_name.startswith("closure_artifacts_manifest_")
    manifest_path = BASE / manifest_name
    manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    sidecar = Path(str(manifest_path) + ".sha256")
    assert root_manifest["entries"] == nested_manifest["entries"]
    assert root_manifest["entries"] == manifest_data["file_count"]
    assert root_manifest["sha256"] == nested_manifest["sha256"] == manifest_sha
    assert root_manifest["sha256_valid"] and nested_manifest["sha256_valid"]
    assert sidecar.read_text(encoding="ascii").strip().split()[0] == manifest_sha
    assert (
        validation["latest_full_suite"]["passed"]
        == status["latest_full_test_suite"]["passed"]
    )
    assert validation["latest_full_suite"]["failed"] == 0
    verification_date = __import__("datetime").date.fromisoformat(
        status["last_verification_date"]
    )
    expected_date = f"{verification_date.day} {verification_date.strftime('%B %Y')}"
    expected_heading = f"Authoritative closure status - {expected_date}"
    for rel in ("README.md", "docs/release_candidate_2026_11/PROJECT_ROADMAP.md"):
        content = (ROOT / rel).read_text(encoding="utf-8")
        assert expected_heading in content
        current = content.split("## Authoritative closure status", 1)[1].split(
            "\n---", 1
        )[0]
        suite = validation["latest_full_suite"]
        entries = root_manifest["entries"]
        assert f"{suite['passed']} passed, 0 failed, 0 errors" in current
        assert f"{entries}/{entries} entries verified" in current
        assert "seconds" in current
        assert "PARTIALLY_COMPLETE" in current
        assert manifest_name in current
        assert "NOT_INDEPENDENTLY_VALIDATED" in current
        assert "Phase4DO post-audit reconciliation added:" in current
        assert "Phase4DO current-script review fixed an overwrite hole" in current
        assert "Isolated Phase4DO re-execution completed successfully:" in current
        assert (
            "Area-method sensitivity was quantified against WGS84 geodesic areas"
            in current
        )


def test_release_roadmap_marks_old_disk_space_checkpoint_as_superseded():
    content = (ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md").read_text(
        encoding="utf-8"
    )
    assert "Historical checkpoint only: the 155-test result" in content
    assert "full-suite status after this change remains unverified" not in content


def test_legacy_script_import_safety_is_documented():
    status = json.loads((BASE / "closure_status.json").read_text(encoding="utf-8"))
    audit = status["validation"]["legacy_script_import_safety"]
    assert audit["scripts_reviewed"] == audit["scripts_fixed"] == 20
    assert audit["full_suite_after_change"]["passed"] == 228
    assert audit["limitations"].startswith("No execution-time overwrite guard")


def test_monthly_overwrite_guard_repair_is_documented():
    status = json.loads((BASE / "closure_status.json").read_text(encoding="utf-8"))
    audit = status["validation"]["phase4d_monthly_overwrite_guard"]
    assert audit["scripts_repaired"] == 18
    assert len(audit["scripts"]) == 18
    assert audit["full_suite_after_change"]["passed"] == 228
    assert audit["production_outputs_modified"] is False


def test_execution_log_overwrite_guard_audit_is_documented():
    status = json.loads((BASE / "closure_status.json").read_text(encoding="utf-8"))
    audit = status["validation"]["phase4d_monthly_overwrite_guard"]
    assert audit["scripts_repaired"] == 18
    assert len(audit["scripts"]) == 18
    assert audit["full_suite_after_change"]["passed"] == 228
    assert audit["production_outputs_modified"] is False


def test_authoritative_release_checkpoint_supersedes_stale_platform_state():
    status = json.loads(
        (ROOT / "data/readiness/project_closure_2026_11/closure_status.json").read_text(
            encoding="utf-8"
        )
    )
    current = status["authoritative_release_checkpoint_2026_12_07"]
    assert current["status"] == "PARTIALLY_COMPLETE"
    assert current["supersedes_historical_no_overlap_claims"] is True
    assert current["platform_comparison"]["months"] == 29
    assert current["platform_comparison"]["valid_paired_pixels"] == 31037777
    assert current["platform_comparison"]["strict_qa0_common_lwm_pairs"] == 30719216
    assert current["pge556_build_suffix"].startswith("UNRESOLVED")
    assert current["snow_disposition"].startswith("DO_NOT_APPLY_SNOW_CORRECTION")
    assert current["production_data_modified"] is False
    assert current["correction_applied"] is False


def test_authoritative_checkpoint_is_documented_in_current_release_docs():
    for relative in [
        "README.md",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
        "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    ]:
        content = (ROOT / relative).read_text(encoding="utf-8")
        assert "Authoritative closure checkpoint - 9 December 2026" in content
        assert "Earlier no-overlap / no-NOAA-20 statements" in content


def test_project_execution_closure_is_distinct_from_scientific_release_status():
    status = json.loads((BASE / "closure_status.json").read_text(encoding="utf-8"))
    assert status["project_closure_status"] == "CLOSED_WITH_LIMITATIONS"
    assert status["project_closure_date"] == "2026-12-12"
    assert status["project_closure_decision"]["status"] == "CLOSED_WITH_LIMITATIONS"
    assert status["project_closure_decision"]["scientific_release_status"] == "PARTIALLY_COMPLETE"
    assert status["release_status"] == "PARTIALLY_COMPLETE"
    assert len(status["project_closure_decision"]["remaining_scientific_gates"]) >= 2
    for relative in (
        "README.md",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
        "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
        "data/readiness/project_closure_2026_11/FINAL_PROJECT_CLOSURE_RECONCILIATION_2026_12_10.md",
        "outputs/new_study_2026/researcher_guidance_execution_20261210/DECISION_NOTE.md",
    ):
        text = (ROOT / relative).read_text(encoding="utf-8")
        assert "CLOSED_WITH_LIMITATIONS" in text
        assert "PARTIALLY_COMPLETE" in text
    report = (BASE / "FINAL_PROJECT_CLOSURE_RECONCILIATION_2026_12_10.md").read_text(encoding="utf-8")
    assert "same-day MOD10A1 NDSI" in report
    assert "was not applied across all 116 dates" in report
    assert "no snow correction is applied" in report
