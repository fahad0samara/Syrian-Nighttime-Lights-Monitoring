import numpy as np
import pytest

from scripts.build_qa_lwm_indicator_sensitivity_29_months import (
    _assert_partition,
    _metric,
    _pct,
    group_masks,
    qa_masks,
)


def test_land_water_coastal_unknown_classes_are_separate():
    lwm = np.array([0, 1, 2, 3, 5, 255, 7], dtype=np.uint8)
    groups = group_masks(lwm)
    assert groups["land"].tolist() == [True, True, False, False, False, False, False]
    assert groups["water"].tolist() == [False, False, True, True, False, False, False]
    assert groups["coastal"].tolist() == [
        False,
        False,
        False,
        False,
        True,
        False,
        False,
    ]
    assert groups["unknown"].tolist() == [False, False, False, False, False, True, True]


def test_qa_codes_remain_separate_and_other_is_preserved():
    qa = np.array([0, 1, 2, 255, 3], dtype=np.uint8)
    masks = qa_masks(qa)
    assert [
        int(masks[k].sum()) for k in ("qa0", "qa1", "qa2", "qa255", "qa_other")
    ] == [1, 1, 1, 1, 1]


def test_metric_retains_zero_excludes_negative_and_uses_strict_gt_one():
    rad = np.array([0.0, 1.0, 1.01, -999.9, np.nan], dtype=np.float32)
    result = _metric(rad, np.ones(5, dtype=bool))
    assert result["footprint_pixels"] == 5
    assert result["valid_radiance_pixels"] == 3
    assert result["radiance_sum_float64"] == pytest.approx(2.01)
    assert result["pip_gt1_count"] == 1


def test_partition_reconciles_every_indicator_field():
    parts = [
        {
            "footprint_pixels": 2,
            "valid_radiance_pixels": 1,
            "radiance_sum_float64": 3.0,
            "pip_gt1_count": 1,
        },
        {
            "footprint_pixels": 3,
            "valid_radiance_pixels": 2,
            "radiance_sum_float64": 4.0,
            "pip_gt1_count": 0,
        },
    ]
    total = {
        "footprint_pixels": 5,
        "valid_radiance_pixels": 3,
        "radiance_sum_float64": 7.0,
        "pip_gt1_count": 1,
    }
    _assert_partition(parts, total, "test")
    parts[0]["pip_gt1_count"] = 0
    with pytest.raises(AssertionError, match="pip_gt1_count"):
        _assert_partition(parts, total, "test")


def test_percentages_return_none_for_zero_denominator():
    assert _pct(0, 0) is None
    assert _pct(1, 4) == 25.0
