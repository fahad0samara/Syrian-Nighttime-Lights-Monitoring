from __future__ import annotations

import importlib.util
from pathlib import Path

import geopandas as gpd
import h5py
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_snow_qa_num_platform_29_months.py"


def load_module():
    spec = importlib.util.spec_from_file_location("snow_qa_num_platform_audit", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_import_is_side_effect_free(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail(
            "Import attempted source scanning, geospatial reads, HDF5 access, or writes"
        )

    monkeypatch.setattr(Path, "glob", forbidden)
    monkeypatch.setattr(Path, "mkdir", forbidden)
    monkeypatch.setattr(Path, "write_text", forbidden)
    monkeypatch.setattr(gpd, "read_file", forbidden)
    monkeypatch.setattr(h5py, "File", forbidden)
    module = load_module()
    assert callable(module.main)
    assert module.OUT.name == "project_closure_2026_11"


def test_existing_output_blocks_source_reads_and_directory_creation(
    tmp_path, monkeypatch
):
    module = load_module()
    (tmp_path / "snow_qa_num_platform_29_months_summary.json").write_text(
        "preserve", encoding="utf-8"
    )

    class NoSourceScan:
        def glob(self, *args, **kwargs):
            raise AssertionError("HDF5 source scan ran before output preflight")

    def forbidden(*args, **kwargs):
        raise AssertionError("Source data read ran before output preflight")

    monkeypatch.setattr(module, "OUT", tmp_path)
    monkeypatch.setattr(module, "RAW", NoSourceScan())
    monkeypatch.setattr(module.gpd, "read_file", forbidden)
    monkeypatch.setattr(module.h5py, "File", forbidden)
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
    assert (tmp_path / "snow_qa_num_platform_29_months_summary.json").read_text(
        encoding="utf-8"
    ) == "preserve"
