"""Regression checks for the local SNPP Issue 871 / Collection 2 decision."""

from __future__ import annotations

import csv
import hashlib
from collections import Counter

import h5py
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data/raw/new_study_2026").is_dir()
    or not (Path(__file__).resolve().parents[1] / "outputs/new_study_2026").is_dir(),
    reason="Private October 2026 evidence is excluded from public source clones.",
)


ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
AUDIT = CLOSURE / "snpp_issue871_daily_lut_full_crosswalk_2026_12_07"


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def test_issue871_sdr_cohorts_have_correct_family_level_lut_versions() -> None:
    rows = _rows(AUDIT / "dnb_sdr_lut_crosswalk.csv")
    assert len(rows) == 210
    assert len({row["sdr_granule"] for row in rows}) == 210
    combinations = Counter(tuple(row["lut_versions"].split(";")) for row in rows)
    mixed = (
        "v3.1.0.35_20240809",
        "v3.1.0.35_20240809",
        "v3.1.0.37_20240709",
        "v3.1.0.37_20240709",
        "v3.1.0.35_20240809",
    )
    uniform = ("v3.1.0.36_20240913",) * 5
    assert combinations == {mixed: 146, uniform: 64}
    assert {
        row["date"] for row in rows if tuple(row["lut_versions"].split(";")) == mixed
    } == {row["date"] for row in rows if row["date"] <= "2024-09-12"}
    assert {
        row["date"] for row in rows if tuple(row["lut_versions"].split(";")) == uniform
    } == {row["date"] for row in rows if row["date"] >= "2024-09-13"}


def test_all_210_sdr_das_snapshots_match_recorded_sha256() -> None:
    rows = _rows(AUDIT / "dnb_sdr_lut_crosswalk.csv")
    for row in rows:
        snapshot = AUDIT / row["snapshot"]
        assert snapshot.is_file()
        assert hashlib.sha256(snapshot.read_bytes()).hexdigest() == row["das_sha256"]


def test_local_monthly_a3_products_are_collection2_with_daily_inputs() -> None:
    cases = {
        "2024214": {"h21v05": (31, 31, 19), "h22v05": (31, 31, 19)},
        "2024245": {"h21v05": (29, 28, 27), "h22v05": (29, 28, 27)},
    }
    a1_rows = _rows(AUDIT / "daily_a1_inputpointer_crosswalk.csv")
    a1_names = {row["a1_granule"] for row in a1_rows}
    for doy, tiles in cases.items():
        for tile, expected in tiles.items():
            matches = list(
                (ROOT / "data/raw/rasters").glob(f"VNP46A3.A{doy}.{tile}.002.*.h5")
            )
            assert len(matches) == 1
            with h5py.File(matches[0], "r") as product:
                assert product.attrs["VersionID"].decode() == "002"
                assert product.attrs["PGE_Name"].decode() == "PGE556"
                assert product.attrs["PGEVersion"].decode() == "2.0.5"
                assert product.attrs["AlgorithmVersion"].decode() == "NPP_PR46A3 2.0.0"
                pointer = product.attrs["InputPointer"].decode()
            names = pointer.split(",")
            a1 = [name for name in names if name.startswith("VNP46A1.")]
            a2 = [name for name in names if name.startswith("VNP46A2.")]
            assert (len(a1), len(a2), sum(name in a1_names for name in a1)) == expected
