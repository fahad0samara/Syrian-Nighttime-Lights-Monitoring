import pytest

from scripts.build_pip_threshold_sensitivity import valid_coverage_pct


def test_valid_coverage_is_pixel_count_ratio():
    assert valid_coverage_pct(90, 100) == 90.0


def test_valid_coverage_rejects_more_valid_pixels_than_mask():
    with pytest.raises(ValueError):
        valid_coverage_pct(101, 100)


def test_valid_coverage_rejects_empty_mask():
    with pytest.raises(ValueError):
        valid_coverage_pct(0, 0)


def test_valid_coverage_is_not_rounded_to_integer_percent():
    assert valid_coverage_pct(2, 3) == 66.666667
