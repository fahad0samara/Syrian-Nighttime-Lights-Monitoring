import ast
import json
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_lwm_radiance_cross_tab_20261203.py"
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def load_module():
    spec = importlib.util.spec_from_file_location("lwm_radiance_qa_crosstab", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_lwm_radiance_crosstab_is_import_safe_and_fail_closed():
    source = SCRIPT.read_text(encoding="utf-8")
    tree = ast.parse(source)
    assert any(
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "__name__"
        for node in tree.body
    )
    assert "Refusing to overwrite LWM radiance cross-tab evidence" in source


def test_lwm_class_and_qa_cross_tab_reconciles_to_existing_population_audit():
    output = pd.read_csv(CLOSURE / "lwm_radiance_qa_crosstab_2026_12_03.csv")
    population = pd.read_csv(CLOSURE / "qa_landwater_population_29_months.csv")
    months = {month for month in output.month.unique()}
    assert len(months) == 16
    assert len(output) == 16 * 14 * 7
    assert output.groupby(["month", "adm1_pcode"]).size().eq(7).all()
    grouped = (
        output.groupby(["month", "adm1_pcode"])
        .agg(
            footprint_pixels=("class_pixels", "sum"),
            valid_pixels=("valid_radiance_pixels", "sum"),
            qa0_pixels=("qa0_valid_pixels", "sum"),
            pip_all=("pip_gt1_all_valid_count", "sum"),
            pip_qa0=("pip_gt1_qa0_count", "sum"),
        )
        .reset_index()
    )
    expected = population[population.month.isin(months)][
        [
            "month",
            "adm1_pcode",
            "footprint_pixels",
            "radiance_valid_pixels",
            "qa0_valid_radiance",
            "pip_allvalid_gt_1_0_count",
            "pip_qa0_all_gt_1_0_count",
        ]
    ].rename(columns={"footprint_pixels": "expected_footprint_pixels"})
    merged = grouped.merge(expected, on=["month", "adm1_pcode"], validate="one_to_one")
    assert len(merged) == 16 * 14
    assert (merged.footprint_pixels == merged.expected_footprint_pixels).all()
    assert (merged.valid_pixels == merged.radiance_valid_pixels).all()
    assert (merged.qa0_pixels == merged.qa0_valid_radiance).all()
    assert (merged.pip_all == merged.pip_allvalid_gt_1_0_count).all()
    assert (merged.pip_qa0 == merged.pip_qa0_all_gt_1_0_count).all()


def test_accumulator_preserves_zero_radiance_and_separates_qa_and_surface_classes():
    module = load_module()
    lwm = np.array([0, 1, 2, 5, 255, 7], dtype=np.uint8)
    qa = np.array([0, 1, 2, 0, 255, 0], dtype=np.uint8)
    radiance = np.array([0.0, 1.2, 2.0, -999.9, 0.0, np.nan], dtype=np.float32)
    result = module._accumulate(
        module._class_index(lwm), module._qa_index(qa), radiance
    )
    assert int(result["valid_count"].sum()) == 4
    assert int(result["qa_counts"].sum()) == 4
    assert int(result["class_pixels"].sum()) == 6
    assert int(result["pip_all"].sum()) == 2
    assert int(result["pip_qa0"].sum()) == 0


def test_lwm_crosstab_main_refuses_existing_outputs_before_processing(tmp_path):
    module = load_module()
    existing = tmp_path / "existing.csv"
    existing.write_text("keep", encoding="utf-8")
    module.OUTPUTS = {"csv": existing}
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.main()
    assert existing.read_text(encoding="utf-8") == "keep"


def test_lwm_crosstab_staged_writer_publishes_complete_set(tmp_path):
    module = load_module()
    module.OUT = tmp_path
    module.OUTPUTS = {
        "csv": tmp_path / "table.csv",
        "json": tmp_path / "summary.json",
        "md": tmp_path / "report.md",
    }
    frame = pd.DataFrame([{"month": "2024_01", "value": 1}])
    summary = {"governorates": 14}
    assert module.write_outputs(frame, summary, "report") == "PUBLISHED"
    assert pd.read_csv(module.OUTPUTS["csv"]).to_dict("records") == frame.to_dict(
        "records"
    )
    assert json.loads(module.OUTPUTS["json"].read_text(encoding="utf-8")) == summary
    assert module.OUTPUTS["md"].read_text(encoding="utf-8") == "report"


def test_lwm_crosstab_staged_writer_discards_set_on_second_write_failure(
    tmp_path, monkeypatch
):
    module = load_module()
    module.OUT = tmp_path
    module.OUTPUTS = {
        "csv": tmp_path / "table.csv",
        "json": tmp_path / "summary.json",
        "md": tmp_path / "report.md",
    }
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if path.name == "summary.json" and path.parent.name.endswith(".building"):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        module.write_outputs(
            pd.DataFrame([{"month": "2024_01"}]), {"governorates": 14}, "report"
        )
    assert not module.OUTPUTS["csv"].exists()
    assert not module.OUTPUTS["json"].exists()
    assert not module.OUTPUTS["md"].exists()
