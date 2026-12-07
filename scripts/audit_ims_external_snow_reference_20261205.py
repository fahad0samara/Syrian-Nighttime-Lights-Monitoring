from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.mask import mask
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
SOURCE_MANIFEST = (
    ROOT / "data/raw/snow/noaa_ims_4km_sample_2023_2025/source_manifest.json"
)
BOUNDARY = ROOT / "data/processed/boundaries/syria_adm.gpkg"
CROSS = (
    ROOT
    / "data/readiness/project_closure_2026_11/mod10cm_vnp46a3_snow_crossproduct_2023_01_2025_05.csv"
)
MOD10A1F = (
    ROOT
    / "data/readiness/project_closure_2026_11/mod10a1f_daily_summary_2023_2025/mod10a1f_daily_governorate_2023_2025.csv"
)
DEFAULT_OUTPUT = ROOT / "scratch/ims_external_snow_reference_rebuild_20261205"
EXPECTED_MONTHLY_DATES = 116
EXPECTED_TARGET_DATES = 4
EXPECTED_GOVERNORATES = 14


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _spearman(x: pd.Series | np.ndarray, y: pd.Series | np.ndarray) -> dict:
    frame = pd.DataFrame({"x": x, "y": y}).dropna()
    value = (
        float(spearmanr(frame["x"], frame["y"]).statistic) if len(frame) > 2 else None
    )
    return {"n": int(len(frame)), "spearman": value}


def _two_way_rank_residual_correlation(
    frame: pd.DataFrame, x: str, y: str, groups: list[str]
) -> dict:
    subset = frame[[x, y, *groups]].dropna().copy()
    residuals: dict[str, np.ndarray] = {}
    for column in (x, y):
        values = subset[column].rank(method="average").to_numpy(dtype=float)
        for _ in range(100):
            previous = values.copy()
            for group in groups:
                means = (
                    pd.Series(values)
                    .groupby(subset[group].to_numpy())
                    .transform("mean")
                    .to_numpy(dtype=float)
                )
                values -= means
            if len(values) == 0 or np.max(np.abs(values - previous)) < 1e-10:
                break
        residuals[column] = values
    return _spearman(residuals[x], residuals[y])


def _correlation_metrics(monthly: pd.DataFrame) -> dict:
    pairs = [
        (
            "ims_snow_land_share_pct",
            "mod10cm_area_weighted_mean_snow_cover_pct_qa0",
            "IMS_vs_MOD10CM",
        ),
        (
            "ims_snow_land_share_pct",
            "vnp46a3_snow_covered_qa0_rate_pct",
            "IMS_vs_VNP46A3_snow_covered_QA0",
        ),
        (
            "ims_snow_land_share_pct",
            "vnp46a3_snow_free_qa0_rate_pct",
            "IMS_vs_VNP46A3_snow_free_QA0",
        ),
    ]
    result = {}
    for x, y, label in pairs:
        result[label] = {
            "pooled": _spearman(monthly[x], monthly[y]),
            "two_way_month_governorate_residualized": (
                _two_way_rank_residual_correlation(
                    monthly, x, y, ["month", "adm1_pcode"]
                )
            ),
        }
    return result


def _summarize_one_raster(
    raster_path: Path, date: str, role: str, governorates: gpd.GeoDataFrame
) -> tuple[list[dict], dict]:
    vsi_path = "/vsigzip/" + raster_path.resolve().as_posix()
    rows: list[dict] = []
    with rasterio.open(vsi_path) as dataset:
        projected = governorates.to_crs(dataset.crs).reset_index(drop=True)
        union = [projected.geometry.union_all()]
        clipped, transform = mask(
            dataset, union, crop=True, filled=False, all_touched=False
        )
        array = clipped[0].filled(255)
        inside = ~clipped[0].mask
        values, counts = np.unique(array[inside], return_counts=True)
        grid_metadata = {
            "crs_wkt": dataset.crs.to_wkt(),
            "width": dataset.width,
            "height": dataset.height,
            "resolution": list(dataset.res),
            "syria_crop_shape": list(array.shape),
            "source_nodata": dataset.nodata,
            "syria_union_pixel_count": int(inside.sum()),
            "syria_class_counts": {
                str(int(value)): int(count) for value, count in zip(values, counts)
            },
        }
        for _, governorate in projected.iterrows():
            polygon_mask = (
                rasterize(
                    [(governorate.geometry, 1)],
                    out_shape=array.shape,
                    transform=transform,
                    fill=0,
                    all_touched=False,
                    dtype="uint8",
                ).astype(bool)
                & inside
            )
            pixel_values = array[polygon_mask]
            land = (pixel_values == 2) | (pixel_values == 4)
            snow = pixel_values == 4
            rows.append(
                {
                    "date": date,
                    "month": date[:7],
                    "adm1_pcode": governorate["adm1_pcode"],
                    "governorate": governorate["adm1_name"],
                    "grid_cells_in_polygon": int(polygon_mask.sum()),
                    "land_cells": int(land.sum()),
                    "snow_cells": int(snow.sum()),
                    "water_cells": int((pixel_values == 1).sum()),
                    "ice_cells": int((pixel_values == 3).sum()),
                    "snow_land_share_pct": (
                        float(100 * snow.sum() / land.sum()) if land.sum() else None
                    ),
                }
            )
    return rows, grid_metadata


