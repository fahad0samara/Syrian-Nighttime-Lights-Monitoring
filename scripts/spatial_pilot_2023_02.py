"""
spatial_pilot_2023_02.py

Phase 4B: February 2023 Spatial Processing Pilot
Performs strict, read-only spatial zonal extraction for all 14 Syrian governorates (ADM1)
and sovereign national territory (ADM0) using NASA VNP46A3 Collection 2.0 February 2023 granules
(tiles h21v05 and h22v05).

Methodology & Constraints:
- Pixel-center inclusion: all_touched=False.
- Direct tile-based extraction without creating national mosaics.
- EPSG:4326 Equirectangular Geographic Grid (15 arc-seconds resolution).
- Preserves raw radiance values and NoData/Fill semantics.
- Generates required CSVs, GeoPackage, and JSON summary in data/processed/spatial_pilot/2023_02/.
- Adheres strictly to neutral methodological terminology established in Phase 4A.2.
"""

import os
import json
from datetime import datetime, timezone

import h5py
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio.features
from rasterio.transform import from_bounds

# File paths
INPUT_H21 = os.path.join(
    "data", "raw", "rasters", "VNP46A3.A2023032.h21v05.002.2025160190735.h5"
)
INPUT_H22 = os.path.join(
    "data", "raw", "rasters", "VNP46A3.A2023032.h22v05.002.2025160190731.h5"
)
ADM_GPKG = os.path.join("data", "processed", "boundaries", "syria_adm.gpkg")

OUTPUT_DIR = os.path.join("data", "processed", "spatial_pilot", "2023_02")

# Grid parameters
TRANSFORM_H21 = from_bounds(30.0, 30.0, 40.0, 40.0, 2400, 2400)
TRANSFORM_H22 = from_bounds(40.0, 30.0, 50.0, 40.0, 2400, 2400)


