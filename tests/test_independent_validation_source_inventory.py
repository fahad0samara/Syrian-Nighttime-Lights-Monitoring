import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_independent_validation_source_inventory_20261206.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "independent_validation_source_inventory", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_inventory_is_import_safe_and_fail_closed():
    module = load_module()
    assert module.JSON_OUT.name.endswith("2026_12_10_v2.json")
    assert module.MD_OUT.name.endswith("2026_12_10_v2.md")
    assert (
        "Refusing to overwrite independent-validation source inventory evidence"
        in SCRIPT.read_text(encoding="utf-8")
    )


def test_local_source_inventory_reconciles_product_counts_and_missing_roots():
    module = load_module()
    data = module.build_inventory()
    assert data["raster_file_count"] == 3234
    assert data["raster_product_prefix_counts"] == {
        "AERDB_L2_VIIRS": 18,
        "AERDT_L2_VIIRS": 18,
        "CLDMSK_L2_VIIRS": 13,
        "GHS_BUILT_S": 10,
        "MCD19A2": 234,
        "MOD10A1": 2,
        "MOD10A1F": 2646,
        "MOD10CM": 29,
        "VJ102DNB": 17,
        "VJ103DNB": 8,
        "VJ103MOD": 8,
        "VNP03DNB": 9,
        "VNP03MOD": 9,
        "VJ146A1": 30,
        "VJ146A2": 26,
        "VJ146A3": 2,
        "VJ246A2": 4,
        "VNP02DNB": 27,
        "VNP46A1": 40,
        "VNP46A2": 24,
        "VNP46A3": 60,
    }
    assert data["scanned_roots"]["data/raw"]["file_count"] == 3799
    assert data["scanned_roots"]["data/raw"]["extension_counts"][".gz"] == 120
    assert data["scanned_roots"]["data/raw"]["extension_counts"][".h5"] == 186
    assert data["scanned_roots"]["data/raw"]["extension_counts"][".nc"] == 127
    assert "UNCLASSIFIED" not in data["raster_product_prefix_counts"]
    assert data["scanned_roots"]["data/raw"]["extension_counts"][".json"] == 374
    assert data["scanned_roots"]["data/raw"]["extension_counts"][".csv"] == 4
    assert data["scanned_roots"]["data/raw"]["extension_counts"][".txt"] == 4
    assert data["scanned_roots"]["data/raw"]["extension_counts"][".bak"] == 1
    assert data["scanned_roots"]["data/raw"]["extension_counts"][".gpkg"] == 2
    assert data["scanned_roots"]["data/processed"]["file_count"] == 676
    assert data["scanned_roots"]["data/quality_assessment"]["file_count"] == 19
    assert data["scanned_roots"]["data/interim"]["exists"] is True
    assert data["scanned_roots"]["data/interim"]["file_count"] == 4
    assert data["scanned_roots"]["data/interim"]["extension_counts"] == {
        ".csv": 2,
        ".json": 2,
    }
    assert data["data_external_exists"] is False
    assert data["independent_reference_inventory"]["noaa20_vj146a3_granules_found"] == 2
    assert (
        data["independent_reference_inventory"][
            "second_aerosol_or_dust_raster_product_found"
        ]
        is False
    )
    reference = data["independent_reference_inventory"]
    assert (
        reference["regional_ground_reference_available_outside_raster_inventory"]
        is True
    )
    assert reference["regional_ground_reference_sites_inside_syria"] == 0
    assert reference["regional_ground_reference_nearest_site"] == "Migal"
    assert reference["regional_ground_reference_nearest_distance_to_syria_km"] == 4.247
    assert data["regional_ground_reference_inventory"]["sites_within_500km"] == 12
    assert reference["migal_maiac_collocation_unique_date_pairs"] == 50
    assert (
        abs(reference["migal_maiac_collocation_spearman_rho"] - 0.7796186944667212)
        < 1e-12
    )


def test_same_name_part_file_is_identical_and_preserved():
    module = load_module()
    check = module.build_inventory()["orphan_part_file_check"]
    assert check["both_exist"] is True
    assert check["byte_identical"] is True
    assert check["part_size_bytes"] == check["final_size_bytes"]
    assert check["disposition"] == "PRESERVED_DUPLICATE_TEMPORARY_FILE_NOT_DELETED"


def test_main_refuses_to_overwrite_existing_evidence(tmp_path):
    module = load_module()
    module.JSON_OUT = tmp_path / "existing.json"
    module.MD_OUT = tmp_path / "existing.md"
    module.JSON_OUT.write_text("keep", encoding="utf-8")
    with pytest.raises(
        FileExistsError,
        match="Refusing to overwrite independent-validation source inventory evidence",
    ):
        module.main()
    assert module.JSON_OUT.read_text(encoding="utf-8") == "keep"


def test_inventory_staged_writer_publishes_complete_pair(tmp_path, monkeypatch):
    module = load_module()
    module.CLOSURE = tmp_path
    module.JSON_OUT = tmp_path / "inventory.json"
    module.MD_OUT = tmp_path / "inventory.md"
    monkeypatch.setattr(module, "render_markdown", lambda data: "rendered inventory")
    data = {"raster_file_count": 91}
    assert module.write_outputs(data) == "PUBLISHED"
    assert json.loads(module.JSON_OUT.read_text(encoding="utf-8")) == data
    assert module.MD_OUT.read_text(encoding="utf-8") == "rendered inventory"


def test_inventory_staged_writer_discards_pair_on_second_write_failure(
    tmp_path, monkeypatch
):
    module = load_module()
    module.CLOSURE = tmp_path
    module.JSON_OUT = tmp_path / "inventory.json"
    module.MD_OUT = tmp_path / "inventory.md"
    monkeypatch.setattr(module, "render_markdown", lambda data: "rendered inventory")
    original = Path.write_text

    def fail_markdown(path, data, *args, **kwargs):
        if path.name == "inventory.md" and path.parent.name.endswith(".building"):
            raise OSError("simulated Markdown write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_markdown)
    with pytest.raises(OSError, match="simulated Markdown write failure"):
        module.write_outputs({"raster_file_count": 91})
    assert not module.JSON_OUT.exists()
    assert not module.MD_OUT.exists()
