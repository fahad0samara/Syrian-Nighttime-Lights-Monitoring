import importlib.util
from pathlib import Path

import numpy as np
from affine import Affine

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts/audit_noaa20_snpp_ims_spatial_snow_residual_20261206.py"
)
SPEC = importlib.util.spec_from_file_location("ims_snow_audit", SCRIPT)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def test_ims_valid_date_adds_one_day_across_year_boundary():
    assert AUDIT.ims_valid_date("2023-12-31").isoformat() == "2024-01-01"


def test_ims_class_semantics_keep_only_land_and_snow_land():
    values = np.array([0, 1, 2, 3, 4, 255], dtype=np.uint8)
    valid, snow = AUDIT.ims_land_snow_masks(values)
    assert valid.tolist() == [False, False, True, False, True, False]
    assert snow.tolist() == [False, False, False, False, True, False]


def test_projected_to_ims_indices_uses_north_up_four_km_grid():
    transform = Affine(4000, 0, -12288000, 0, -4000, 12288000)
    rows, cols, inside = AUDIT.projected_to_ims_indices(
        np.array([-12288000, -12284000, -12288000, -12300000]),
        np.array([12288000, 12288000, 12284000, 12288000]),
        transform,
        6144,
        6144,
    )
    assert rows.tolist() == [0, 0, 1, 0]
    assert cols.tolist() == [0, 1, 0, -3]
    assert inside.tolist() == [True, True, True, False]


def test_mod10_classification_requires_minimum_valid_pixels():
    fraction = np.array([0.0, 0.2, 0.5, 0.8], dtype=np.float32)
    valid_pixels = np.array([8, 7, 10, 20])
    valid, snow = AUDIT.mod10_snow_class(fraction, valid_pixels, 0.5, 8)
    assert valid.tolist() == [True, False, True, True]
    assert snow.tolist() == [False, False, True, True]


def test_mod10_classification_excludes_nan_fraction():
    valid, snow = AUDIT.mod10_snow_class(
        np.array([np.nan, 0.9]), np.array([20, 20]), 0.5, 8
    )
    assert valid.tolist() == [False, True]
    assert snow.tolist() == [False, True]


def test_confusion_metrics_computes_balanced_statistics():
    actual = np.array([True, True, False, False])
    predicted = np.array([True, False, True, False])
    result = AUDIT.confusion_metrics(actual, predicted, np.ones(4, dtype=bool))
    assert (result["tp"], result["fp"], result["tn"], result["fn"]) == (1, 1, 1, 1)
    assert result["accuracy"] == 0.5
    assert result["balanced_accuracy"] == 0.5
    assert result["cohen_kappa"] == 0.0


def test_confusion_metrics_respects_land_only_valid_mask():
    actual = np.array([True, True, False, False])
    predicted = np.array([True, False, True, False])
    valid = np.array([True, False, True, False])
    result = AUDIT.confusion_metrics(actual, predicted, valid)
    assert result["n_cell_days"] == 2
    assert (result["tp"], result["fp"], result["tn"], result["fn"]) == (1, 1, 0, 0)


def test_confusion_from_counts_matches_vectorized_metrics():
    actual = np.array([True, True, False, False, True])
    predicted = np.array([True, False, False, True, True])
    expected = AUDIT.confusion_metrics(actual, predicted, np.ones(5, dtype=bool))
    counts = {key: expected[key] for key in ("tp", "fp", "tn", "fn")}
    actual_counts = AUDIT.confusion_from_counts(counts)
    for key in (
        "n_cell_days",
        "accuracy",
        "sensitivity",
        "specificity",
        "balanced_accuracy",
        "cohen_kappa",
    ):
        assert actual_counts[key] == expected[key]


def test_main_refuses_existing_evidence_directory_before_reading_sources(
    tmp_path, monkeypatch
):
    existing = tmp_path / "existing_evidence"
    existing.mkdir()
    monkeypatch.setattr(AUDIT, "OUT", existing)
    monkeypatch.setattr(AUDIT.BASE, "PAIR_DIR", tmp_path / "missing_inputs")
    try:
        AUDIT.main()
    except FileExistsError as exc:
        assert str(existing) in str(exc)
    else:
        raise AssertionError("Expected existing evidence directory to be protected")
