import hashlib
import json
import re
from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = (
    ROOT / "data/processed/release_candidate_2026_12/phase4do_current_script_review"
)
PRODUCTION = ROOT / "data/processed"
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/phase4do_current_script_review_2026_12_03_run"
)


def parse_manifest(path):
    content = path.read_text(encoding="utf-8-sig")
    return {
        Path(name.replace("\\", "/")).name: (int(size), digest)
        for name, size, digest in re.findall(
            r"File: (.+?)\n\s+Size: (\d+) bytes\n\s+SHA-256: ([0-9a-f]{64})", content
        )
    }


def test_current_run_mirrors_and_all_manifest_hashes_are_valid():
    manifests = []
    for subdir in ("spatial_pilot/2025_04", "viirs/2025_04"):
        folder = CANDIDATE / subdir
        entries = parse_manifest(folder / "phase_4do_sha256_manifest.txt")
        assert len(entries) == 11
        for name, (size, digest) in entries.items():
            path = folder / name
            assert path.is_file() and path.stat().st_size == size
            assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
        manifests.append(entries)
    assert manifests[0] == manifests[1]


def test_current_run_core_csv_values_match_protected_production():
    for name in (
        "governorate_land_water_2025_04.csv",
        "governorate_metrics_2025_04.csv",
        "governorate_quality_2025_04.csv",
        "national_metrics_2025_04.csv",
        "national_quality_2025_04.csv",
        "tracking_pixels_2025_04.csv",
    ):
        candidate = pd.read_csv(CANDIDATE / "spatial_pilot/2025_04" / name)
        production = pd.read_csv(PRODUCTION / "spatial_pilot/2025_04" / name)
        pd.testing.assert_frame_equal(candidate, production, check_exact=True)
    candidate = pd.read_csv(
        CANDIDATE / "spatial_pilot/2025_04/national_land_water_2025_04.csv"
    )
    production = pd.read_csv(
        PRODUCTION / "spatial_pilot/2025_04/national_land_water_2025_04.csv"
    )
    pd.testing.assert_frame_equal(
        candidate.drop(columns="class_5_disclaimer"),
        production.drop(columns="class_5_disclaimer"),
        check_exact=True,
    )
    assert "labeled Coastal" in candidate.loc[0, "class_5_disclaimer"]


def test_current_run_geopackage_and_evidence_package_reconcile():
    candidate_gpkg = gpd.read_file(
        CANDIDATE / "spatial_pilot/2025_04/governorates_2025_04.gpkg",
        layer="governorates_2025_04",
    )
    production_gpkg = gpd.read_file(
        PRODUCTION / "spatial_pilot/2025_04/governorates_2025_04.gpkg",
        layer="governorates_2025_04",
    )
    assert candidate_gpkg.crs == production_gpkg.crs
    assert list(candidate_gpkg.columns) == list(production_gpkg.columns)
    pd.testing.assert_frame_equal(
        candidate_gpkg.drop(columns="geometry"),
        production_gpkg.drop(columns="geometry"),
        check_exact=True,
    )
    assert all(
        a.equals(b) for a, b in zip(candidate_gpkg.geometry, production_gpkg.geometry)
    )
    entries = parse_manifest(EVIDENCE / "phase_4do_sha256_manifest.txt")
    assert len(entries) == 31
    for name, (size, digest) in entries.items():
        path = EVIDENCE / name
        assert path.is_file() and path.stat().st_size == size
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    summary = json.loads(
        (CANDIDATE / "spatial_pilot/2025_04/phase_4do_summary.json").read_text(
            encoding="utf-8"
        )
    )
    assert summary["national_summary"]["footprint_cells"] == 1_070_304
    assert summary["national_summary"]["sum_difference"] == 0.0
    assert (
        "labeled Coastal"
        in summary["land_water_mask_summary"]["coastal_interpretation_disclaimer"]
    )
