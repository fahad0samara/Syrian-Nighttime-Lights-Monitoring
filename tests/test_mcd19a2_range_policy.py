from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "audit_mcd19a2_pilot.py"
SPEC = importlib.util.spec_from_file_location("mcd19a2_pilot_range_policy", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_per_granule_valid_range_is_required_and_returned():
    assert MODULE.required_valid_range(
        {"valid_range": np.array([-100, 6000])}, "AOD"
    ) == [-100, 6000]


def test_missing_or_malformed_per_granule_range_fails_closed():
    with pytest.raises(ValueError, match="Missing or invalid"):
        MODULE.required_valid_range({}, "AOD")
    with pytest.raises(ValueError, match="Invalid per-granule"):
        MODULE.required_valid_range({"valid_range": [6000, -100]}, "AOD")


def test_primary_mask_uses_file_range_and_guide_only_sensitivity_is_separate():
    values = np.array([4000, 6500, 8000, 8001, -101, -100])
    file_mask = MODULE.range_valid_mask(values, [-100, 6000], -28672)
    guide_mask = MODULE.range_valid_mask(values, [-100, 8000], -28672)
    assert file_mask.tolist() == [True, False, False, False, False, True]
    assert guide_mask.tolist() == [True, True, True, False, False, True]
    assert int((guide_mask & ~file_mask).sum()) == 2


def test_v4_pilot_uses_per_granule_range_and_retains_guide_sensitivity():
    import json

    base = SCRIPT.parents[1] / "data" / "readiness" / "project_closure_2026_11"
    summary = json.loads(
        (base / "mcd19a2_pilot_2024_08_13_syria_summary_v4.json").read_text(
            encoding="utf-8"
        )
    )
    assert summary["aod_valid_range_policy"].startswith(
        "Primary screening honors the per-granule"
    )
    assert summary["syria_strict_clear_land_best_records"] == 414899
    assert summary["syria_strict_range_policy_difference_records"] == 0
    assert (
        summary["syria_dust_model_best_records"]
        == summary["syria_dust_model_guide_range_records"]
        == 6
    )
    assert all(
        g["aod047_valid_range_file_attribute"] == [-100, 6000]
        for g in summary["granules"]
    )


def test_v3_v4_shared_output_values_are_identical():
    import csv

    base = SCRIPT.parents[1] / "data" / "readiness" / "project_closure_2026_11"
    for stem in (
        "mcd19a2_pilot_2024_08_13_syria_governorates",
        "mcd19a2_pilot_2024_08_13_syria_orbit_governorates",
    ):
        with (base / f"{stem}_v3.csv").open(encoding="utf-8-sig", newline="") as stream:
            old = list(csv.DictReader(stream))
        with (base / f"{stem}_v4.csv").open(encoding="utf-8-sig", newline="") as stream:
            new = list(csv.DictReader(stream))
        assert len(old) == len(new)
        common = set(old[0]) & set(new[0])
        assert all(a[k] == b[k] for a, b in zip(old, new) for k in common)
