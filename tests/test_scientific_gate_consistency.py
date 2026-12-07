import importlib.util
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts/audit_scientific_gate_consistency_20261204.py"
)
SPEC = importlib.util.spec_from_file_location("scientific_gate_consistency", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_scientific_gate_consistency_passes_all_checks():
    result = MODULE.audit()
    assert result["status"] == "PASS"
    assert result["checks_failed"] == 0
    assert result["checks_passed"] == result["check_count"]


def test_open_scientific_gates_remain_open():
    result = MODULE.audit()
    assert result["gate_dispositions"]["calibration_lut"] == "OPEN_NOT_CONFIRMED"
    assert (
        result["gate_dispositions"]["snow_residual"]
        == "OPEN_NOT_INDEPENDENTLY_VALIDATED"
    )
    assert (
        result["gate_dispositions"]["dust_residual"]
        == "OPEN_NOT_INDEPENDENTLY_VALIDATED"
    )
    assert (
        result["gate_dispositions"]["platform_comparability"] == "OPEN_NO_OVERLAP_DATA"
    )


def test_resolved_semantics_are_narrowly_scoped():
    result = MODULE.audit()
    assert (
        result["gate_dispositions"]["landwater_class5"]
        == "RESOLVED_SEMANTICS_AND_PARTITION"
    )
    assert (
        result["gate_dispositions"]["qa_num_semantics"] == "RESOLVED_AS_SEPARATE_FIELDS"
    )
    assert (
        "No deterministic QA-to-Num threshold"
        in MODULE.json.loads(MODULE.RECON_JSON.read_text(encoding="utf-8"))["gates"][
            "qa_num_semantics"
        ]["remaining_gap"]
    )


def test_audit_has_no_scientific_or_production_side_effects():
    result = MODULE.audit()
    assert result["raw_hdf5_modified"] is False
    assert result["production_outputs_modified"] is False
    assert result["network_access"] is False
    assert result["downloads"] is False
    assert result["license_terms_accepted"] is False


def test_output_writer_refuses_to_overwrite_either_existing_artifact(tmp_path):
    import pytest

    result = MODULE.audit()
    json_path = tmp_path / "audit.json"
    md_path = tmp_path / "audit.md"
    json_path.write_text("preserve-json", encoding="utf-8")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        MODULE.write_outputs(result, json_path, md_path)
    assert json_path.read_text(encoding="utf-8") == "preserve-json"
    assert not md_path.exists()


def test_output_writer_creates_a_complete_pair_in_empty_destination(tmp_path):
    import json

    result = MODULE.audit()
    json_path = tmp_path / "audit.json"
    md_path = tmp_path / "audit.md"
    MODULE.write_outputs(result, json_path, md_path)
    assert json.loads(json_path.read_text(encoding="utf-8"))["status"] == "PASS"
    assert "Gate dispositions" in md_path.read_text(encoding="utf-8")


def test_output_writer_failure_during_first_staged_file_publishes_neither_file(
    tmp_path, monkeypatch
):
    import pytest

    result = MODULE.audit()
    json_path = tmp_path / "audit.json"
    md_path = tmp_path / "audit.md"

    def fail_json_serialization(*args, **kwargs):
        raise RuntimeError("simulated serialization failure")

    monkeypatch.setattr(MODULE.json, "dumps", fail_json_serialization)
    with pytest.raises(RuntimeError, match="simulated serialization failure"):
        MODULE.write_outputs(result, json_path, md_path)

    assert not json_path.exists()
    assert not md_path.exists()
    assert not (
        tmp_path / ".scientific_gate_consistency_audit_2026_12_04.building"
    ).exists()
    assert not (
        tmp_path / ".scientific_gate_consistency_audit_2026_12_04.transaction.json"
    ).exists()


def test_output_writer_rejects_different_parent_directories(tmp_path):
    import pytest

    result = MODULE.audit()
    with pytest.raises(ValueError, match="must share one output directory"):
        MODULE.write_outputs(
            result, tmp_path / "audit.json", tmp_path / "other" / "audit.md"
        )