def run_pilot():
    # Refuse to reuse a populated output directory; CSV/GPKG/JSON writers below
    # would otherwise replace existing evidence on a second execution.
    if os.path.exists(OUTPUT_DIR):
        if not os.path.isdir(OUTPUT_DIR):
            raise SystemExit(
                f"BLOCKED: Output path exists and is not a directory: {OUTPUT_DIR}"
            )
        existing_items = os.listdir(OUTPUT_DIR)
        if existing_items:
            raise SystemExit(
                f"BLOCKED: Output directory already contains entries: {existing_items}. "
                "Overwrite prohibited."
            )
    else:
        os.makedirs(OUTPUT_DIR, exist_ok=False)

    print("=== Starting Phase 4B February 2023 Spatial Processing Pilot ===")
    assert os.path.exists(INPUT_H21), f"Missing h21 granule: {INPUT_H21}"
    assert os.path.exists(INPUT_H22), f"Missing h22 granule: {INPUT_H22}"
    assert os.path.exists(ADM_GPKG), f"Missing boundary dataset: {ADM_GPKG}"

    # Load boundaries
    gdf_adm1 = gpd.read_file(ADM_GPKG, layer="adm1_governorates")
    gpd.read_file(ADM_GPKG, layer="adm0_national")
    print(f"Loaded {len(gdf_adm1)} governorates from {ADM_GPKG} (CRS: {gdf_adm1.crs}).")
    assert len(gdf_adm1) == 14, f"Expected 14 governorates, found {len(gdf_adm1)}"
    assert gdf_adm1["adm1_pcode"].nunique() == 14, "Governorate pcodes are not unique!"

    # Read February 2023 rasters
    print("Reading February 2023 rasters (h21v05 and h22v05)...")
    with h5py.File(INPUT_H21, "r") as h21, h5py.File(INPUT_H22, "r") as h22:
        df21 = h21["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
        df22 = h22["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]

        rad_21 = df21["AllAngle_Composite_Snow_Free"][:]
        q_21 = df21["AllAngle_Composite_Snow_Free_Quality"][:]
        num_21 = df21["AllAngle_Composite_Snow_Free_Num"][:]
        lwm_21 = df21["Land_Water_Mask"][:]

        rad_22 = df22["AllAngle_Composite_Snow_Free"][:]
        q_22 = df22["AllAngle_Composite_Snow_Free_Quality"][:]
        num_22 = df22["AllAngle_Composite_Snow_Free_Num"][:]
        lwm_22 = df22["Land_Water_Mask"][:]

    metrics_rows = []
    quality_rows = []
    lwm_rows = []

    total_pixels_all_govs = 0
    total_valid_pixels_all_govs = 0
    total_fill_pixels_all_govs = 0

    for idx, row in gdf_adm1.iterrows():
        pcode = row["adm1_pcode"]
        name_en = row["adm1_name"]
        name_ar = row.get("adm1_name1", "")
        geom = [row.geometry]

        # Rasterize on both tiles using center-pixel inclusion (all_touched=False)
        m_21 = rasterio.features.rasterize(
            geom,
            out_shape=(2400, 2400),
            transform=TRANSFORM_H21,
            all_touched=False,
            fill=0,
            default_value=1,
        ).astype(bool)
        m_22 = rasterio.features.rasterize(
            geom,
            out_shape=(2400, 2400),
            transform=TRANSFORM_H22,
            all_touched=False,
            fill=0,
            default_value=1,
        ).astype(bool)

        c_21 = int(m_21.sum())
        c_22 = int(m_22.sum())

        rad_cells = np.concatenate([rad_21[m_21], rad_22[m_22]])
        q_cells = np.concatenate([q_21[m_21], q_22[m_22]])
        num_cells = np.concatenate([num_21[m_21], num_22[m_22]])
        lwm_cells = np.concatenate([lwm_21[m_21], lwm_22[m_22]])

        tot_c = len(rad_cells)
        assert tot_c == c_21 + c_22, f"Cell count mismatch: {tot_c} != {c_21} + {c_22}"

        # Radiance checks
        fill_mask = (rad_cells == np.float32(-999.9)) | (~np.isfinite(rad_cells))
        fill_c = int(fill_mask.sum())
        valid_mask = ~fill_mask
        valid_c = int(valid_mask.sum())
        valid_rad = rad_cells[valid_mask]

        valid_pct = round(valid_c / tot_c * 100.0, 4) if tot_c > 0 else 0.0

        if valid_c > 0:
            mean_r = round(float(valid_rad.mean()), 4)
            med_r = round(float(np.median(valid_rad)), 4)
            p25_r = round(float(np.percentile(valid_rad, 25)), 4)
            p75_r = round(float(np.percentile(valid_rad, 75)), 4)
            p95_r = round(float(np.percentile(valid_rad, 95)), 4)
            p99_r = round(float(np.percentile(valid_rad, 99)), 4)
            max_r = round(float(valid_rad.max()), 4)
        else:
            mean_r = med_r = p25_r = p75_r = p95_r = p99_r = max_r = None

        total_pixels_all_govs += tot_c
        total_valid_pixels_all_govs += valid_c
        total_fill_pixels_all_govs += fill_c

        # 1. Radiance Metrics Record
        metrics_rows.append(
            {
                "adm1_pcode": pcode,
                "governorate_en": name_en,
                "governorate_ar": name_ar,
                "total_pixels": tot_c,
                "valid_pixels": valid_c,
                "fill_pixels": fill_c,
                "valid_coverage_pct": valid_pct,
                "mean_radiance": mean_r,
                "median_radiance": med_r,
                "p25_radiance": p25_r,
                "p75_radiance": p75_r,
                "p95_radiance": p95_r,
                "p99_radiance": p99_r,
                "max_radiance": max_r,
                "h21_pixels_included": c_21,
                "h22_pixels_included": c_22,
            }
        )

        # 2. Quality & Observation Record
        q0_all = int((q_cells == 0).sum())
        q1_all = int((q_cells == 1).sum())
        q2_all = int((q_cells == 2).sum())
        q255_all = int((q_cells == 255).sum())

        q_valid = q_cells[valid_mask]
        q0_val = int((q_valid == 0).sum())
        q1_val = int((q_valid == 1).sum())
        q2_val = int((q_valid == 2).sum())

        num_in_val = num_cells[valid_mask]
        num_zero_total = int((num_cells == 0).sum())
        num_fill_total = int((num_cells == 65535).sum())
        int((num_in_val > 0).sum())

        if len(num_in_val) > 0:
            num_min = int(num_in_val.min())
            num_med = float(np.median(num_in_val))
            num_mean = round(float(num_in_val.mean()), 2)
            num_max = int(num_in_val.max())
        else:
            num_min = num_med = num_mean = num_max = 0

        quality_rows.append(
            {
                "adm1_pcode": pcode,
                "governorate_en": name_en,
                "total_pixels": tot_c,
                "valid_radiance_pixels": valid_c,
                "q0_count_all": q0_all,
                "q0_pct_all": round(q0_all / tot_c * 100.0, 2),
                "q1_count_all": q1_all,
                "q1_pct_all": round(q1_all / tot_c * 100.0, 2),
                "q2_count_all": q2_all,
                "q2_pct_all": round(q2_all / tot_c * 100.0, 2),
                "q255_count_all": q255_all,
                "q0_count_valid_rad": q0_val,
                "q0_pct_valid_rad": round(q0_val / valid_c * 100.0, 2)
                if valid_c > 0
                else 0.0,
                "q1_count_valid_rad": q1_val,
                "q1_pct_valid_rad": round(q1_val / valid_c * 100.0, 2)
                if valid_c > 0
                else 0.0,
                "q2_count_valid_rad": q2_val,
                "q2_pct_valid_rad": round(q2_val / valid_c * 100.0, 2)
                if valid_c > 0
                else 0.0,
                "num_min": num_min,
                "num_median": num_med,
                "num_mean": num_mean,
                "num_max": num_max,
                "num_zero_count": num_zero_total,
                "num_zero_pct": round(num_zero_total / tot_c * 100.0, 2),
                "num_fill_count": num_fill_total,
            }
        )

        # 3. Land-Water Mask Record
        c0 = int((lwm_cells == 0).sum())
        c1 = int((lwm_cells == 1).sum())
        c2 = int((lwm_cells == 2).sum())
        c3 = int((lwm_cells == 3).sum())
        c5 = int((lwm_cells == 5).sum())
        c255 = int((lwm_cells == 255).sum())

        lwm_rows.append(
            {
                "adm1_pcode": pcode,
                "governorate_en": name_en,
                "total_pixels": tot_c,
                "class_0_land_desert_count": c0,
                "class_0_land_desert_pct": round(c0 / tot_c * 100.0, 2),
                "class_1_land_no_desert_count": c1,
                "class_1_land_no_desert_pct": round(c1 / tot_c * 100.0, 2),
                "class_2_inland_water_count": c2,
                "class_2_inland_water_pct": round(c2 / tot_c * 100.0, 2),
                "class_3_sea_water_count": c3,
                "class_3_sea_water_pct": round(c3 / tot_c * 100.0, 2),
                "class_5_coastal_count": c5,
                "class_5_coastal_pct": round(c5 / tot_c * 100.0, 2),
                "class_255_fill_count": c255,
                "class_255_fill_pct": round(c255 / tot_c * 100.0, 2),
                "land_classes_0_1_count": c0 + c1,
                "land_classes_0_1_pct": round((c0 + c1) / tot_c * 100.0, 2),
                "coastal_class_5_count": c5,
                "coastal_class_5_pct": round(c5 / tot_c * 100.0, 2),
                "water_classes_2_3_count": c2 + c3,
                "water_classes_2_3_pct": round((c2 + c3) / tot_c * 100.0, 2),
            }
        )

    # Save CSVs
    df_metrics = pd.DataFrame(metrics_rows)
    df_quality = pd.DataFrame(quality_rows)
    df_lwm = pd.DataFrame(lwm_rows)

    path_metrics = os.path.join(OUTPUT_DIR, "governorate_metrics_2023_02.csv")
    path_quality = os.path.join(OUTPUT_DIR, "governorate_quality_2023_02.csv")
    path_lwm = os.path.join(OUTPUT_DIR, "governorate_land_water_2023_02.csv")

    df_metrics.to_csv(path_metrics, index=False, encoding="utf-8")
    df_quality.to_csv(path_quality, index=False, encoding="utf-8")
    df_lwm.to_csv(path_lwm, index=False, encoding="utf-8")
    print(f"CSVs written to {OUTPUT_DIR}")

    # Build GeoPackage
    gdf_out = gdf_adm1.copy()
    gdf_out = gdf_out.merge(
        df_metrics[
            [
                "adm1_pcode",
                "total_pixels",
                "valid_pixels",
                "fill_pixels",
                "valid_coverage_pct",
                "mean_radiance",
                "median_radiance",
                "p25_radiance",
                "p75_radiance",
                "p95_radiance",
                "p99_radiance",
                "max_radiance",
            ]
        ],
        on="adm1_pcode",
    )
    gdf_out = gdf_out.merge(
        df_quality[
            [
                "adm1_pcode",
                "q0_pct_all",
                "q1_pct_all",
                "q2_pct_all",
                "num_mean",
                "num_median",
            ]
        ],
        on="adm1_pcode",
    )
    gdf_out = gdf_out.merge(
        df_lwm[
            [
                "adm1_pcode",
                "land_classes_0_1_pct",
                "water_classes_2_3_pct",
                "coastal_class_5_pct",
            ]
        ],
        on="adm1_pcode",
    )

    # Rename columns to standard concise attributes for GPKG
    rename_cols = {
        "valid_coverage_pct": "valid_pct",
        "mean_radiance": "mean_rad",
        "median_radiance": "median_rad",
        "p25_radiance": "p25_rad",
        "p75_radiance": "p75_rad",
        "p95_radiance": "p95_rad",
        "p99_radiance": "p99_rad",
        "max_radiance": "max_rad",
        "q0_pct_all": "q0_pct",
        "q1_pct_all": "q1_pct",
        "q2_pct_all": "q2_pct",
    }
    gdf_out.rename(columns=rename_cols, inplace=True)

    keep_cols = [
        "adm1_pcode",
        "governorate_en",
        "governorate_ar",
        "area_sqkm",
        "total_pixels",
        "valid_pixels",
        "fill_pixels",
        "valid_pct",
        "mean_rad",
        "median_rad",
        "p25_rad",
        "p75_rad",
        "p95_rad",
        "p99_rad",
        "max_rad",
        "q0_pct",
        "q1_pct",
        "q2_pct",
        "num_mean",
        "num_median",
        "land_classes_0_1_pct",
        "water_classes_2_3_pct",
        "coastal_class_5_pct",
        "geometry",
    ]
    # Handle column names if governorate_en/ar were not originally in gdf_adm1
    if "adm1_name" in gdf_out.columns and "governorate_en" not in gdf_out.columns:
        gdf_out["governorate_en"] = gdf_out["adm1_name"]
    if "adm1_name1" in gdf_out.columns and "governorate_ar" not in gdf_out.columns:
        gdf_out["governorate_ar"] = gdf_out["adm1_name1"]

    cols_to_use = [c for c in keep_cols if c in gdf_out.columns]
    gdf_out = gdf_out[cols_to_use]

    path_gpkg = os.path.join(OUTPUT_DIR, "governorates_2023_02.gpkg")
    gdf_out.to_file(path_gpkg, layer="governorates_2023_02", driver="GPKG")
    print(f"GeoPackage written to {path_gpkg}")

    # Summary JSON
    summary_data = {
        "pilot_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "phase": "4B February 2023 Spatial Processing Pilot",
        "month": "2023-02",
        "tiles_processed": ["h21v05", "h22v05"],
        "governorates_processed": len(df_metrics),
        "total_included_syria_pixels": total_pixels_all_govs,
        "total_valid_radiance_pixels": total_valid_pixels_all_govs,
        "total_fill_pixels": total_fill_pixels_all_govs,
        "syria_national_coverage_pct": round(
            total_valid_pixels_all_govs / total_pixels_all_govs * 100.0, 4
        ),
        "deliverables": [
            "governorate_metrics_2023_02.csv",
            "governorate_quality_2023_02.csv",
            "governorate_land_water_2023_02.csv",
            "governorates_2023_02.gpkg",
        ],
    }
    with open(
        os.path.join(OUTPUT_DIR, "phase_4b_summary.json"), "w", encoding="utf-8"
    ) as f:
        json.dump(summary_data, f, indent=2)
    print("phase_4b_summary.json written.")


if __name__ == "__main__":
    run_pilot()
