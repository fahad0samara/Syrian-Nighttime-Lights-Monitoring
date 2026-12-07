from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

import geopandas as gpd
import numpy as np
from pyhdf.SD import SD, SDC
from rasterio.features import rasterize
from rasterio.transform import from_bounds

ROOT = Path(__file__).resolve().parents[1]
SERIES_MANIFEST = (
    ROOT
    / "data"
    / "raw"
    / "snow"
    / "mod10cm_monthly_2023_2025"
    / "series_manifest.json"
)
BOUNDARY = ROOT / "data" / "processed" / "boundaries" / "syria_adm.gpkg"
OUT = ROOT / "data" / "readiness" / "project_closure_2026_11"
DOI = "10.5067/MODIS/MOD10CM.061"
EXPECTED_MONTHS = 29
GRID_SHAPE = (3600, 7200)
GRID_BOUNDS = (-180.0, -90.0, 180.0, 90.0)
GRID_RESOLUTION = 0.05


def decode(value) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def extract_core_value(core: str, object_name: str):
    match = re.search(
        rf"OBJECT\s*=\s*{re.escape(object_name)}.*?VALUE\s*=\s*([^\r\n]+)",
        core,
        flags=re.DOTALL,
    )
    return match.group(1).strip().strip('"') if match else None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_governorate_indices():
    gdf = gpd.read_file(BOUNDARY, layer="adm1_governorates").to_crs("EPSG:4326")
    transform = from_bounds(*GRID_BOUNDS, GRID_SHAPE[1], GRID_SHAPE[0])
    indices = {}
    for row in gdf.sort_values("adm1_pcode").itertuples():
        mask = rasterize(
            [(row.geometry, 1)],
            out_shape=GRID_SHAPE,
            transform=transform,
            fill=0,
            all_touched=False,
            dtype="uint8",
        ).astype(bool)
        rows, cols = np.where(mask)
        if rows.size == 0:
            raise RuntimeError(f"No MOD10CM grid cells intersect {row.adm1_pcode}.")
        lat_centres = GRID_BOUNDS[3] - (rows + 0.5) * GRID_RESOLUTION
        weights = np.cos(np.deg2rad(lat_centres))
        indices[row.adm1_pcode] = {
            "name": row.adm1_name,
            "rows": rows,
            "cols": cols,
            "weights": weights,
            "footprint_cells": int(rows.size),
        }
    if len(indices) != 14:
        raise RuntimeError(f"Expected 14 governorates; found {len(indices)}.")
    return indices


