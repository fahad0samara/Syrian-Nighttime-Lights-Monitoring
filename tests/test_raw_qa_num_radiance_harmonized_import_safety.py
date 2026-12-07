from __future__ import annotations
import importlib.util
from pathlib import Path
import geopandas as gpd
import h5py
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_raw_qa_num_radiance_harmonized_reconciliation.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "raw_qa_num_radiance_harmonized_audit", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_import_is_side_effect_free(monkeypatch):
    def forbidden(*a, **k):
        pytest.fail("Import performed source reads or output writes")

    monkeypatch.setattr(Path, "glob", forbidden)
    monkeypatch.setattr(Path, "mkdir", forbidden)
    monkeypatch.setattr(Path, "write_text", forbidden)
    monkeypatch.setattr(gpd, "read_file", forbidden)
    monkeypatch.setattr(pd, "read_csv", forbidden)
    monkeypatch.setattr(h5py, "File", forbidden)
    m = load_module()
    assert callable(m.main)


def test_existing_output_blocks_source_reads(tmp_path, monkeypatch):
    m = load_module()
    protected = tmp_path / "raw_qa_num_radiance_harmonized_reconciliation_29_months.csv"
    protected.write_text("preserve")

    def forbidden(*a, **k):
        raise AssertionError("Source read occurred before output preflight")

    monkeypatch.setattr(m, "OUT", tmp_path)
    monkeypatch.setattr(m.gpd, "read_file", forbidden)
    monkeypatch.setattr(m.pd, "read_csv", forbidden)
    monkeypatch.setattr(m.h5py, "File", forbidden)
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        m.main()
    assert protected.read_text() == "preserve"
