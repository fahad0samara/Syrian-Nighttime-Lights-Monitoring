from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/snow/noaa_ims_4km_sample_2023_2025"
READY = ROOT / "data/readiness/project_closure_2026_11"
MANIFEST = RAW / "source_manifest.json"
AUDIT = READY / "ims_external_snow_reference_audit_2026_12_05.json"
DAILY = READY / "ims_syria_governorate_daily_4km_2023_2025.csv"
MONTHLY = READY / "ims_syria_governorate_monthly_4km_2023_2025.csv"
TARGETED = READY / "ims_missing_mod10a1f_dates_governorate_crosscheck.csv"
STATUS = READY / "closure_status.json"
SCRIPT = ROOT / "scripts/audit_ims_external_snow_reference_20261205.py"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def test_ims_source_manifest_has_expected_sample_design_and_no_license_acceptance():
    missing = [
        str(path.relative_to(ROOT))
        for path in (MANIFEST, DAILY, MONTHLY, AUDIT, STATUS)
        if not path.is_file()
    ]
    if missing:
        pytest.skip("private/local evidence is not published: " + ", ".join(missing))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    files = manifest["files"]
    roles = pd.Series([item["sample_role"] for item in files]).value_counts().to_dict()

    assert manifest["file_count"] == 120
    assert len({item["date"] for item in files}) == 120
    assert roles == {
        "monthly_systematic_4dates": 116,
        "targeted_mod10a1f_zero_direct_dates": 4,
    }
    assert manifest["terms_accepted_by_assistant"] is False
    assert manifest["citation_required"] is True
    assert "10.7265/N52R3PMC" in manifest["citation"]
    assert manifest["official_sensors_listed"] == ["MODIS", "VIIRS"]
    assert "persistence" in manifest["cloud_persistence_note"]
    assert manifest["account_created"] is False


def test_all_ims_raw_files_match_recorded_size_and_sha256():
    missing = [
        str(path.relative_to(ROOT))
        for path in (MANIFEST, DAILY, MONTHLY, AUDIT, STATUS)
        if not path.is_file()
    ]
    if missing:
        pytest.skip("private/local evidence is not published: " + ", ".join(missing))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert len(manifest["files"]) == 120

    for item in manifest["files"]:
        path = ROOT / item["path"]
        assert path.is_file()
        assert path.stat().st_size == item["bytes"]
        assert _sha256(path) == item["sha256"]


def test_systematic_ims_outputs_have_complete_29_month_14_governorate_coverage():
    missing = [
        str(path.relative_to(ROOT))
        for path in (MANIFEST, DAILY, MONTHLY, AUDIT, STATUS)
        if not path.is_file()
    ]
    if missing:
        pytest.skip("private/local evidence is not published: " + ", ".join(missing))
    daily = pd.read_csv(DAILY)
    monthly = pd.read_csv(MONTHLY)

    assert len(daily) == 116 * 14
    assert daily["date"].nunique() == 116
    assert daily.groupby("date")["adm1_pcode"].nunique().eq(14).all()
    assert daily["snow_land_share_pct"].between(0, 100).all()

    assert len(monthly) == 29 * 14
    assert monthly["month"].nunique() == 29
    assert monthly.groupby("month")["adm1_pcode"].nunique().eq(14).all()
    assert monthly["sample_dates"].eq(4).all()
    assert monthly["mod10cm_area_weighted_mean_snow_cover_pct_qa0"].notna().all()
    assert monthly["vnp46a3_snow_free_qa0_rate_pct"].notna().all()


def test_four_mod10a1f_zero_direct_dates_are_reconciled_without_snow_imputation():
    missing = [
        str(path.relative_to(ROOT))
        for path in (MANIFEST, DAILY, MONTHLY, AUDIT, STATUS)
        if not path.is_file()
    ]
    if missing:
        pytest.skip("private/local evidence is not published: " + ", ".join(missing))
    targeted = pd.read_csv(TARGETED)
    assert len(targeted) == 4 * 14
    assert set(targeted["date"]) == {
        "2024-01-03",
        "2024-02-09",
        "2024-05-12",
        "2025-05-12",
    }
    assert targeted["direct_valid_pixel_count"].sum() == 0
    assert targeted["direct_snow_positive_pixel_count"].sum() == 0
    assert targeted.groupby("date")["ims_snow_cells"].sum().to_dict() == {
        "2024-01-03": 15,
        "2024-02-09": 65,
        "2024-05-12": 0,
        "2025-05-12": 0,
    }


def test_ims_is_documented_as_multisensor_consistency_screen_not_independent_validation():
    missing = [
        str(path.relative_to(ROOT))
        for path in (MANIFEST, DAILY, MONTHLY, AUDIT, STATUS)
        if not path.is_file()
    ]
    if missing:
        pytest.skip("private/local evidence is not published: " + ", ".join(missing))
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    gate = status["scientific_release_gate_reconciliation_2026_12_05"]["gates"][
        "snow_residual"
    ]

    assert (
        audit["status"]
        == "EXPLORATORY_EXTERNAL_SNOW_REFERENCE_READY_NOT_FULLY_INDEPENDENT"
    )
    assert audit["raw_archive"]["file_count"] == 120
    assert audit["raw_archive"]["terms_accepted"] is False
    assert audit["citation_required"] is True
    assert audit["class_semantics"]["1"] == "sea"
    assert audit["class_semantics"]["3"] == "sea ice"
    assert audit["official_sensors_listed"] == ["MODIS", "VIIRS"]
    assert "persistence" in audit["cloud_persistence_note"]
    assert gate["status"] == "OPEN_NOT_INDEPENDENTLY_VALIDATED"
    assert "IMS" in gate["supporting_evidence"]
    assert status["release_status"] == "PARTIALLY_COMPLETE"


def test_reproduction_script_refuses_an_existing_output_directory(tmp_path):
    spec = importlib.util.spec_from_file_location("ims_snow_audit", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        module.run(tmp_path)
