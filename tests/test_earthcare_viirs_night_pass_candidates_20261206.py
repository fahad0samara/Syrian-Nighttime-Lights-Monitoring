from scripts.audit_earthcare_viirs_night_pass_candidates_20261206 import (
    is_night_pass,
)


def test_night_pass_utc_window_includes_evening_and_early_morning():
    assert is_night_pass("2024-08-11T22:56:22.000Z")
    assert is_night_pass("2024-08-12T03:15:00.000Z")


def test_night_pass_utc_window_excludes_daytime():
    assert not is_night_pass("2024-08-11T11:30:24.000Z")
    assert not is_night_pass("2024-08-11T17:59:59.000Z")
