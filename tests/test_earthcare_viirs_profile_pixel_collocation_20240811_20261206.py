import numpy as np

from scripts.audit_earthcare_viirs_profile_pixel_collocation_20240811_20261206 import (
    decode_cloud_mask,
    utc_from_seconds_since_2000,
)


def test_cloud_mask_decoding_uses_documented_bit_positions():
    # Night=0, land/no-desert=001, medium cloud quality=10,
    # confident clear=00, shadow=0, cirrus=0, snow=0.
    raw = np.array([0 | (1 << 1) | (2 << 4)])
    decoded = decode_cloud_mask(raw)
    assert decoded["day_night"].tolist() == [0]
    assert decoded["land_water"].tolist() == [1]
    assert decoded["cloud_mask_quality"].tolist() == [2]
    assert decoded["cloud_confidence"].tolist() == [0]
    assert decoded["snow_ice"].tolist() == [0]


def test_cloud_mask_decoding_detects_snow_and_cloud():
    raw = np.array([(1 << 7) | (1 << 10) | (1 << 9) | (1 << 8)])
    decoded = decode_cloud_mask(raw)
    assert decoded["cloud_confidence"].tolist() == [2]
    assert decoded["shadow"].tolist() == [1]
    assert decoded["cirrus"].tolist() == [1]
    assert decoded["snow_ice"].tolist() == [1]


def test_earthcare_time_epoch_is_utc_aware():
    assert utc_from_seconds_since_2000(0).isoformat() == "2000-01-01T00:00:00+00:00"
