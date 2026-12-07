import ast
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_fixed_grid_spatial_cluster_tail_review_20261203.py"
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "fixed_grid_cluster_tail_review", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_cluster_tail_review_is_import_safe_and_fail_closed():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    assert any(
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "__name__"
        for node in tree.body
    )
    assert "Refusing to overwrite spatial cluster/tail evidence" in SCRIPT.read_text(
        encoding="utf-8"
    )


def test_eight_neighbour_components_separate_signs_and_connect_diagonals():
    module = load_module()
    cells = {
        (0, 0): 1.0,
        (0, 1): 2.0,
        (1, 1): 3.0,
        (3, 3): 4.0,
        (5, 5): -1.0,
        (6, 6): -2.0,
    }
    positive = module.connected_components(cells, 1)
    negative = module.connected_components(cells, -1)
    assert sorted(map(len, positive), reverse=True) == [3, 1]
    assert [len(component) for component in negative] == [2]


def test_radiance_tail_metrics_use_strict_thresholds_and_qa_separately():
    module = load_module()
    values = np.array([0.0, 100.0, 500.0, 1000.0, 2000.0])
    quality = np.array([0, 0, 1, 0, 2], dtype=np.uint8)
    num = np.array([1, 2, 3, 4, 5], dtype=np.uint8)
    std = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
    result = module._distribution(values, quality, num, std)
    assert result["valid_pixels"] == 5
    assert result["pixels_gt_100"] == 3
    assert result["pixels_gt_500"] == 2
    assert result["pixels_gt_1000"] == 1
    assert result["high_tail_qa0_pixels_gt_1000"] == 0
    assert result["qa0_pixels"] == 3
    assert result["high_tail_num_median"] == 5.0
    assert result["high_tail_std_median"] == 4.0
    assert result["radiance_sum_share_from_pixels_gt_100_pct"] == pytest.approx(
        3500 / 3600 * 100
    )


def test_fixed_grid_cluster_and_tail_outputs_reconcile_to_input_grid():
    import json
    import pandas as pd

    csv = pd.read_csv(CLOSURE / "fixed_grid_spatial_cluster_tail_review_2026_12_03.csv")
    summary = json.loads(
        (CLOSURE / "fixed_grid_spatial_cluster_tail_review_2026_12_03.json").read_text(
            encoding="utf-8"
        )
    )
    assert len(csv) == 16
    assert len(summary["grid_sign_clusters"]) == 32
    assert summary["recurring_high_tail_cell"]["cell_id"] == "+073_+084"
    assert (
        len(
            summary["recurring_high_tail_cell"][
                "top_positive_mean_delta_cell_each_month"
            ]
        )
        == 8
    )
    assert {
        item["grid_id"]
        for item in summary["recurring_high_tail_cell"][
            "top_positive_mean_delta_cell_each_month"
        ]
    } == {"+073_+084"}
    event = csv[csv.side == "event"]
    reference = csv[csv.side == "reference"]
    assert event.pixels_gt_1000.min() >= 3
    assert event.pixels_gt_1000.max() <= 12
    assert reference.pixels_gt_1000.max() == 0
    assert summary["recurring_high_tail_cell"]["peak_pixel_governorate_pcodes"] == [
        "SY08"
    ]


def test_cluster_tail_main_refuses_existing_outputs(tmp_path):
    module = load_module()
    existing = tmp_path / "existing.csv"
    existing.write_text("keep", encoding="utf-8")
    module.OUTPUTS = {"csv": existing}
    with pytest.raises(
        FileExistsError, match="Refusing to overwrite spatial cluster/tail evidence"
    ):
        module.main()
    assert existing.read_text(encoding="utf-8") == "keep"


def test_cluster_tail_staged_writer_publishes_complete_set(tmp_path):
    module = load_module()
    module.OUT = tmp_path
    module.OUTPUTS = {
        "csv": tmp_path / "table.csv",
        "json": tmp_path / "summary.json",
        "md": tmp_path / "report.md",
    }
    frame = __import__("pandas").DataFrame(
        [{"event_month": "2024_01", "side": "event"}]
    )
    summary = {"grid_sign_clusters": []}
    assert module.write_outputs(frame, summary, "report") == "PUBLISHED"
    assert json.loads(module.OUTPUTS["json"].read_text(encoding="utf-8")) == summary
    assert module.OUTPUTS["md"].read_text(encoding="utf-8") == "report"


def test_cluster_tail_staged_writer_discards_set_on_second_write_failure(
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
    frame = __import__("pandas").DataFrame([{"event_month": "2024_01"}])
    with pytest.raises(OSError, match="simulated JSON write failure"):
        module.write_outputs(frame, {"grid_sign_clusters": []}, "report")
    assert not module.OUTPUTS["csv"].exists()
    assert not module.OUTPUTS["json"].exists()
    assert not module.OUTPUTS["md"].exists()
