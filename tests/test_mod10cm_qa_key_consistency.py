from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "audit_mod10cm_qa_key_consistency_20261204.py"
)
SPEC = importlib.util.spec_from_file_location("mod10cm_qa_key_consistency", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_mod10cm_c61_qa_key_uses_guide_and_granule_mapping():
    meanings = MODULE.interpret_qa_key(MODULE.EXPECTED_KEY)
    assert meanings[0] == "good_quality"
    assert meanings[1] == "other_quality"
    assert meanings[252] == "antarctica_mask"
    assert meanings[254] == "water_mask"
    assert meanings[255] == "fill"


def test_mod10cm_qa_key_rejects_conflicting_reversed_mapping():
    with pytest.raises(ValueError, match="Unexpected MOD10CM"):
        MODULE.interpret_qa_key("0=other quality, 1=good quality")


def test_mod10cm_audit_import_is_read_only():
    assert callable(MODULE.audit)
    assert MODULE.JSON_OUT.name == "mod10cm_qa_key_consistency_audit_2026_12_04.json"


def test_mod10cm_raw_qa_audit_evidence_covers_all_29_granules():
    import json

    evidence = MODULE.BASE / "mod10cm_qa_key_consistency_audit_2026_12_04.json"
    data = json.loads(evidence.read_text(encoding="utf-8"))
    assert data["granules_inspected"] == data["expected_months"] == 29
    assert all(data["checks"].values())
    assert data["global_pixel_code_counts_across_granules"]["0"] == 169547569
    assert data["global_pixel_code_counts_across_granules"]["1"] == 33228989
    assert data["determination"].startswith("LOCAL_QA_SEMANTICS_CONFIRMED")


def test_mod10cm_staged_writer_publishes_complete_pair(tmp_path, monkeypatch):
    MODULE.BASE = tmp_path
    MODULE.JSON_OUT = tmp_path / "audit.json"
    MODULE.MD_OUT = tmp_path / "audit.md"
    monkeypatch.setattr(MODULE, "render_markdown", lambda data: "rendered audit")
    data = {"granules_inspected": 29}
    assert MODULE.write_outputs(data) == "PUBLISHED"
    assert json.loads(MODULE.JSON_OUT.read_text(encoding="utf-8")) == data
    assert MODULE.MD_OUT.read_text(encoding="utf-8") == "rendered audit"


def test_mod10cm_staged_writer_discards_pair_on_second_write_failure(
    tmp_path, monkeypatch
):
    MODULE.BASE = tmp_path
    MODULE.JSON_OUT = tmp_path / "audit.json"
    MODULE.MD_OUT = tmp_path / "audit.md"
    monkeypatch.setattr(MODULE, "render_markdown", lambda data: "rendered audit")
    original = Path.write_text

    def fail_markdown(path, data, *args, **kwargs):
        if path.name == "audit.md" and path.parent.name.endswith(".building"):
            raise OSError("simulated Markdown write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_markdown)
    with pytest.raises(OSError, match="simulated Markdown write failure"):
        MODULE.write_outputs({"granules_inspected": 29})
    assert not MODULE.JSON_OUT.exists()
    assert not MODULE.MD_OUT.exists()
