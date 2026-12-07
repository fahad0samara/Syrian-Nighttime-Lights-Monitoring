import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_fixed_grid_paired_pixel_sensitivity_20261203.py"


def load_module():
    spec = importlib.util.spec_from_file_location("fixed_grid_paired_pixel", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_month_parser_and_tile_grid_keys():
    module = load_module()
    assert (
        module.month_from_name("VNP46A3.A2024061.h21v05.002.2025119194608.h5")
        == "2024_03"
    )
    lat, lon, key = module.grid_keys("h21v05")
    assert lat.shape == (2400,)
    assert lon.shape == (2400,)
    assert key.shape == (2400, 2400)
    assert lat[0] < 40.0 and lat[-1] > 30.0
    assert lon[0] > 30.0 and lon[-1] < 40.0


def test_paired_grid_accumulator_uses_exact_common_pixel_support():
    module = load_module()
    key = np.array([[64060, 64060, 64060, 64060], [64061, 64061, 64061, 64061]])
    footprint = np.ones((2, 4), dtype=bool)
    event_rad = np.array([[1.0, 2.0, 3.0, -999.9], [4.0, 5.0, 6.0, 7.0]])
    ref_rad = np.array([[2.0, 2.0, 4.0, 8.0], [4.0, -999.9, 7.0, 8.0]])
    event_qa = np.array([[0, 0, 1, 0], [0, 1, 0, 1]], dtype=np.uint8)
    ref_qa = np.array([[0, 1, 0, 0], [0, 0, 0, 0]], dtype=np.uint8)
    lwm = np.zeros((2, 4), dtype=np.uint8)

    result = module._cell_accumulate(
        key, footprint, event_rad, event_qa, ref_rad, ref_qa, lwm, lwm
    )

    first = result[64060]
    assert first["land_footprint_pixels"] == 4
    assert first["event_valid_pixels"] == 3
    assert first["reference_valid_pixels"] == 4
    assert first["common_valid_pixels"] == 3
    assert first["common_qa0_pixels"] == 1
    assert first["event_common_mean"] == pytest.approx(2.0)
    assert first["reference_common_mean"] == pytest.approx(8.0 / 3.0)
    assert first["event_qa0_common_mean"] == pytest.approx(1.0)
    assert first["reference_qa0_common_mean"] == pytest.approx(2.0)

    second = result[64061]
    assert second["common_valid_pixels"] == 3
    assert second["common_qa0_pixels"] == 2
    assert second["event_common_mean"] == pytest.approx(17.0 / 3.0)
    assert second["reference_common_mean"] == pytest.approx(19.0 / 3.0)


def test_paired_grid_excludes_water_coastal_and_unknown_classes():
    module = load_module()
    key = np.array([[64060, 64060, 64060, 64060]])
    footprint = np.ones((1, 4), dtype=bool)
    rad = np.array([[2.0, 2.0, 2.0, 2.0]])
    qa = np.zeros((1, 4), dtype=np.uint8)
    event_lwm = np.array([[0, 2, 5, 255]], dtype=np.uint8)
    ref_lwm = np.array([[0, 2, 5, 255]], dtype=np.uint8)
    result = module._cell_accumulate(
        key, footprint, rad, qa, rad, qa, event_lwm, ref_lwm
    )
    assert result[64060]["land_footprint_pixels"] == 1
    assert result[64060]["common_valid_pixels"] == 1


def test_fixed_grid_audit_refuses_to_overwrite_outputs(tmp_path):
    module = load_module()
    existing = tmp_path / "existing.csv"
    existing.write_text("keep", encoding="utf-8")
    module.OUTPUTS = {"csv": existing}
    with pytest.raises(
        FileExistsError, match="Refusing to overwrite fixed-grid evidence"
    ):
        module.main()
    assert existing.read_text(encoding="utf-8") == "keep"


def test_paired_grid_reports_year_specific_and_common_land_masks():
    module = load_module()
    key = np.array([[64060, 64060, 64060, 64060]])
    footprint = np.ones((1, 4), dtype=bool)
    radiance = np.array([[2.0, 3.0, 4.0, 5.0]])
    qa = np.zeros((1, 4), dtype=np.uint8)
    event_lwm = np.array([[0, 0, 2, 5]], dtype=np.uint8)
    reference_lwm = np.array([[0, 2, 2, 1]], dtype=np.uint8)

    result = module._cell_accumulate(
        key, footprint, radiance, qa, radiance, qa, event_lwm, reference_lwm
    )[64060]

    assert result["event_land_footprint_pixels"] == 2
    assert result["reference_land_footprint_pixels"] == 2
    assert result["land_footprint_pixels"] == 1
    assert result["event_land_only_pixels"] == 1
    assert result["reference_land_only_pixels"] == 1
    assert result["land_subclass_0_1_changes"] == 0
    assert result["land_to_water_pixels"] == 1
    assert result["coastal_to_land_pixels"] == 1
    assert result["lwm_changed_pixels"] == 2
    assert result["common_valid_pixels"] == 1


def test_fixed_grid_totals_reconcile_to_governorate_cross_tab():
    import pandas as pd

    closure = ROOT / "data" / "readiness" / "project_closure_2026_11"
    grid = pd.read_csv(closure / "fixed_grid_paired_pixel_sensitivity_2026_12_03.csv")
    cross = pd.read_csv(closure / "lwm_radiance_qa_crosstab_2026_12_03.csv")
    assert set(grid.layer.unique()) == {"snow_free", "snow_covered"}
    assert grid.groupby(["event_month", "layer"]).size().between(100, 110).all()
    assert not grid.duplicated(["event_month", "layer", "grid_id"]).any()
    checks = 0
    for month in sorted(grid.event_month.unique()):
        group = grid[(grid.event_month == month) & (grid.layer == "snow_free")]
        reference_month = group.reference_month.iloc[0]
        for side, expected_month, prefix in [
            ("event", month, "event"),
            ("reference", reference_month, "reference"),
        ]:
            expected = (
                cross[(cross.month == expected_month) & (cross.lwm_group == "land")]
                .groupby("adm1_pcode", as_index=False)[
                    ["class_pixels", "valid_radiance_pixels", "qa0_valid_pixels"]
                ]
                .sum()
            )
            assert len(expected) == 14
            actual_fields = {
                f"{prefix}_land_footprint_pixels": "class_pixels",
                f"{prefix}_land_valid_pixels": "valid_radiance_pixels",
                f"{prefix}_land_qa0_pixels": "qa0_valid_pixels",
            }
            for actual_field, expected_field in actual_fields.items():
                assert int(group[actual_field].sum()) == int(
                    expected[expected_field].sum()
                )
                checks += 1
    assert checks == 8 * 2 * 3


def test_paired_pixel_staged_writer_publishes_complete_set(tmp_path):
    module = load_module()
    module.OUT = tmp_path
    module.OUTPUTS = {
        "csv": tmp_path / "rows.csv",
        "json": tmp_path / "summary.json",
        "md": tmp_path / "report.md",
    }
    frame = pd.DataFrame([{"event_month": "2024_01", "grid_id": "x"}])
    summary = {"governorates": 14}
    assert module.write_outputs(frame, summary, "report") == "PUBLISHED"
    assert pd.read_csv(module.OUTPUTS["csv"]).to_dict("records") == frame.to_dict(
        "records"
    )
    assert json.loads(module.OUTPUTS["json"].read_text(encoding="utf-8")) == summary
    assert module.OUTPUTS["md"].read_text(encoding="utf-8") == "report"


def test_paired_pixel_staged_writer_discards_set_on_second_write_failure(
    tmp_path, monkeypatch
):
    module = load_module()
    module.OUT = tmp_path
    module.OUTPUTS = {
        "csv": tmp_path / "rows.csv",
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
            pd.DataFrame([{"grid_id": "x"}]), {"governorates": 14}, "report"
        )
    assert not module.OUTPUTS["csv"].exists()
    assert not module.OUTPUTS["json"].exists()
    assert not module.OUTPUTS["md"].exists()
