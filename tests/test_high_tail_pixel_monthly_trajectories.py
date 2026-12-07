import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_high_tail_pixel_monthly_trajectories_20261203.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "high_tail_monthly_trajectories", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_monthly_trajectory_audit_is_import_safe_and_fail_closed():
    load_module()
    assert (
        "Refusing to overwrite monthly high-tail trajectory evidence"
        in SCRIPT.read_text(encoding="utf-8")
    )


def test_monthly_trajectory_cohort_reconciles_exact_pixel_audit():
    rows, summary = load_module().build_artifact()
    assert len(rows) == 336
    assert summary["unique_pixels"] == 21
    assert summary["event_reference_pairs"] == 8
    assert summary["event_exceedances_gt1000"] == 62
    assert summary["reference_exceedances_gt1000"] == 0
    assert sum(summary["event_exceedance_qa_distribution"].values()) == 62
    assert summary["raw_or_production_files_modified"] is False
    assert summary["network_access"] is False
    assert all(
        len([r for r in rows if r["event_month"] == month and r["side"] == side]) == 21
        for month in {r["event_month"] for r in rows}
        for side in ("event", "reference")
    )


def test_monthly_trajectory_staged_writer_publishes_complete_set(tmp_path):
    module = load_module()
    module.CLOSURE = tmp_path
    module.CSV_OUT = tmp_path / "rows.csv"
    module.JSON_OUT = tmp_path / "summary.json"
    module.MD_OUT = tmp_path / "report.md"
    rows = [{"row": 1, "column": 2}]
    summary = {"unique_pixels": 1}
    assert module.write_outputs(rows, summary, "report") == "PUBLISHED"
    assert module.CSV_OUT.is_file()
    assert json.loads(module.JSON_OUT.read_text(encoding="utf-8")) == summary
    assert module.MD_OUT.read_text(encoding="utf-8") == "report"


def test_monthly_trajectory_staged_writer_discards_set_on_second_write_failure(
    tmp_path, monkeypatch
):
    module = load_module()
    module.CLOSURE = tmp_path
    module.CSV_OUT = tmp_path / "rows.csv"
    module.JSON_OUT = tmp_path / "summary.json"
    module.MD_OUT = tmp_path / "report.md"
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if path.name == "summary.json" and path.parent.name.endswith(".building"):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        module.write_outputs([{"row": 1}], {"unique_pixels": 1}, "report")
    assert not module.CSV_OUT.exists()
    assert not module.JSON_OUT.exists()
    assert not module.MD_OUT.exists()
