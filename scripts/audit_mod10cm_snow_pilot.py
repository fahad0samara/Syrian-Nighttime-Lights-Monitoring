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
RAW = ROOT / "data" / "raw" / "snow" / "mod10cm_pilot"
BOUNDARY = ROOT / "data" / "processed" / "boundaries" / "syria_adm.gpkg"
OUT = ROOT / "data" / "readiness" / "project_closure_2026_11"
DOI = "10.5067/MODIS/MOD10CM.061"
DATE = "2024-02"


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


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    out_csv = OUT / "mod10cm_snow_pilot_2024_02_syria_governorates.csv"
    out_json = OUT / "mod10cm_snow_pilot_2024_02_syria_summary.json"
    if out_csv.exists() or out_json.exists():
        raise SystemExit("Refusing to overwrite existing MOD10CM snow-pilot evidence.")

    files = list(RAW.glob("MOD10CM.A2024032.061.*.hdf"))
    if len(files) != 1:
        raise SystemExit(
            f"Expected one February 2024 MOD10CM granule; found {len(files)}."
        )
    path = files[0]
    hdf = SD(str(path), SDC.READ)
    attrs = hdf.attributes()
    struct = decode(attrs["StructMetadata.0"])
    core = decode(attrs["CoreMetadata.0"])
    ul = re.search(r"UpperLeftPointMtrs=\(([-0-9.]+),([-0-9.]+)\)", struct)
    lr = re.search(r"LowerRightMtrs=\(([-0-9.]+),([-0-9.]+)\)", struct)
    if not ul or not lr:
        raise ValueError("Could not parse MOD10CM global grid bounds.")
    xmin, ymax = float(ul.group(1)) / 1e6, float(ul.group(2)) / 1e6
    xmax, ymin = float(lr.group(1)) / 1e6, float(lr.group(2)) / 1e6
    snow_sds = hdf.select("Snow_Cover_Monthly_CMG")
    qa_sds = hdf.select("Snow_Spatial_QA")
    snow = snow_sds.get()
    qa = qa_sds.get()
    snow_attrs = snow_sds.attributes()
    qa_attrs = qa_sds.attributes()
    transform = from_bounds(xmin, ymin, xmax, ymax, snow.shape[1], snow.shape[0])

    gdf = gpd.read_file(BOUNDARY, layer="adm1_governorates").to_crs("EPSG:4326")
    gov_rows = []
    for row in gdf.sort_values("adm1_pcode").itertuples():
        mask = rasterize(
            [(row.geometry, 1)],
            out_shape=snow.shape,
            transform=transform,
            fill=0,
            all_touched=False,
            dtype="uint8",
        ).astype(bool)
        footprint = int(mask.sum())
        if not footprint:
            raise RuntimeError(f"No MOD10CM grid cells intersect {row.adm1_pcode}.")
        local_snow = snow[mask]
        local_qa = qa[mask]
        valid_snow = (local_snow >= 0) & (local_snow <= 100)
        qa0 = valid_snow & (local_qa == 0)
        qa01 = valid_snow & (local_qa <= 1) & (local_qa >= 0)
        snow_qa0 = qa0 & (local_snow > 0)
        snow_qa01 = qa01 & (local_snow > 0)

        rows, cols = np.where(mask)
        lat_centres = ymax - (rows + 0.5) * 0.05
        weights = np.cos(np.deg2rad(lat_centres))
        values_qa0 = local_snow[qa0].astype(float)
        # Recover pixel weights for valid cells using the original row indices.
        qa0_positions = np.where(qa0)[0]
        qa01_positions = np.where(qa01)[0]
        qa0_weights = weights[qa0_positions]
        qa01_weights = weights[qa01_positions]
        mean_qa0 = (
            float(np.average(values_qa0, weights=qa0_weights))
            if values_qa0.size
            else None
        )
        mean_qa01 = (
            float(np.average(local_snow[qa01].astype(float), weights=qa01_weights))
            if qa01_positions.size
            else None
        )
        gov_rows.append(
            {
                "month": DATE,
                "adm1_pcode": row.adm1_pcode,
                "governorate_en": row.adm1_name,
                "footprint_cells": footprint,
                "valid_snow_cells": int(valid_snow.sum()),
                "qa0_good_cells": int(qa0.sum()),
                "qa1_other_quality_cells": int((valid_snow & (local_qa == 1)).sum()),
                "qa0_coverage_pct": 100 * int(qa0.sum()) / footprint,
                "qa01_coverage_pct": 100 * int(qa01.sum()) / footprint,
                "snow_cells_qa0": int(snow_qa0.sum()),
                "snow_cells_qa01": int(snow_qa01.sum()),
                "snow_cell_share_qa0_pct": 100 * int(snow_qa0.sum()) / int(qa0.sum())
                if qa0.any()
                else None,
                "snow_cell_share_qa01_pct": 100 * int(snow_qa01.sum()) / int(qa01.sum())
                if qa01.any()
                else None,
                "area_weighted_mean_snow_cover_pct_qa0": mean_qa0,
                "area_weighted_mean_snow_cover_pct_qa01": mean_qa01,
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
        )

    with out_csv.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(gov_rows[0]))
        writer.writeheader()
        writer.writerows(gov_rows)

    summary = {
        "product": "NASA MODIS/Terra MOD10CM Collection 6.1",
        "dataset_doi": DOI,
        "month": DATE,
        "granule": {
            "file": str(path.relative_to(ROOT)),
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            "production_datetime": extract_core_value(core, "PRODUCTIONDATETIME"),
            "local_version_id": extract_core_value(core, "LOCALVERSIONID"),
            "reprocessing_actual": extract_core_value(core, "REPROCESSINGACTUAL"),
            "science_quality_flag": extract_core_value(core, "SCIENCEQUALITYFLAG"),
            "automatic_quality_flag": extract_core_value(core, "AUTOMATICQUALITYFLAG"),
            "snow_valid_range": snow_attrs.get("valid_range"),
            "snow_fill": snow_attrs.get("_FillValue"),
            "snow_key": snow_attrs.get("Key"),
            "spatial_qa_valid_range": qa_attrs.get("valid_range"),
            "spatial_qa_fill": qa_attrs.get("_FillValue"),
            "spatial_qa_key": qa_attrs.get("Key"),
            "grid_shape": list(snow.shape),
            "grid_resolution_degrees": [0.05, 0.05],
            "grid_bounds_degrees": [xmin, ymin, xmax, ymax],
        },
        "governorates": len(gov_rows),
        "syria_footprint_cells": sum(r["footprint_cells"] for r in gov_rows),
        "syria_qa0_good_cells": sum(r["qa0_good_cells"] for r in gov_rows),
        "syria_qa01_cells": sum(
            r["qa0_good_cells"] + r["qa1_other_quality_cells"] for r in gov_rows
        ),
        "syria_snow_cells_qa0": sum(r["snow_cells_qa0"] for r in gov_rows),
        "syria_snow_cells_qa01": sum(r["snow_cells_qa01"] for r in gov_rows),
        "syria_cloud_code_250": sum(r["cloud_code_250"] for r in gov_rows),
        "quality_policy": "Snow_Cover_Monthly_CMG values 0-100 are snow-cover percentage; QA 0 is good quality and QA 1 is other quality. QA0 is primary; QA0+QA1 is a sensitivity population. Night=211, cloud=250, no decision=253, water=254 and fill=255 are excluded.",
        "area_weighting": "Approximate cell-area weighting by cos(latitude) for the 0.05-degree geographic grid; governorate boundaries are rasterized by pixel center.",
        "limitations": [
            "One monthly pilot (2024-02) only; it does not yet provide the 29-month series.",
            "MOD10CM is a MODIS/Terra monthly product, independent of VIIRS VNP46A3 but not independent of MODIS daily snow retrieval algorithms.",
            "The monthly 0.05-degree grid is approximately 5 km and can under-represent small governorates or localized mountain snow.",
            "Snow_Spatial_QA=1 is retained only in a sensitivity population; QA0 is the primary population.",
            "The granule's science quality flag must be preserved; no snow correction was applied to VNP46A3.",
        ],
        "outputs": [str(out_csv.relative_to(ROOT)), str(out_json.relative_to(ROOT))],
        "raw_mod10cm_modified": False,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
    }
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "month": DATE,
                "governorates": len(gov_rows),
                "footprint_cells": summary["syria_footprint_cells"],
                "qa0_good_cells": summary["syria_qa0_good_cells"],
                "snow_cells_qa0": summary["syria_snow_cells_qa0"],
                "area_weighted_mean_snow_cover_qa0": float(
                    np.average(
                        [
                            r["area_weighted_mean_snow_cover_pct_qa0"]
                            for r in gov_rows
                            if r["area_weighted_mean_snow_cover_pct_qa0"] is not None
                        ],
                        weights=[
                            r["qa0_good_cells"]
                            for r in gov_rows
                            if r["area_weighted_mean_snow_cover_pct_qa0"] is not None
                        ],
                    )
                ),
                "outputs": summary["outputs"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