def weighted_mean(values: np.ndarray, weights: np.ndarray):
    return (
        float(np.average(values.astype(float), weights=weights))
        if values.size
        else None
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    gov_csv = OUT / "mod10cm_snow_2023_01_2025_05_governorates.csv"
    month_csv = OUT / "mod10cm_snow_2023_01_2025_05_monthly_summary.csv"
    summary_json = OUT / "mod10cm_snow_2023_01_2025_05_summary.json"
    if any(path.exists() for path in (gov_csv, month_csv, summary_json)):
        raise SystemExit(
            "Refusing to overwrite existing MOD10CM 29-month audit outputs."
        )

    manifest = json.loads(SERIES_MANIFEST.read_text(encoding="utf-8"))
    granules = manifest["granules"]
    months = [record["month"] for record in granules]
    if len(granules) != EXPECTED_MONTHS or len(set(months)) != EXPECTED_MONTHS:
        raise RuntimeError(
            f"Expected {EXPECTED_MONTHS} unique months; found {len(granules)} granules."
        )
    if months[0] != "2023-01" or months[-1] != "2025-05":
        raise RuntimeError(f"Unexpected series bounds: {months[0]} to {months[-1]}.")

    gov_indices = build_governorate_indices()
    gov_rows = []
    month_rows = []
    file_metadata = []

    for record in granules:
        month = record["month"]
        path = ROOT / record["file"]
        if not path.is_file():
            raise FileNotFoundError(path)
        digest = sha256_file(path)
        if digest != record["sha256"] or path.stat().st_size != record["size_bytes"]:
            raise RuntimeError(f"Manifest hash/size mismatch for {path.name}")
        with path.open("rb") as stream:
            signature = stream.read(4)
        if signature != bytes.fromhex("0e031301"):
            raise RuntimeError(
                f"Unexpected HDF4 signature for {path.name}: {signature.hex()}"
            )

        hdf = SD(str(path), SDC.READ)
        global_attrs = hdf.attributes()
        core = decode(global_attrs["CoreMetadata.0"])
        snow_sds = hdf.select("Snow_Cover_Monthly_CMG")
        qa_sds = hdf.select("Snow_Spatial_QA")
        snow = snow_sds.get()
        qa = qa_sds.get()
        snow_attrs = snow_sds.attributes()
        qa_attrs = qa_sds.attributes()
        if snow.shape != GRID_SHAPE or qa.shape != GRID_SHAPE:
            raise RuntimeError(f"Unexpected MOD10CM grid shape in {path.name}")

        month_gov_rows = []
        month_qa0_weighted_sum = 0.0
        month_qa0_weight_sum = 0.0
        month_qa01_weighted_sum = 0.0
        month_qa01_weight_sum = 0.0
        totals = {
            "footprint_cells": 0,
            "qa0_good_cells": 0,
            "qa1_other_quality_cells": 0,
            "snow_cells_qa0": 0,
            "snow_cells_qa01": 0,
            "cloud_code_250": 0,
            "night_code_211": 0,
            "no_decision_code_253": 0,
            "water_code_254": 0,
            "fill_code_255": 0,
        }

        for pcode, index in gov_indices.items():
            rows = index["rows"]
            cols = index["cols"]
            weights = index["weights"]
            local_snow = snow[rows, cols]
            local_qa = qa[rows, cols]
            valid_snow = (local_snow >= 0) & (local_snow <= 100)
            qa0 = valid_snow & (local_qa == 0)
            qa1 = valid_snow & (local_qa == 1)
            qa01 = qa0 | qa1
            snow_qa0 = qa0 & (local_snow > 0)
            snow_qa01 = qa01 & (local_snow > 0)
            qa0_weights = weights[qa0]
            qa01_weights = weights[qa01]
            qa0_values = local_snow[qa0].astype(float)
            qa01_values = local_snow[qa01].astype(float)
            qa0_weighted_sum = float(np.sum(qa0_values * qa0_weights))
            qa0_weight_sum = float(qa0_weights.sum())
            qa01_weighted_sum = float(np.sum(qa01_values * qa01_weights))
            qa01_weight_sum = float(qa01_weights.sum())
            row = {
                "month": month,
                "adm1_pcode": pcode,
                "governorate_en": index["name"],
                "footprint_cells": index["footprint_cells"],
                "valid_snow_cells": int(valid_snow.sum()),
                "qa0_good_cells": int(qa0.sum()),
                "qa1_other_quality_cells": int(qa1.sum()),
                "qa0_coverage_pct": 100 * int(qa0.sum()) / index["footprint_cells"],
                "qa01_coverage_pct": 100 * int(qa01.sum()) / index["footprint_cells"],
                "snow_cells_qa0": int(snow_qa0.sum()),
                "snow_cells_qa01": int(snow_qa01.sum()),
                "snow_cell_share_qa0_pct": 100 * int(snow_qa0.sum()) / int(qa0.sum())
                if qa0.any()
                else None,
                "snow_cell_share_qa01_pct": 100 * int(snow_qa01.sum()) / int(qa01.sum())
                if qa01.any()
                else None,
                "area_weighted_mean_snow_cover_pct_qa0": qa0_weighted_sum
                / qa0_weight_sum
                if qa0_weight_sum
                else None,
                "area_weighted_mean_snow_cover_pct_qa01": qa01_weighted_sum
                / qa01_weight_sum
                if qa01_weight_sum
                else None,
                "mean_snow_cover_pct_among_snow_cells_qa0": float(
                    local_snow[snow_qa0].mean()
                )
                if snow_qa0.any()
                else None,
                "cloud_code_250": int((local_snow == 250).sum()),
                "night_code_211": int((local_snow == 211).sum()),
                "no_decision_code_253": int((local_snow == 253).sum()),
                "water_code_254": int((local_snow == 254).sum()),
                "fill_code_255": int((local_snow == 255).sum()),
            }
            month_gov_rows.append(row)
            gov_rows.append(row)
            for key in totals:
                totals[key] += row[key]
            month_qa0_weighted_sum += qa0_weighted_sum
            month_qa0_weight_sum += qa0_weight_sum
            month_qa01_weighted_sum += qa01_weighted_sum
            month_qa01_weight_sum += qa01_weight_sum

        month_rows.append(
            {
                "month": month,
                "footprint_cells": totals["footprint_cells"],
                "qa0_good_cells": totals["qa0_good_cells"],
                "qa1_other_quality_cells": totals["qa1_other_quality_cells"],
                "qa0_coverage_pct": 100
                * totals["qa0_good_cells"]
                / totals["footprint_cells"],
                "qa01_coverage_pct": 100
                * (totals["qa0_good_cells"] + totals["qa1_other_quality_cells"])
                / totals["footprint_cells"],
                "snow_cells_qa0": totals["snow_cells_qa0"],
                "snow_cells_qa01": totals["snow_cells_qa01"],
                "snow_cell_share_qa0_pct": 100
                * totals["snow_cells_qa0"]
                / totals["qa0_good_cells"]
                if totals["qa0_good_cells"]
                else None,
                "snow_cell_share_qa01_pct": 100
                * totals["snow_cells_qa01"]
                / (totals["qa0_good_cells"] + totals["qa1_other_quality_cells"])
                if (totals["qa0_good_cells"] + totals["qa1_other_quality_cells"])
                else None,
                "area_weighted_mean_snow_cover_pct_qa0": month_qa0_weighted_sum
                / month_qa0_weight_sum
                if month_qa0_weight_sum
                else None,
                "area_weighted_mean_snow_cover_pct_qa01": month_qa01_weighted_sum
                / month_qa01_weight_sum
                if month_qa01_weight_sum
                else None,
                "cloud_code_250": totals["cloud_code_250"],
                "night_code_211": totals["night_code_211"],
                "no_decision_code_253": totals["no_decision_code_253"],
                "water_code_254": totals["water_code_254"],
                "fill_code_255": totals["fill_code_255"],
                "science_quality_flag": extract_core_value(core, "SCIENCEQUALITYFLAG"),
                "automatic_quality_flag": extract_core_value(
                    core, "AUTOMATICQUALITYFLAG"
                ),
                "reprocessing_actual": extract_core_value(core, "REPROCESSINGACTUAL"),
                "production_datetime": extract_core_value(core, "PRODUCTIONDATETIME"),
                "local_version_id": extract_core_value(core, "LOCALVERSIONID"),
                "granule_title": record["granule_title"],
                "sha256": digest,
            }
        )
        file_metadata.append(
            {
                "month": month,
                "granule_title": record["granule_title"],
                "file": record["file"],
                "size_bytes": path.stat().st_size,
                "sha256": digest,
                "science_quality_flag": extract_core_value(core, "SCIENCEQUALITYFLAG"),
                "automatic_quality_flag": extract_core_value(
                    core, "AUTOMATICQUALITYFLAG"
                ),
                "reprocessing_actual": extract_core_value(core, "REPROCESSINGACTUAL"),
                "production_datetime": extract_core_value(core, "PRODUCTIONDATETIME"),
                "local_version_id": extract_core_value(core, "LOCALVERSIONID"),
                "snow_valid_range": snow_attrs.get("valid_range"),
                "snow_fill": snow_attrs.get("_FillValue"),
                "snow_key": snow_attrs.get("Key"),
                "spatial_qa_valid_range": qa_attrs.get("valid_range"),
                "spatial_qa_fill": qa_attrs.get("_FillValue"),
                "spatial_qa_key": qa_attrs.get("Key"),
            }
        )
        hdf.end()

    if len(gov_rows) != EXPECTED_MONTHS * 14 or len(month_rows) != EXPECTED_MONTHS:
        raise RuntimeError("Unexpected row counts in MOD10CM monthly audit.")

    for output, rows in ((gov_csv, gov_rows), (month_csv, month_rows)):
        with output.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    summary = {
        "product": "NASA MODIS/Terra MOD10CM Collection 6.1",
        "dataset_doi": DOI,
        "month_start": months[0],
        "month_end": months[-1],
        "expected_month_count": EXPECTED_MONTHS,
        "processed_month_count": len(month_rows),
        "missing_months": [],
        "governorates": 14,
        "governorate_month_rows": len(gov_rows),
        "syria_footprint_cells": sum(
            index["footprint_cells"] for index in gov_indices.values()
        ),
        "science_quality_flags": sorted(
            {item["science_quality_flag"] for item in file_metadata}
        ),
        "automatic_quality_flags": sorted(
            {item["automatic_quality_flag"] for item in file_metadata}
        ),
        "reprocessing_actual_values": sorted(
            {item["reprocessing_actual"] for item in file_metadata}
        ),
        "area_weighting": "Approximate cell-area weighting by cos(latitude) on the 0.05-degree geographic grid; governorate boundaries are rasterized by pixel center.",
        "quality_policy": "Snow_Cover_Monthly_CMG 0-100 values are monthly mean snow-cover percentage; QA 0 is good quality and QA 1 is other quality. QA0 is primary; QA0+QA1 is a sensitivity population. Night=211, cloud=250, no decision=253, water=254 and fill=255 are excluded.",
        "interpretation_limits": [
            "MOD10CM is a MODIS/Terra monthly product derived from daily MOD10C1 observations; it is independent of VIIRS VNP46A3 but not independent of the MODIS daily snow retrieval algorithm.",
            "The 0.05-degree grid is approximately 5 km. Small governorates such as Damascus and Quneitra have few grid cells, so local mountain snow may be under-represented.",
            "Snow_Spatial_QA=1 is retained only in the sensitivity population; QA0 is the primary population.",
            "Granules carry their own science/automatic QA metadata; the series includes ScienceQualityFlag and AutomaticQualityFlag values without interpreting them as a full independent validation.",
            "This product is a monthly cross-product screen, not ground truth and not a pixel-level correction for VNP46A3.",
            "No VNP46A3 Snow-Free or Snow-Covered composite was modified; no snow correction was applied.",
        ],
        "granules": file_metadata,
        "outputs": [
            str(gov_csv.relative_to(ROOT)),
            str(month_csv.relative_to(ROOT)),
            str(summary_json.relative_to(ROOT)),
        ],
        "raw_mod10cm_modified": False,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
        "license_or_terms_accepted_by_assistant": False,
        "new_account_created": False,
    }
    summary_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "processed_months": len(month_rows),
                "governorate_month_rows": len(gov_rows),
                "missing_months": summary["missing_months"],
                "science_quality_flags": summary["science_quality_flags"],
                "automatic_quality_flags": summary["automatic_quality_flags"],
                "monthly_snow_summary": [
                    {
                        "month": row["month"],
                        "area_weighted_mean_snow_cover_pct_qa0": row[
                            "area_weighted_mean_snow_cover_pct_qa0"
                        ],
                        "snow_cell_share_qa0_pct": row["snow_cell_share_qa0_pct"],
                        "qa0_coverage_pct": row["qa0_coverage_pct"],
                    }
                    for row in month_rows
                ],
                "outputs": summary["outputs"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