def run(output_dir: Path) -> dict:
    output_dir = Path(output_dir)
    if output_dir.exists():
        raise FileExistsError(f"Refusing to overwrite output directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=False)

    manifest = json.loads(SOURCE_MANIFEST.read_text(encoding="utf-8"))
    files = manifest["files"]
    if len(files) != 120:
        raise ValueError(f"Expected 120 IMS files; found {len(files)}")
    if len({item["date"] for item in files}) != 120:
        raise ValueError("Duplicate or missing IMS dates in source manifest")

    systematic = [
        item for item in files if item["sample_role"] == "monthly_systematic_4dates"
    ]
    targeted = [
        item
        for item in files
        if item["sample_role"] == "targeted_mod10a1f_zero_direct_dates"
    ]
    if len(systematic) != EXPECTED_MONTHLY_DATES:
        raise ValueError(f"Expected 116 systematic dates; found {len(systematic)}")
    if len(targeted) != EXPECTED_TARGET_DATES:
        raise ValueError(f"Expected 4 targeted dates; found {len(targeted)}")

    for item in files:
        path = ROOT / item["path"]
        if not path.is_file():
            raise FileNotFoundError(path)
        if path.stat().st_size != item["bytes"] or _sha256(path) != item["sha256"]:
            raise ValueError(f"Source file integrity mismatch: {path}")

    boundaries = gpd.read_file(BOUNDARY, layer="adm1_governorates")
    if len(boundaries) != EXPECTED_GOVERNORATES:
        raise ValueError(f"Expected 14 governorates; found {len(boundaries)}")

    daily_rows: list[dict] = []
    target_rows: list[dict] = []
    grid_metadata = None
    for index, item in enumerate(files, start=1):
        rows, metadata = _summarize_one_raster(
            ROOT / item["path"], item["date"], item["sample_role"], boundaries
        )
        if grid_metadata is None:
            grid_metadata = metadata
        elif metadata["crs_wkt"] != grid_metadata["crs_wkt"]:
            raise ValueError("IMS raster CRS changed within the sample")
        if item["sample_role"] == "monthly_systematic_4dates":
            daily_rows.extend(rows)
        else:
            target_rows.extend(rows)
        if index % 20 == 0:
            print(f"Processed {index}/{len(files)} IMS rasters")

    daily = pd.DataFrame(daily_rows)
    if len(daily) != EXPECTED_MONTHLY_DATES * EXPECTED_GOVERNORATES:
        raise ValueError(f"Unexpected daily row count: {len(daily)}")
    if not daily.groupby("date")["adm1_pcode"].nunique().eq(14).all():
        raise ValueError("A systematic date does not contain all 14 governorates")

    monthly = daily.groupby(["month", "adm1_pcode", "governorate"], as_index=False).agg(
        sample_dates=("date", "nunique"),
        land_cell_days=("land_cells", "sum"),
        snow_cell_days=("snow_cells", "sum"),
        water_cell_days=("water_cells", "sum"),
        ice_cell_days=("ice_cells", "sum"),
        grid_cell_days=("grid_cells_in_polygon", "sum"),
    )
    monthly["ims_snow_land_share_pct"] = (
        100 * monthly["snow_cell_days"] / monthly["land_cell_days"]
    )
    cross = pd.read_csv(CROSS)
    monthly = monthly.merge(
        cross, on=["month", "adm1_pcode"], how="left", validate="one_to_one"
    )
    if len(monthly) != 406 or monthly["sample_dates"].ne(4).any():
        raise ValueError("Monthly sample does not contain 406 rows with four dates")
    if monthly["mod10cm_area_weighted_mean_snow_cover_pct_qa0"].isna().any():
        raise ValueError("MOD10CM cross-product join is incomplete")
    if monthly["vnp46a3_snow_free_qa0_rate_pct"].isna().any():
        raise ValueError("VNP46A3 cross-product join is incomplete")

    targeted_frame = pd.DataFrame(target_rows)
    mod10a1f = pd.read_csv(MOD10A1F)
    mod10a1f["adm1_pcode"] = mod10a1f["province_id"].map(
        lambda value: f"SY{int(value):02d}"
    )
    targeted_frame = targeted_frame.merge(
        mod10a1f, on=["date", "adm1_pcode"], how="left", validate="one_to_one"
    )
    targeted_frame = targeted_frame.rename(
        columns={
            "land_cells": "ims_land_cells",
            "snow_cells": "ims_snow_cells",
            "snow_land_share_pct": "ims_snow_land_share_pct",
        }
    ).drop(columns=["month", "grid_cells_in_polygon", "water_cells", "ice_cells"])
    mod_columns = [
        column for column in mod10a1f.columns if column not in {"date", "adm1_pcode"}
    ]
    targeted_frame = targeted_frame[
        [
            "date",
            "adm1_pcode",
            "governorate",
            "ims_land_cells",
            "ims_snow_cells",
            "ims_snow_land_share_pct",
            *mod_columns,
        ]
    ]
    if (
        len(targeted_frame) != 56
        or targeted_frame["direct_valid_pixel_count"].isna().any()
    ):
        raise ValueError("Targeted MOD10A1F cross-check is incomplete")
    if int(targeted_frame["direct_valid_pixel_count"].sum()) != 0:
        raise ValueError("Expected zero MOD10A1F direct valid pixels on target dates")

    metrics = _correlation_metrics(monthly)
    outputs = {
        "ims_syria_governorate_daily_4km_2023_2025.csv": daily,
        "ims_syria_governorate_monthly_4km_2023_2025.csv": monthly,
        "ims_missing_mod10a1f_dates_governorate_crosscheck.csv": targeted_frame,
    }
    artifact_records = []
    for name, frame in outputs.items():
        path = output_dir / name
        frame.to_csv(path, index=False, encoding="utf-8-sig")
        artifact_records.append(
            {
                "path": str(path),
                "bytes": path.stat().st_size,
                "sha256": _sha256(path),
            }
        )

    audit = {
        "audit_date": "2026-12-05",
        "source": manifest["source"],
        "doi": manifest["doi"],
        "sample_design": manifest["monthly_sample_design"],
        "systematic_dates": len(systematic),
        "targeted_dates": len(targeted),
        "daily_governorate_rows": len(daily),
        "monthly_governorate_rows": len(monthly),
        "governorates": int(daily["adm1_pcode"].nunique()),
        "grid_metadata": grid_metadata,
        "class_semantics": {
            "0": "outside coverage",
            "1": "sea",
            "2": "land without snow",
            "3": "sea ice",
            "4": "snow-covered land",
        },
        "citation_required": True,
        "citation": "U.S. National Ice Center. 2008. IMS Daily Northern Hemisphere Snow and Ice Analysis at 1 km, 4 km, and 24 km Resolutions, Version 1. Boulder, Colorado USA. National Snow and Ice Data Center. https://doi.org/10.7265/N52R3PMC. Accessed 2026-12-05.",
        "source_documentation": [
            {
                "title": "NSIDC G02156 Version 1 dataset page",
                "url": "https://nsidc.org/data/g02156/versions/1",
            },
            {
                "title": "NSIDC G02156 Version 1 user guide",
                "url": "https://nsidc.org/sites/default/files/g02156-v001-userguide_1_1.pdf",
            },
        ],
        "official_platforms_listed": ["Terra", "Aqua", "Suomi-NPP"],
        "official_sensors_listed": ["MODIS", "VIIRS"],
        "analysis_producer": "U.S. National Ice Center (analyst-produced daily analysis)",
        "valid_time_utc": "00:00 UTC",
        "cloud_persistence_note": "The NSIDC user guide notes that cloud-covered regions may be mapped using persistence; a daily IMS value is not necessarily a direct same-day observation for every pixel.",
        "metrics": metrics,
        "limitations": [
            "IMS is an analyst-produced multisensor analysis and can incorporate MODIS/VIIRS imagery; it is not fully sensor-independent of VIIRS.",
            "The 4 km grid is coarser than VNP46A3 and MOD10A1F.",
            "Four sampled days per month are not a complete daily archive or true monthly mean.",
            "IMS is not a ground station measurement.",
            "No VIIRS production correction or snow-mask change is supported by this comparison.",
        ],
        "artifacts": artifact_records,
        "release_gate_disposition": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
        "production_outputs_modified": False,
    }
    audit_path = output_dir / "audit.json"
    audit_path.write_text(
        json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "daily_rows": len(daily),
                "monthly_rows": len(monthly),
                "target_rows": len(targeted_frame),
                "metrics": metrics,
                "output_dir": str(output_dir),
            },
            indent=2,
        )
    )
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Rebuild the read-only IMS external snow-reference cross-check."
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    run(args.output_dir)


if __name__ == "__main__":
    main()
