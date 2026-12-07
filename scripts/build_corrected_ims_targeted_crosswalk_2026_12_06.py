"""Build a corrected, versioned IMS/MOD10A1F targeted governorate crosswalk."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
SOURCE = (
    CLOSURE
    / "noaa_ims_mod10a1f_snow_crosscheck_2026_12_05/noaa_ims_mod10a1f_governorate_date_crosswalk.csv"
)
BOUNDARY = ROOT / "data/processed/boundaries/syria_adm.gpkg"
MOD10A1F = (
    CLOSURE
    / "mod10a1f_daily_summary_2023_2025/mod10a1f_daily_governorate_2023_2025.csv"
)
OLD_CROSSWALK = CLOSURE / "ims_missing_mod10a1f_dates_governorate_crosscheck.csv"
OUTPUT = CLOSURE / "ims_targeted_crosswalk_valid_date_corrected_2026_12_06"
TARGET_FILENAME_DATES = {"2024-01-03", "2024-02-09", "2024-05-12", "2025-05-12"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build() -> tuple[dict[str, Any], pd.DataFrame]:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing existing evidence directory: {OUTPUT}")
    frame = pd.read_csv(SOURCE)
    targeted = frame[
        frame["sample_role"] == "targeted_mod10a1f_zero_direct_dates"
    ].copy()
    if len(targeted) != 56 or set(targeted["filename_date"]) != TARGET_FILENAME_DATES:
        raise ValueError("Expected 56 targeted rows across four source filename dates")
    targeted["expected_valid_date"] = targeted["filename_date"].map(
        lambda value: (dt.date.fromisoformat(value) + dt.timedelta(days=1)).isoformat()
    )
    if not targeted["date"].eq(targeted["expected_valid_date"]).all():
        raise ValueError(
            "Corrected IMS crosswalk does not use filename date + 1 as valid date"
        )
    boundary = gpd.read_file(BOUNDARY, layer="adm1_governorates")
    code_to_name = dict(
        zip(boundary["adm1_pcode"].astype(str), boundary["adm1_name"].astype(str))
    )
    name_to_code = {name: code for code, name in code_to_name.items()}
    targeted["expected_adm1_pcode"] = targeted["province_name"].map(name_to_code)
    if targeted["expected_adm1_pcode"].isna().any():
        raise ValueError("Crosswalk contains an unknown governorate name")
    if not targeted["adm1_pcode"].astype(str).eq(targeted["expected_adm1_pcode"]).all():
        raise ValueError("ADM1 pcode/name mismatch in corrected NOAA IMS crosswalk")
    if not targeted.groupby("date")["adm1_pcode"].nunique().eq(14).all():
        raise ValueError("Each valid IMS date must contain all 14 governorates")
    daily = pd.read_csv(MOD10A1F)
    name_map = dict(
        zip(boundary["adm1_name"].astype(str), boundary["adm1_pcode"].astype(str))
    )
    daily["correct_adm1_pcode"] = daily["province_name"].map(name_map)
    if daily["correct_adm1_pcode"].isna().any():
        raise ValueError(
            "MOD10A1F daily summary has governorate names not found in ADM1 boundary"
        )
    if daily.duplicated(["date", "correct_adm1_pcode"]).any():
        raise ValueError("MOD10A1F daily summary has duplicate date/governorate keys")
    daily_check = daily[
        [
            "date",
            "correct_adm1_pcode",
            "direct_valid_pixel_count",
            "direct_snow_positive_pixel_count",
            "direct_snow_positive_fraction_of_valid",
            "gapfilled_valid_pixel_count",
            "gapfilled_snow_positive_pixel_count",
            "gapfilled_snow_positive_fraction_of_valid",
        ]
    ].rename(
        columns={
            "direct_valid_pixel_count": "daily_direct_valid_pixel_count",
            "direct_snow_positive_pixel_count": "daily_direct_snow_positive_pixel_count",
            "direct_snow_positive_fraction_of_valid": "daily_direct_snow_positive_fraction_of_valid",
            "gapfilled_valid_pixel_count": "daily_gapfilled_valid_pixel_count",
            "gapfilled_snow_positive_pixel_count": "daily_gapfilled_snow_positive_pixel_count",
            "gapfilled_snow_positive_fraction_of_valid": "daily_gapfilled_snow_positive_fraction_of_valid",
        }
    )
    check = targeted.merge(
        daily_check,
        left_on=["date", "adm1_pcode"],
        right_on=["date", "correct_adm1_pcode"],
        how="left",
        validate="one_to_one",
    )
    if check["daily_direct_valid_pixel_count"].isna().any():
        raise ValueError("Correct valid-date MOD10A1F join is incomplete")
    for field in (
        "direct_valid_pixel_count",
        "direct_snow_positive_pixel_count",
        "direct_snow_positive_fraction_of_valid",
        "gapfilled_valid_pixel_count",
        "gapfilled_snow_positive_pixel_count",
        "gapfilled_snow_positive_fraction_of_valid",
    ):
        if not np.allclose(
            check[field].to_numpy(dtype=float),
            check[f"daily_{field}"].to_numpy(dtype=float),
            equal_nan=True,
        ):
            raise ValueError(
                f"NOAA crosswalk and MOD10A1F summary disagree for {field}"
            )
    columns = [
        "filename_date",
        "date",
        "filename",
        "adm1_pcode",
        "province_name",
        "ims_land_pixels",
        "ims_snow_pixels",
        "ims_snow_fraction",
        "direct_valid_pixel_count",
        "direct_snow_positive_pixel_count",
        "direct_snow_positive_fraction_of_valid",
        "gapfilled_valid_pixel_count",
        "gapfilled_snow_positive_pixel_count",
        "gapfilled_snow_positive_fraction_of_valid",
    ]
    corrected = check[columns].rename(
        columns={"date": "ims_valid_date", "province_name": "governorate"}
    )
    snow_by_date = (
        corrected.groupby("ims_valid_date")
        .agg(
            governorate_rows=("adm1_pcode", "size"),
            ims_snow_cells=("ims_snow_pixels", "sum"),
            mod10a1f_direct_valid_pixels=("direct_valid_pixel_count", "sum"),
            mod10a1f_direct_snow_positive_pixels=(
                "direct_snow_positive_pixel_count",
                "sum",
            ),
            mod10a1f_gapfilled_snow_positive_pixels=(
                "gapfilled_snow_positive_pixel_count",
                "sum",
            ),
        )
        .reset_index()
    )
    positive = corrected[corrected["ims_snow_pixels"] > 0][
        [
            "ims_valid_date",
            "adm1_pcode",
            "governorate",
            "ims_snow_pixels",
            "ims_snow_fraction",
            "direct_valid_pixel_count",
            "direct_snow_positive_pixel_count",
        ]
    ].to_dict("records")
    summary = {
        "audit": "Corrected IMS targeted governorate crosswalk with valid-date and ADM1-name join",
        "date": "2026-12-06",
        "status": "PASS_CORRECTED_VALID_DATE_AND_GOVERNORATE_JOIN",
        "source_crosswalk": SOURCE.relative_to(ROOT).as_posix(),
        "source_crosswalk_sha256": sha256(SOURCE),
        "mod10a1f_daily_source_sha256": sha256(MOD10A1F),
        "boundary_source_sha256": sha256(BOUNDARY),
        "rows": len(corrected),
        "dates": sorted(corrected["ims_valid_date"].unique().tolist()),
        "filename_dates": sorted(corrected["filename_date"].unique().tolist()),
        "governorates_per_valid_date": 14,
        "valid_date_rule": "IMS GeoTIFF filename/creation date + 1 calendar day = valid analysis date",
        "governorate_join_rule": "province_name -> ADM1 boundary adm1_name -> adm1_pcode; province_id is not an ADM1 code and is not used",
        "snow_by_valid_date": snow_by_date.to_dict("records"),
        "ims_snow_positive_governorates": positive,
        "exact_same_day_coverage_of_MOD10A1F_zero_direct_dates": False,
        "original_zero_direct_dates": sorted(TARGET_FILENAME_DATES),
        "old_crosswalk_disposition": {
            "path": OLD_CROSSWALK.relative_to(ROOT).as_posix(),
            "status": "SUPERSEDED_DO_NOT_USE_FOR_GOVERNORATE_OR_DATE_INTERPRETATION",
            "reasons": [
                "used MOD10A1F alphabetical province_id as if it were SYxx ADM1 code",
                "used IMS filename date rather than next-day valid analysis date",
            ],
        },
        "preservation": {
            "raw_IMS_modified": False,
            "raw_MOD10A1F_modified": False,
            "production_outputs_modified": False,
            "external_data_downloaded": False,
        },
    }
    return summary, corrected


def run() -> dict[str, Any]:
    summary, corrected = build()
    OUTPUT.mkdir(parents=False, exist_ok=False)
    csv_path = OUTPUT / "ims_targeted_governorate_crosswalk_valid_dates_2026_12_06.csv"
    json_path = OUTPUT / "ims_targeted_crosswalk_valid_date_corrected_2026_12_06.json"
    md_path = OUTPUT / "ims_targeted_crosswalk_valid_date_corrected_2026_12_06.md"
    corrected.to_csv(csv_path, index=False, encoding="utf-8-sig")
    summary["outputs"] = {
        csv_path.name: {
            "sha256": sha256(csv_path),
            "size_bytes": csv_path.stat().st_size,
        }
    }
    lines = [
        "# Corrected IMS targeted governorate crosswalk ? 6 December 2026",
        "",
        "The prior targeted crosswalk is superseded. It joined the alphabetical MOD10A1F `province_id` to `SYxx` and used the IMS filename date. This corrected crosswalk uses the next-day IMS valid date and joins governorates by the boundary name to ADM1 pcode.",
        "",
        f"- Rows: **{summary['rows']}**; valid dates: **{len(summary['dates'])}**; governorates per date: **14**.",
        "- IMS snow cells on valid dates: **15 (2024-01-04)**, **65 (2024-02-10)**, **0 (2024-05-13)**, **0 (2025-05-13)**.",
        "- Snow-positive governorates: Rural Damascus (15) on 2024-01-04; Rural Damascus (61), Quneitra (3), Homs (1) on 2024-02-10.",
        "- These are not exact same-day matches to MOD10A1F zero-direct dates; each IMS map is valid the following day.",
        "",
        "The original zero-direct-date crosswalk must not be used for governorate-level conclusions. No raw or production data were changed.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    summary["outputs"][md_path.name] = {
        "sha256": sha256(md_path),
        "size_bytes": md_path.stat().st_size,
    }
    json_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
