from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts/audit_viirs_daily_snow_event_pixel_residual_2024_2025.py"
)
SPEC = importlib.util.spec_from_file_location("daily_snow_residual_tested", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_cloud_mask_decoder_accepts_only_strict_clear_night_flags():
    good = 2 << 4
    masks = np.array(
        [
            good,
            good | (1 << 10),
            0,
            good | (2 << 6),
            good | (1 << 8),
            good | (1 << 9),
            good | (1 << 12),
            good | (1 << 13),
            good | 1,
        ],
        dtype=np.uint16,
    )
    valid, land_water, snow = MODULE.decode_cloud_mask(masks)
    assert valid.tolist() == [
        True,
        True,
        False,
        False,
        False,
        False,
        False,
        False,
        False,
    ]
    assert land_water[:2].tolist() == [0, 0]
    assert snow[:2].tolist() == [0, 1]


def test_cloud_mask_decoder_preserves_coastal_class_for_exclusion():
    good = (2 << 4) | (5 << 1)
    valid, land_water, _ = MODULE.decode_cloud_mask(np.array([good], dtype=np.uint16))
    assert valid.tolist() == [True]
    assert land_water.tolist() == [5]


def test_utc_time_difference_does_not_wrap_across_midnight():
    matched = MODULE.utc_time_difference_minutes(np.array([23.66]), np.array([23.28]))
    separated = MODULE.utc_time_difference_minutes(np.array([23.17]), np.array([0.31]))
    assert np.isclose(matched[0], 22.8, atol=0.1)
    assert separated[0] > 1300


def test_s2_local_window_indices_convert_to_absolute_ims_cells():
    key = MODULE.absolute_ims_cell_key(10, 20, 2000, 4000, width=6144)
    assert key == 2010 * 6144 + 4020


def test_s2_cell_lookup_maps_only_exact_ims_cell_keys():
    keys = np.array([[100, 200], [300, -1]], dtype=np.int64)
    inside = np.array([[True, True], [True, False]])
    lookup = {
        100: {"joint_fraction": 0.75},
        300: {"joint_fraction": 0.25},
    }
    mapped = MODULE.map_s2_fraction(keys, inside, lookup)
    assert np.isclose(mapped[0, 0], 0.75)
    assert np.isnan(mapped[0, 1])
    assert np.isclose(mapped[1, 0], 0.25)
    assert np.isnan(mapped[1, 1])


def test_bootstrap_difference_is_deterministic():
    MODULE.BOOTSTRAP_REPS = 200
    snow = np.array([-0.5, -0.4, -0.6, -0.3])
    clear = np.array([-0.1, 0.0, 0.1, -0.2])
    first = MODULE.bootstrap_difference(snow, clear, seed=7)
    second = MODULE.bootstrap_difference(snow, clear, seed=7)
    assert first == second
    assert first["difference"] < 0
    assert first["n_snow_cells"] == 4
    assert first["n_clear_cells"] == 4


def test_daily_event_date_alignment_is_explicit():
    event_2024, event_2025, next_day = MODULE.EVENTS
    assert event_2024["viirs_product_date"] == "2024-02-09"
    assert event_2024["ims_valid_date"] == "2024-02-10"
    assert event_2025["viirs_product_date"] == "2025-02-07"
    assert event_2025["ims_valid_date"] == "2025-02-08"
    assert next_day["viirs_product_date"] == "2025-02-08"
    assert next_day["event_slice"] == "2025-02-08_late_validity_day_sensitivity"


def test_brightness_stratification_uses_shared_snpp_quantile_bins():
    MODULE.BOOTSTRAP_REPS = 100
    frame = __import__("pandas").DataFrame(
        {
            "ims_key": np.arange(10),
            "ims_class": np.array([4, 2] * 5),
            "snpp_radiance": np.linspace(0.1, 1.0, 10),
            "residual_a1": np.array([-0.5, -0.1] * 5),
        }
    )
    rows = MODULE.brightness_stratified_rows(frame, {"event_slice": "synthetic"}, 30)
    assert len(rows) == 5
    assert all(row["snow_pixels"] == 1 for row in rows)
    assert all(row["clear_pixels"] == 1 for row in rows)
    assert all(row["cell_snow_minus_clear_difference"] < 0 for row in rows)


def test_governorate_stratification_compares_within_the_same_region():
    import pandas as pd

    frame = pd.DataFrame(
        [
            {
                "product": "A1",
                "event_slice": "e",
                "time_window_minutes": 30,
                "governorate": "Rif Dimashq",
                "ims_class": 4,
                "mean_residual": -0.5,
            },
            {
                "product": "A1",
                "event_slice": "e",
                "time_window_minutes": 30,
                "governorate": "Rif Dimashq",
                "ims_class": 2,
                "mean_residual": -0.1,
            },
            {
                "product": "A1",
                "event_slice": "e",
                "time_window_minutes": 30,
                "governorate": "Quneitra",
                "ims_class": 4,
                "mean_residual": -0.3,
            },
            {
                "product": "A1",
                "event_slice": "e",
                "time_window_minutes": 30,
                "governorate": "Quneitra",
                "ims_class": 2,
                "mean_residual": 0.0,
            },
        ]
    )
    result = MODULE.governorate_stratified_summary(frame)
    assert set(result["governorate"]) == {"Rif Dimashq", "Quneitra"}
    assert (result["snow_minus_clear_cell_difference"] < 0).all()


def test_scientific_decision_note_does_not_promote_unadjusted_association():
    import json
    import pandas as pd

    event_specs = [
        ("2024-02-09_pre_IMS_validity_midnight", 60),
        ("2025-02-08_pre_IMS_validity_midnight", 30),
        ("2025-02-08_late_validity_day_sensitivity", 30),
    ]
    a1_rows = []
    a2_rows = []
    brightness_rows = []
    for event, window in event_specs:
        for group, n_cells in [("IMS_snow_ice", 20), ("IMS_land_no_snow", 100)]:
            a1_rows.append(
                {
                    "event_slice": event,
                    "product": "A1",
                    "group": group,
                    "time_window_minutes": window,
                    "cell_bootstrap_snow_minus_clear": -0.15,
                    "cell_bootstrap_ci95_low": -0.2,
                    "cell_bootstrap_ci95_high": -0.1,
                    "n_cells": n_cells,
                    "n_pixels": n_cells * 10,
                    "median_abs_platform_time_difference_minutes": 25.0,
                    "a1_snow_ice_rate_noaa20": 0.4 if group == "IMS_snow_ice" else 0.01,
                    "a1_snow_ice_rate_snpp": 0.4 if group == "IMS_snow_ice" else 0.01,
                }
            )
        a2_rows.extend(
            [
                {
                    "event_slice": event,
                    "product": "A2",
                    "group": "IMS_snow_ice",
                    "cell_mean_residual_noaa20_minus_snpp": -0.2,
                },
                {
                    "event_slice": event,
                    "product": "A2",
                    "group": "IMS_land_no_snow",
                    "cell_mean_residual_noaa20_minus_snpp": -0.1,
                },
            ]
        )
        for i in range(5):
            diff = -0.05 if event.endswith("sensitivity") and i == 4 else 0.05
            brightness_rows.append(
                {
                    "event_slice": event,
                    "time_window_minutes": window,
                    "cell_snow_minus_clear_difference": diff,
                    "cell_difference_ci95_low": diff - 0.02,
                    "cell_difference_ci95_high": diff + 0.02,
                }
            )
    gov = pd.DataFrame(
        columns=[
            "event_slice",
            "time_window_minutes",
            "governorate",
            "snow_cells",
            "clear_land_cells",
            "snow_cell_mean_residual",
            "clear_cell_mean_residual",
            "snow_minus_clear_cell_difference",
        ]
    )
    findings = MODULE.derive_scientific_findings(
        pd.DataFrame(a1_rows), pd.DataFrame(brightness_rows), pd.DataFrame(a2_rows), gov
    )
    assert findings["overall_decision"] == "DO_NOT_APPLY_SNOW_CORRECTION"
    assert (
        findings["event_results"][event_specs[0][0]]["brightness_control"][
            "positive_snow_minus_clear_bins"
        ]
        == 5
    )
    assert "not established" in findings["interpretation"]
    json.dumps(findings)
    assert "Do not apply a snow correction" in MODULE.render_scientific_note(findings)


def test_import_does_not_execute_audit_or_create_directories(monkeypatch):
    def fail_mkdir(*args, **kwargs):
        raise AssertionError("module import must not create evidence directories")

    monkeypatch.setattr(Path, "mkdir", fail_mkdir)
    spec = importlib.util.spec_from_file_location(
        "daily_snow_residual_import_safe", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    assert callable(module.run)
