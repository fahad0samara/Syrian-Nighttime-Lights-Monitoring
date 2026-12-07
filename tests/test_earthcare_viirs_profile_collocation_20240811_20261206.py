import numpy as np

from scripts.audit_earthcare_viirs_profile_collocation_20240811_20261206 import (
    dust_bin_mask,
    summarize_quality,
    utc_from_seconds_since_2000,
)


def test_aer_classification_code_one_is_dust_with_height_filter():
    classes = np.array([[1, 1, 2, 1, 1]])
    heights = np.array([[100.0, 20001.0, 100.0, -1.0, np.nan]])
    assert dust_bin_mask(classes, heights).tolist() == [
        [True, False, False, False, False]
    ]


def test_quality_summary_is_stable_and_string_keyed():
    assert summarize_quality(np.array([0, 0, 1, 4, 1])) == {"0": 2, "1": 2, "4": 1}


def test_utc_conversion_uses_2000_epoch_and_z_suffix():
    assert utc_from_seconds_since_2000(0) == "2000-01-01T00:00:00Z"
