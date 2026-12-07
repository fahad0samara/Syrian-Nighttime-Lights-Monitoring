import importlib.util
from pathlib import Path

import pandas as pd
import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts/audit_aod_viirs_association_reanalysis_2026_12_06.py"
)
SPEC = importlib.util.spec_from_file_location(
    "aod_viirs_association_reanalysis", SCRIPT
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_existing_evidence_directory_blocks_before_source_read(monkeypatch):
    if not MODULE.OUTPUT.is_dir():
        pytest.skip(
            "local evidence output directory is not published in the source clone"
        )

    def fail_if_source_read(*args, **kwargs):
        raise AssertionError(
            "source read must not start when the evidence directory already exists"
        )

    monkeypatch.setattr(MODULE.pd, "read_csv", fail_if_source_read)
    try:
        MODULE.run()
    except FileExistsError:
        pass
    else:
        raise AssertionError("existing evidence directory must block rerun")


def test_full_and_restricted_temporal_coverage_are_explicit():
    if not MODULE.SOURCE.is_file():
        pytest.skip("local source CSV is not published in the source clone")
    source = pd.read_csv(MODULE.SOURCE, dtype={"month": str, "adm1_pcode": str})
    result = MODULE.build_results(source)
    assert len(result) == 60
    full = result[
        (result.aod_field == "mean_aod055_strict")
        & (result.viirs_field == "mean_radiance")
    ].iloc[0]
    positive = result[
        (result.aod_field == "mean_aod055_strict")
        & (result.viirs_field == "positive_radiance_share")
    ].iloc[0]
    zero = result[
        (result.aod_field == "mean_aod055_strict")
        & (result.viirs_field == "zero_radiance_pct")
    ].iloc[0]
    q0 = result[
        (result.aod_field == "mean_aod055_strict")
        & (result.viirs_field == "q0_pct_valid_rad")
    ].iloc[0]
    pip = result[
        (result.aod_field == "mean_aod055_strict")
        & (result.viirs_field == "pip_lit_gt1_pct")
    ].iloc[0]
    assert (full.n_pairs, full.month_count, full.temporal_scope) == (
        406,
        29,
        "FULL_29_MONTHS",
    )
    assert (
        positive.n_pairs,
        positive.month_count,
        positive.first_month,
        positive.last_month,
    ) == (322, 23, "2023-07", "2025-05")
    assert (zero.n_pairs, zero.month_count, zero.first_month, zero.last_month) == (
        308,
        22,
        "2023-08",
        "2025-05",
    )
    assert (q0.n_pairs, q0.month_count) == (98, 7)
    assert (pip.n_pairs, pip.month_count) == (28, 2)
    assert (
        positive.temporal_scope
        == zero.temporal_scope
        == q0.temporal_scope
        == pip.temporal_scope
        == "RESTRICTED_TEMPORAL_COVERAGE"
    )


def test_two_way_rank_residualization_is_finite_for_full_period():
    if not MODULE.SOURCE.is_file():
        pytest.skip("local source CSV is not published in the source clone")
    source = pd.read_csv(MODULE.SOURCE, dtype={"month": str, "adm1_pcode": str})
    value = MODULE.two_way_residualized_rank_spearman(
        source, "mean_aod055_strict", "mean_radiance"
    )
    assert abs(value - 0.047) < 0.005
