import datetime as dt
import numpy as np

from scripts.audit_earthcare_viirs_profile_pixel_collocation_20240923_20261206 import (
    decode_cloud_mask,
    utc_from_seconds_since_2000,
    viirs_time_from_decimal_hours,
)


def test_utc_time_decimal_hours_uses_2024_09_23_acquisition_date():
    value = viirs_time_from_decimal_hours(23.5, dt.date(2024, 9, 23))
    assert value.isoformat() == "2024-09-23T23:30:00+00:00"


def test_utc_time_decimal_hours_keeps_midnight_on_acquisition_date():
    value = viirs_time_from_decimal_hours(0.0007, dt.date(2024, 9, 23))
    assert value.date() == dt.date(2024, 9, 23)
    assert value.hour == 0


def test_cloud_mask_decoder_extracts_medium_quality_and_clear_confidence():
    raw = np.array([(2 << 4) | (0 << 6)])
    decoded = decode_cloud_mask(raw)
    assert decoded["cloud_mask_quality"].tolist() == [2]
    assert decoded["cloud_confidence"].tolist() == [0]


def test_earthcare_epoch_conversion_is_timezone_aware():
    assert utc_from_seconds_since_2000(0).isoformat() == "2000-01-01T00:00:00+00:00"
