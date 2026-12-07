import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_vnp46a3_processing_metadata_20261203.py"


def load_module():
    spec = importlib.util.spec_from_file_location("vnp46a3_processing_metadata", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_metadata_audit_import_safe_and_fail_closed():
    load_module()
    assert (
        "Refusing to overwrite VNP46A3 processing metadata evidence"
        in SCRIPT.read_text(encoding="utf-8")
    )


def test_all_58_granules_have_consistent_processing_versions_and_no_lut_key():
    module = load_module()
    data = module.build_audit()
    assert data["granule_count"] == 58
    assert data["unique_month_count"] == 29
    assert data["all_months_have_two_tile_granules"] is True
    assert data["algorithm_and_pge_fields_complete"] is True
    assert data["single_algorithm_version"] is True
    assert data["single_pge_version"] is True
    assert data["single_process_version"] is True
    assert data["single_platform"] is True
    assert data["attribute_values"]["AlgorithmVersion"] == {"NPP_PR46A3 2.0.0": 58}
    assert data["attribute_values"]["PGEVersion"] == {"2.0.5": 58}
    assert data["attribute_values"]["PGENumber"] == {"556": 58}
    assert data["attribute_values"]["PlatformShortName"] == {"SUOMI-NPP": 58}
    assert data["explicit_lut_or_calibration_root_attribute_keys"] == {}
    assert data["lut_provenance_confirmed"] is False
    assert data["missing_attribute_counts"] == {field: 0 for field in module.FIELDS}
    assert data["inputpointer_daily_product_reference_counts"]["VNP46A1"] > 0
    assert data["inputpointer_daily_product_reference_counts"]["VNP46A2"] > 0
    assert data["production_time_min"].startswith("2025-04-29")
    assert data["production_time_max"].startswith("2026-03-05")


def test_main_refuses_to_overwrite_existing_evidence(tmp_path):
    module = load_module()
    module.JSON_OUT = tmp_path / "existing.json"
    module.MD_OUT = tmp_path / "existing.md"
    module.JSON_OUT.write_text("keep", encoding="utf-8")
    with pytest.raises(
        FileExistsError,
        match="Refusing to overwrite VNP46A3 processing metadata evidence",
    ):
        module.main()
    assert module.JSON_OUT.read_text(encoding="utf-8") == "keep"


def test_metadata_audit_staged_writer_publishes_complete_pair(tmp_path, monkeypatch):
    module = load_module()
    module.CLOSURE = tmp_path
    module.JSON_OUT = tmp_path / "audit.json"
    module.MD_OUT = tmp_path / "audit.md"
    monkeypatch.setattr(module, "render_markdown", lambda data: "rendered report")
    data = {"granule_count": 58, "release_status": "PARTIALLY_COMPLETE"}
    publication = module.write_outputs(data)
    assert publication == "PUBLISHED"
    assert module.JSON_OUT.is_file()
    assert module.MD_OUT.is_file()
    assert json.loads(module.JSON_OUT.read_text(encoding="utf-8")) == data
    assert module.MD_OUT.read_text(encoding="utf-8") == "rendered report"


def test_metadata_audit_staged_writer_discards_pair_when_markdown_write_fails(
    tmp_path, monkeypatch
):
    module = load_module()
    module.CLOSURE = tmp_path
    module.JSON_OUT = tmp_path / "audit.json"
    module.MD_OUT = tmp_path / "audit.md"
    monkeypatch.setattr(module, "render_markdown", lambda data: "rendered report")
    original = Path.write_text

    def fail_markdown_write(path, data, *args, **kwargs):
        if path.name == "audit.md" and path.parent.name.endswith(".building"):
            raise OSError("simulated Markdown write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_markdown_write)
    with pytest.raises(OSError, match="simulated Markdown write failure"):
        module.write_outputs({"granule_count": 58})
    assert not module.JSON_OUT.exists()
    assert not module.MD_OUT.exists()
    assert not list(tmp_path.glob(".*.building"))
