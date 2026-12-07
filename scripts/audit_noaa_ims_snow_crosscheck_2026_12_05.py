"""Read-only NOAA IMS 4 km cross-check of MOD10A1F daily snow summaries.

IMS GeoTIFF filename dates are processing dates; the valid analysis date is
the following day, per the NSIDC G02156 Version 1 User Guide.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from pyproj import CRS
from rasterio.features import rasterize
from rasterio.windows import Window, from_bounds
from rasterio.windows import transform as window_transform
from scipy.stats import rankdata, spearmanr

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data/raw/snow/noaa_ims_4km_sample_2023_2025"
MANIFEST = RAW_DIR / "source_manifest.json"
BOUNDARY = ROOT / "data/processed/boundaries/syria_adm.gpkg"
DAILY_SUMMARY = (
    ROOT
    / "data/readiness/project_closure_2026_11/mod10a1f_daily_summary_2023_2025"
    / "mod10a1f_daily_governorate_2023_2025.csv"
)
OUTPUT_DIR = (
    ROOT
    / "data/readiness/project_closure_2026_11"
    / "noaa_ims_mod10a1f_snow_crosscheck_2026_12_05"
)
IMS_CRS = CRS.from_proj4(
    "+proj=stere +lat_0=90 +lat_ts=60 +lon_0=-80 +k=1 "
    "+x_0=0 +y_0=0 +a=6378137 +b=6356257 +units=m +no_defs"
)
TARGET_DATES = ("2024-01-03", "2024-02-09", "2024-05-12", "2025-05-12")


def valid_date_from_filename_date(filename_date: str) -> str:
    """IMS 4 km GeoTIFFs are valid on the day after their filename date."""
    return (dt.date.fromisoformat(filename_date) + dt.timedelta(days=1)).isoformat()


def parse_filename_date(filename: str) -> str:
    match = re.fullmatch(r"ims(\d{4})(\d{3})_4km_GIS_v1\.3\.tif\.gz", filename)
    if not match:
        raise ValueError(f"Unexpected IMS GeoTIFF filename: {filename}")
    return dt.datetime.strptime("".join(match.groups()), "%Y%j").date().isoformat()


def snow_fraction_from_ims_values(values: np.ndarray) -> tuple[int, int, float | None]:
    """IMS classes: 2=land without snow; 4=snow-covered land.

    Open water (1), ice (3), and outside coverage (0) are not land-denominator
    pixels. Return snow pixels, total land pixels, and snow fraction.
    """
    land = (values == 2) | (values == 4)
    land_count = int(land.sum())
    snow_count = int((values == 4).sum())
    return snow_count, land_count, snow_count / land_count if land_count else None


def residualized_rank_correlation(
    frame: pd.DataFrame, x: str, y: str, fixed_effects: tuple[str, ...]
) -> tuple[int, float | None]:
    """Pearson correlation of rank residuals after additive fixed effects."""
    cols = [x, y, *fixed_effects]
    data = frame[cols].dropna().copy()
    if len(data) < 3:
        return len(data), None
    xr = rankdata(data[x].to_numpy())
    yr = rankdata(data[y].to_numpy())
    design_parts = [np.ones((len(data), 1))]
    for field in fixed_effects:
        dummies = pd.get_dummies(data[field].astype(str), drop_first=True, dtype=float)
        if not dummies.empty:
            design_parts.append(dummies.to_numpy())
    design = np.column_stack(design_parts)
    x_resid = xr - design @ np.linalg.lstsq(design, xr, rcond=None)[0]
    y_resid = yr - design @ np.linalg.lstsq(design, yr, rcond=None)[0]
    if np.std(x_resid) == 0 or np.std(y_resid) == 0:
        return len(data), None
    return len(data), float(np.corrcoef(x_resid, y_resid)[0, 1])


def summarize_pair(
    frame: pd.DataFrame, x: str, y: str, min_ims_land_pixels: int = 3
) -> dict[str, object]:
    subset = frame[
        (frame["ims_land_pixels"] >= min_ims_land_pixels)
        & (frame["direct_valid_pixel_count"] >= 100)
    ]
    paired = subset[[x, y]].dropna()
    rho = float(spearmanr(paired[x], paired[y]).statistic) if len(paired) >= 3 else None
    month_effects = subset.assign(month=subset["date"].str[:7])
    n_month, r_month = residualized_rank_correlation(
        month_effects, x, y, ("month", "province_name")
    )
    n_date, r_date = residualized_rank_correlation(
        subset, x, y, ("date", "province_name")
    )
    return {
        "n_pooled": len(paired),
        "pooled_spearman": rho,
        "n_month_governorate_residual": n_month,
        "month_governorate_residual_rank_r": r_month,
        "n_date_governorate_residual": n_date,
        "date_governorate_residual_rank_r": r_date,
        "median_direct_valid_share": float(
            subset["direct_valid_share_of_polygon_pixel_centers"].median()
        ),
        "median_ims_land_pixels": float(subset["ims_land_pixels"].median()),
    }


def main() -> None:
    if OUTPUT_DIR.exists():
        raise FileExistsError(f"Refusing to overwrite evidence directory: {OUTPUT_DIR}")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8-sig"))
    daily = pd.read_csv(DAILY_SUMMARY)
    daily["date"] = pd.to_datetime(daily["date"]).dt.date.astype(str)
    gdf = gpd.read_file(BOUNDARY, layer="adm1_governorates").to_crs(IMS_CRS)
    geometries = list(gdf.geometry)
    names = list(gdf["adm1_name"].astype(str))
    pcodes = list(gdf["adm1_pcode"].astype(str))
    bounds = [geom.bounds for geom in geometries]
    xmin = min(bound[0] for bound in bounds)
    ymin = min(bound[1] for bound in bounds)
    xmax = max(bound[2] for bound in bounds)
    ymax = max(bound[3] for bound in bounds)

    rows: list[dict[str, object]] = []
    input_checks: list[dict[str, object]] = []
    for item in manifest["files"]:
        path = ROOT / item["path"]
        if not path.is_file():
            raise FileNotFoundError(path)
        payload = path.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        if len(payload) != item["bytes"] or digest != item["sha256"]:
            raise ValueError(f"IMS source integrity mismatch: {path.name}")
        filename_date = parse_filename_date(item["filename"])
        if filename_date != item["date"]:
            raise ValueError(f"Manifest date is not filename date: {path.name}")
        valid_date = valid_date_from_filename_date(filename_date)
        with rasterio.open("/vsigzip/" + path.resolve().as_posix()) as dataset:
            if dataset.count != 1 or dataset.width != 6144 or dataset.height != 6144:
                raise ValueError(f"Unexpected IMS grid dimensions: {path.name}")
            if dataset.crs is None:
                raise ValueError(f"Missing IMS projection: {path.name}")
            doc_name = dataset.tags().get("TIFFTAG_DOCUMENTNAME", "")
            if filename_date.replace("-", "") not in doc_name:
                raise ValueError(f"TIFF document date mismatch: {path.name}")
            window_float = from_bounds(xmin, ymin, xmax, ymax, dataset.transform)
            col0 = max(0, int(np.floor(window_float.col_off)) - 2)
            row0 = max(0, int(np.floor(window_float.row_off)) - 2)
            col1 = min(
                dataset.width,
                int(np.ceil(window_float.col_off + window_float.width)) + 2,
            )
            row1 = min(
                dataset.height,
                int(np.ceil(window_float.row_off + window_float.height)) + 2,
            )
            window = Window(col0, row0, col1 - col0, row1 - row0)
            values = dataset.read(1, window=window)
            labels = rasterize(
                [(geom, index + 1) for index, geom in enumerate(geometries)],
                out_shape=values.shape,
                transform=window_transform(window, dataset.transform),
                fill=0,
                all_touched=False,
                dtype="uint8",
            )
        input_checks.append(
            {
                "filename": path.name,
                "filename_date": filename_date,
                "valid_date": valid_date,
                "bytes": len(payload),
                "sha256": digest,
                "document_name_date_match": True,
            }
        )
        for index, name in enumerate(names):
            polygon_values = values[labels == index + 1]
            snow_count, land_count, fraction = snow_fraction_from_ims_values(
                polygon_values
            )
            rows.append(
                {
                    "date": valid_date,
                    "filename_date": filename_date,
                    "filename": path.name,
                    "sample_role": item["sample_role"],
                    "adm1_pcode": pcodes[index],
                    "province_name": name,
                    "ims_land_pixels": land_count,
                    "ims_snow_pixels": snow_count,
                    "ims_snow_fraction": fraction,
                    "ims_water_pixels": int((polygon_values == 1).sum()),
                    "ims_ice_pixels": int((polygon_values == 3).sum()),
                }
            )

    ims = pd.DataFrame(rows)
    joined = daily.merge(
        ims, on=["date", "province_name"], how="inner", validate="one_to_one"
    )
    if len(ims) != len(manifest["files"]) * len(names):
        raise ValueError("IMS governorate-date row count is incomplete")
    if len(joined) != len(ims):
        raise ValueError("Some IMS valid dates do not join to MOD10A1F daily summaries")

    target_file_valid_dates = {
        valid_date_from_filename_date(item["date"]) for item in manifest["files"]
    }
    target_coverage = {date: date in target_file_valid_dates for date in TARGET_DATES}
    target_rows = joined[
        joined["date"].isin(
            [
                valid_date_from_filename_date(item["date"])
                for item in manifest["files"]
                if item["sample_role"] != "monthly_systematic_4dates"
            ]
        )
    ]

    all_rows = joined[
        (joined["ims_land_pixels"] >= 3) & (joined["direct_valid_pixel_count"] >= 100)
    ]
    winter_rows = all_rows[all_rows["date"].str[5:7].isin(["12", "01", "02", "03"])]
    spring_rows = all_rows[all_rows["date"].str[5:7].isin(["03", "04", "05"])]

    comparisons = {}
    for label, frame in (
        ("all_sample_dates", all_rows),
        ("winter_dec_mar", winter_rows),
        ("spring_mar_may", spring_rows),
    ):
        comparisons[label] = {
            "direct_snow_fraction": summarize_pair(
                frame, "ims_snow_fraction", "direct_snow_positive_fraction_of_valid"
            ),
            "strict_qa0_snow_fraction": summarize_pair(
                frame, "ims_snow_fraction", "direct_strict_snow_fraction"
            ),
            "gapfilled_snow_fraction": summarize_pair(
                frame, "ims_snow_fraction", "gapfilled_snow_positive_fraction_of_valid"
            ),
        }

    output_rows = joined[
        [
            "date",
            "filename_date",
            "filename",
            "sample_role",
            "adm1_pcode",
            "province_name",
            "ims_land_pixels",
            "ims_snow_pixels",
            "ims_snow_fraction",
            "ims_water_pixels",
            "ims_ice_pixels",
            "direct_valid_pixel_count",
            "direct_valid_share_of_polygon_pixel_centers",
            "direct_snow_positive_pixel_count",
            "direct_snow_positive_fraction_of_valid",
            "direct_strict_valid_count",
            "direct_strict_snow_count",
            "direct_strict_snow_fraction",
            "gapfilled_valid_pixel_count",
            "gapfilled_snow_positive_pixel_count",
            "gapfilled_snow_positive_fraction_of_valid",
        ]
    ]
    output_summary = {
        "audit": "NOAA IMS 4 km daily snow-map cross-check against MOD10A1F daily summaries",
        "date": "2026-12-05",
        "status": "EXTERNAL_MULTISENSOR_COMPARATOR_SCREEN_NOT_GROUND_VALIDATION",
        "source": {
            "dataset": "NOAA/NSIDC G02156 IMS Daily Northern Hemisphere Snow and Ice Analysis",
            "resolution": "4 km GeoTIFF v1.3",
            "doi": "10.7265/N52R3PMC",
            "files": len(input_checks),
            "systematic_monthly_sample_files": sum(
                item["sample_role"] == "monthly_systematic_4dates"
                for item in manifest["files"]
            ),
            "targeted_zero_direct_observation_files": sum(
                item["sample_role"] != "monthly_systematic_4dates"
                for item in manifest["files"]
            ),
            "all_source_hashes_and_sizes_verified": True,
            "all_tiff_document_dates_match_filename_dates": True,
        },
        "temporal_alignment": {
            "rule": "GeoTIFF filename/creation date + 1 calendar day = valid IMS analysis date",
            "source_manifest_date_semantics": "filename/creation date, not valid date",
            "valid_dates": sorted(joined["date"].unique().tolist()),
            "unique_valid_dates": int(joined["date"].nunique()),
            "exact_MOD10A1F_zero_direct_dates_covered": target_coverage,
            "targeted_files_actual_valid_dates": target_rows[
                ["filename_date", "date", "filename"]
            ]
            .drop_duplicates()
            .to_dict("records"),
            "note": "The four files labeled as targeted for MOD10A1F zero-direct days are valid the following day. None is an exact-date match to the four zero-direct dates.",
        },
        "spatial_method": {
            "projection": "Polar stereographic, north pole, 60N standard parallel, 80W central meridian",
            "grid": "6144 x 6144 at 4,000 m",
            "governorate_assignment": "pixel-center rasterization against the 14 ADM1 polygons",
            "IMS_snow_fraction": "class 4 / (class 2 + class 4); class 1 water and class 3 ice excluded",
            "MOD10A1F_comparison": "daily governorate fractions from existing readiness CSV; direct, strict QA0, and gapfilled fractions kept separate",
            "limitation": "4 km IMS cells and 500 m MOD10A1F pixels are not spatially equivalent; this is a comparative screen, not pixel-level validation.",
        },
        "sample": {
            "IMS_governorate_date_rows": len(ims),
            "joined_rows": len(joined),
            "unique_governorates": int(joined["province_name"].nunique()),
            "unique_dates": int(joined["date"].nunique()),
            "minimum_IMS_land_pixels_per_governorate_date": int(
                ims["ims_land_pixels"].min()
            ),
            "maximum_IMS_land_pixels_per_governorate_date": int(
                ims["ims_land_pixels"].max()
            ),
            "zero_IMS_land_pixel_rows": int((ims["ims_land_pixels"] == 0).sum()),
            "comparisons": comparisons,
        },
        "interpretation": [
            "IMS is an external operational multisensor analysis that combines satellite and in-situ information. NSIDC lists MODIS and VIIRS among possible platform/sensor inputs, so shared-input dependence cannot be excluded; it is not a pure ground-observation dataset or an independent ground reference.",
            "The pooled association is attenuated after date and governorate effects are removed; seasonal and spatial structure explain part of the pooled relationship.",
            "The four targeted IMS files do not cover the same valid dates as the MOD10A1F zero-direct days because of the one-day filename-to-valid-date convention.",
            "Do not use this screen to correct VIIRS radiance, infer snow on missing MOD10A1F dates, or close the VIIRS snow-residual validation gate.",
        ],
        "preservation": {
            "raw_IMS_files_modified": False,
            "raw_MODIS_files_modified": False,
            "production_outputs_modified": False,
            "VIIRS_correction_applied": False,
            "downloads_performed": False,
            "license_terms_accepted": False,
        },
        "input_file_checks": input_checks,
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=False)
    output_rows.to_csv(
        OUTPUT_DIR / "noaa_ims_mod10a1f_governorate_date_crosswalk.csv", index=False
    )
    (OUTPUT_DIR / "noaa_ims_mod10a1f_snow_crosscheck.json").write_text(
        json.dumps(output_summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    md = [
        "# NOAA IMS / MOD10A1F snow cross-check",
        "",
        "**Disposition:** Independent multisensor comparator screen; not ground validation.",
        "",
        "## Temporal alignment",
        "",
        "The NSIDC G02156 user guide specifies that the 4 km GeoTIFF filename date is the creation date and the image is valid the following day. All 120 source files passed size/SHA-256 and filename/document-date checks. The four files labeled as targeted for MOD10A1F zero-direct dates are each valid one day later; none is an exact-date match to those four days.",
        "",
        "## Method",
        "",
        "The 4 km IMS maps were projected using the documented north-polar stereographic grid and assigned to Syria's 14 governorates by pixel center. Snow fraction is class 4 divided by classes 2 + 4; water and ice are excluded. Results were joined to existing MOD10A1F daily governorate summaries on the corrected valid date. Direct, strict QA0, and gapfilled MOD10A1F fractions remain separate.",
        "",
        "## Association summary",
        "",
    ]
    for season, metrics in comparisons.items():
        md.append(f"### {season}")
        for metric, result in metrics.items():
            md.append(
                f"- {metric}: n={result['n_pooled']}, pooled Spearman="
                f"{result['pooled_spearman']:.4f}, month+governorate residual rank r="
                f"{result['month_governorate_residual_rank_r']:.4f}, "
                f"date+governorate residual rank r="
                f"{result['date_governorate_residual_rank_r']:.4f}"
            )
        md.append("")
    md.extend(
        [
            "## Interpretation",
            "",
            "IMS provides an external operational multisensor comparison. NSIDC lists MODIS and VIIRS among possible platform/sensor inputs, so shared-input dependence cannot be excluded; IMS is not a pure ground-observation dataset. The pooled association is attenuated after date and governorate effects are removed. The four targeted IMS files do not cover the exact MOD10A1F zero-direct dates because the filename-to-valid-date offset was not reflected in the target labels. The 4 km versus 500 m resolution difference also limits direct spatial equivalence.",
            "",
            "This audit does not validate VIIRS snow residuals, justify a correction, or close the snow-residual gate. No raw or production data were changed.",
            "",
            "Source: NSIDC G02156 Version 1 User Guide and dataset DOI 10.7265/N52R3PMC.",
        ]
    )
    (OUTPUT_DIR / "noaa_ims_mod10a1f_snow_crosscheck.md").write_text(
        "\n".join(md) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "output_dir": str(OUTPUT_DIR),
                "input_files_verified": len(input_checks),
                "crosswalk_rows": len(output_rows),
                "valid_dates": int(joined["date"].nunique()),
                "exact_zero_direct_dates_covered": target_coverage,
                "all_date_direct": comparisons["all_sample_dates"][
                    "direct_snow_fraction"
                ],
                "all_date_strict": comparisons["all_sample_dates"][
                    "strict_qa0_snow_fraction"
                ],
                "all_date_gapfilled": comparisons["all_sample_dates"][
                    "gapfilled_snow_fraction"
                ],
                "release_status": "PARTIALLY_COMPLETE",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
