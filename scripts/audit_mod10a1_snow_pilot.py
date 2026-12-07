from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

import geopandas as gpd
from pyhdf.SD import SD, SDC
from rasterio.features import rasterize
from rasterio.transform import from_bounds

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "snow" / "mod10a1_pilot"
BOUNDARY = ROOT / "data" / "processed" / "boundaries" / "syria_adm.gpkg"
OUT = ROOT / "data" / "readiness" / "project_closure_2026_11"
DATE = "2024-02-13"
DOI = "10.5067/MODIS/MOD10A1.061"
TILES = ("h20v05", "h21v05")
PRODUCT_CRS = "+proj=sinu +R=6371007.181 +lon_0=0 +x_0=0 +y_0=0 +units=m +no_defs"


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


def parse_grid_bounds(struct_metadata: str):
    ul = re.search(r"UpperLeftPointMtrs=\(([-0-9.]+),([-0-9.]+)\)", struct_metadata)
    lr = re.search(r"LowerRightMtrs=\(([-0-9.]+),([-0-9.]+)\)", struct_metadata)
    if not ul or not lr:
        raise ValueError(
            "Could not parse MODIS sinusoidal bounds from StructMetadata.0"
        )
    return (
        float(ul.group(1)),
        float(lr.group(2)),
        float(lr.group(1)),
        float(ul.group(2)),
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    gov_csv = OUT / "mod10a1_snow_pilot_2024_02_13_syria_governorates.csv"
    summary_json = OUT / "mod10a1_snow_pilot_2024_02_13_syria_summary.json"
    if gov_csv.exists() or summary_json.exists():
        raise SystemExit("Refusing to overwrite existing MOD10A1 snow-pilot evidence.")

    gdf = gpd.read_file(BOUNDARY, layer="adm1_governorates").to_crs("EPSG:4326")
    gdf = gdf.to_crs(PRODUCT_CRS).sort_values("adm1_pcode")
    result = {
        row.adm1_pcode: {
            "date": DATE,
            "adm1_pcode": row.adm1_pcode,
            "governorate_en": row.adm1_name,
            "tiles_intersecting": [],
            "footprint_pixels": 0,
            "valid_ndsi_records": 0,
            "qa0_best_valid": 0,
            "qa1_good_valid": 0,
            "qa2_ok_valid": 0,
            "snow_pixels_qa0": 0,
            "snow_pixels_qa01": 0,
            "snow_pixels_qa012": 0,
            "strict_valid_qa01": 0,
            "strict_snow_pixels_qa01": 0,
            "snow_percent_sum_qa01": 0.0,
            "snow_flagged_bit0_water": 0,
            "snow_flagged_bit3_temp_height": 0,
            "snow_flagged_bit4_swir": 0,
            "snow_flagged_bit5_probably_cloudy": 0,
            "snow_flagged_bit6_probably_clear": 0,
            "snow_flagged_bit7_solar_zenith": 0,
        }
        for row in gdf.itertuples()
    }
    file_metadata = []

    for tile in TILES:
        matches = list(RAW.glob(f"MOD10A1.A2024044.{tile}.061.*.hdf"))
        if len(matches) != 1:
            raise SystemExit(
                f"Expected exactly one MOD10A1 granule for {tile}; found {len(matches)}."
            )
        path = matches[0]
        hdf = SD(str(path), SDC.READ)
        global_attrs = hdf.attributes()
        struct = decode(global_attrs["StructMetadata.0"])
        core = decode(global_attrs["CoreMetadata.0"])
        xmin, ymin, xmax, ymax = parse_grid_bounds(struct)
        shape = (2400, 2400)
        transform = from_bounds(xmin, ymin, xmax, ymax, shape[1], shape[0])
        masks = {
            row.adm1_pcode: rasterize(
                [(row.geometry, 1)],
                out_shape=shape,
                transform=transform,
                fill=0,
                all_touched=False,
                dtype="uint8",
            ).astype(bool)
            for row in gdf.itertuples()
        }

        snow = hdf.select("NDSI_Snow_Cover").get()
        basic_qa = hdf.select("NDSI_Snow_Cover_Basic_QA").get()
        flags = hdf.select("NDSI_Snow_Cover_Algorithm_Flags_QA").get()
        snow_attrs = hdf.select("NDSI_Snow_Cover").attributes()
        qa_attrs = hdf.select("NDSI_Snow_Cover_Basic_QA").attributes()
        flag_attrs = hdf.select("NDSI_Snow_Cover_Algorithm_Flags_QA").attributes()

        snow_fill = int(snow_attrs.get("_FillValue", 255))
        qa_fill = int(qa_attrs.get("_FillValue", 255))
        flag_fill = int(flag_attrs.get("_FillValue", 255))
        snow_valid_range = snow_attrs.get("valid_range", [0, 100])
        qa_valid_range = qa_attrs.get("valid_range", [0, 4])
        flag_valid_range = flag_attrs.get("valid_range", [0, 254])
        snow_valid = (
            (snow >= int(snow_valid_range[0]))
            & (snow <= int(snow_valid_range[1]))
            & (snow != snow_fill)
        )
        qa_valid = (
            (basic_qa >= int(qa_valid_range[0]))
            & (basic_qa <= int(qa_valid_range[1]))
            & (basic_qa != qa_fill)
        )
        flags_valid = (
            (flags >= int(flag_valid_range[0]))
            & (flags <= int(flag_valid_range[1]))
            & (flags != flag_fill)
        )
        valid = snow_valid & qa_valid
        qa0 = valid & (basic_qa == 0)
        qa1 = valid & (basic_qa == 1)
        qa2 = valid & (basic_qa == 2)
        qa01 = valid & (basic_qa <= 1)
        qa012 = valid & (basic_qa <= 2)
        snow_detected = snow > 0

        bit0 = (flags & (1 << 0)) != 0
        bit3 = (flags & (1 << 3)) != 0
        bit4 = (flags & (1 << 4)) != 0
        bit5 = (flags & (1 << 5)) != 0
        bit6 = (flags & (1 << 6)) != 0
        bit7 = (flags & (1 << 7)) != 0
        strict_valid = qa01 & flags_valid & ~bit0 & ~bit4 & ~bit5 & ~bit7
        strict_snow = strict_valid & snow_detected

        for pcode, mask in masks.items():
            count = int(mask.sum())
            if not count:
                continue
            rec = result[pcode]
            rec["tiles_intersecting"].append(tile)
            rec["footprint_pixels"] += count
            rec["valid_ndsi_records"] += int(valid[mask].sum())
            rec["qa0_best_valid"] += int(qa0[mask].sum())
            rec["qa1_good_valid"] += int(qa1[mask].sum())
            rec["qa2_ok_valid"] += int(qa2[mask].sum())
            rec["snow_pixels_qa0"] += int((qa0 & snow_detected)[mask].sum())
            rec["snow_pixels_qa01"] += int((qa01 & snow_detected)[mask].sum())
            rec["snow_pixels_qa012"] += int((qa012 & snow_detected)[mask].sum())
            rec["strict_valid_qa01"] += int(strict_valid[mask].sum())
            rec["strict_snow_pixels_qa01"] += int(strict_snow[mask].sum())
            rec["snow_percent_sum_qa01"] += float(
                snow[qa01 & snow_detected & mask].sum()
            )
            snow_qa01 = qa01 & snow_detected & mask
            rec["snow_flagged_bit0_water"] += int((snow_qa01 & bit0).sum())
            rec["snow_flagged_bit3_temp_height"] += int((snow_qa01 & bit3).sum())
            rec["snow_flagged_bit4_swir"] += int((snow_qa01 & bit4).sum())
            rec["snow_flagged_bit5_probably_cloudy"] += int((snow_qa01 & bit5).sum())
            rec["snow_flagged_bit6_probably_clear"] += int((snow_qa01 & bit6).sum())
            rec["snow_flagged_bit7_solar_zenith"] += int((snow_qa01 & bit7).sum())

        file_metadata.append(
            {
                "file": str(path.relative_to(ROOT)),
                "tile": tile,
                "size_bytes": path.stat().st_size,
                "sha256": sha256_file(path),
                "production_datetime": extract_core_value(core, "PRODUCTIONDATETIME"),
                "local_version_id": extract_core_value(core, "LOCALVERSIONID"),
                "reprocessing_actual": extract_core_value(core, "REPROCESSINGACTUAL"),
                "science_quality_flag": extract_core_value(core, "SCIENCEQUALITYFLAG"),
                "science_quality_explanation": extract_core_value(
                    core, "SCIENCEQUALITYFLAGEXPLANATION"
                ),
                "snow_valid_range": list(snow_valid_range),
                "snow_fill": snow_fill,
                "basic_qa_valid_range": list(qa_valid_range),
                "basic_qa_fill": qa_fill,
                "algorithm_flags_valid_range": list(flag_valid_range),
                "algorithm_flags_fill": flag_fill,
                "grid_shape": list(shape),
                "grid_bounds_m": [xmin, ymin, xmax, ymax],
            }
        )
        hdf.end()

    gov_rows = []
    for rec in result.values():
        rec["tiles_intersecting"] = ";".join(sorted(set(rec["tiles_intersecting"])))
        rec["snow_fraction_qa0_pct"] = (
            100 * rec["snow_pixels_qa0"] / rec["qa0_best_valid"]
            if rec["qa0_best_valid"]
            else None
        )
        rec["snow_fraction_qa01_pct"] = (
            100
            * rec["snow_pixels_qa01"]
            / (rec["qa0_best_valid"] + rec["qa1_good_valid"])
            if (rec["qa0_best_valid"] + rec["qa1_good_valid"])
            else None
        )
        rec["snow_fraction_qa012_pct"] = (
            100
            * rec["snow_pixels_qa012"]
            / (rec["qa0_best_valid"] + rec["qa1_good_valid"] + rec["qa2_ok_valid"])
            if (rec["qa0_best_valid"] + rec["qa1_good_valid"] + rec["qa2_ok_valid"])
            else None
        )
        rec["strict_snow_fraction_pct"] = (
            100 * rec["strict_snow_pixels_qa01"] / rec["strict_valid_qa01"]
            if rec["strict_valid_qa01"]
            else None
        )
        rec["mean_snow_cover_value_qa01"] = (
            rec["snow_percent_sum_qa01"] / rec["snow_pixels_qa01"]
            if rec["snow_pixels_qa01"]
            else None
        )
        gov_rows.append(rec)

    with gov_csv.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(gov_rows[0]))
        writer.writeheader()
        writer.writerows(gov_rows)

    summary = {
        "product": "NASA MODIS/Terra MOD10A1 Collection 6.1",
        "dataset_doi": DOI,
        "date": DATE,
        "tiles": TILES,
        "granules": file_metadata,
        "governorates": len(gov_rows),
        "syria_footprint_pixels": sum(row["footprint_pixels"] for row in gov_rows),
        "syria_valid_ndsi_records": sum(row["valid_ndsi_records"] for row in gov_rows),
        "syria_qa0_best_valid": sum(row["qa0_best_valid"] for row in gov_rows),
        "syria_qa1_good_valid": sum(row["qa1_good_valid"] for row in gov_rows),
        "syria_qa2_ok_valid": sum(row["qa2_ok_valid"] for row in gov_rows),
        "syria_snow_pixels_qa0": sum(row["snow_pixels_qa0"] for row in gov_rows),
        "syria_snow_pixels_qa01": sum(row["snow_pixels_qa01"] for row in gov_rows),
        "syria_snow_pixels_qa012": sum(row["snow_pixels_qa012"] for row in gov_rows),
        "syria_strict_valid_qa01": sum(row["strict_valid_qa01"] for row in gov_rows),
        "syria_strict_snow_pixels_qa01": sum(
            row["strict_snow_pixels_qa01"] for row in gov_rows
        ),
        "syria_snow_flagged_bit5_probably_cloudy": sum(
            row["snow_flagged_bit5_probably_cloudy"] for row in gov_rows
        ),
        "syria_snow_flagged_bit7_solar_zenith": sum(
            row["snow_flagged_bit7_solar_zenith"] for row in gov_rows
        ),
        "qa_policy": "NDSI_Snow_Cover 0-100 valid; Basic_QA 0 best, 1 good, 2 ok; report QA0, QA0-1 and QA0-2 separately. Strict sensitivity subset uses QA0-1, valid algorithm flags, and excludes water bit0, SWIR uncertainty bit4, probably-cloudy bit5, and solar-zenith bit7.",
        "interpretation_limits": [
            "Single Terra daily composite for 2024-02-13 only; not a full winter or 29-month snow climatology.",
            "The MOD10A1 product reports a daily best observation and its own algorithm QA; it is independent of VNP46A3 but is not ground truth.",
            "Basic QA 0, 1 and 2 are reported separately; strict flag exclusions are a sensitivity screen and must not be described as a universally validated snow mask.",
            "The granules report ScienceQualityFlag=Not Investigated; preserve this caution.",
            "No VNP46A3 Snow-Free or Snow-Covered composite was modified; no snow correction was applied.",
        ],
        "outputs": [
            str(gov_csv.relative_to(ROOT)),
            str(summary_json.relative_to(ROOT)),
        ],
        "raw_mod10a1_modified": False,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
        "license_or_terms_accepted_by_assistant": False,
        "new_account_created": False,
    }
    summary_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "date": DATE,
                "governorates": len(gov_rows),
                "syria_footprint_pixels": summary["syria_footprint_pixels"],
                "qa01_snow_pixels": summary["syria_snow_pixels_qa01"],
                "strict_snow_pixels": summary["syria_strict_snow_pixels_qa01"],
                "outputs": summary["outputs"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
