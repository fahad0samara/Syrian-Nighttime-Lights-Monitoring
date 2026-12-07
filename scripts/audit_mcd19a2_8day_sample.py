from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

import geopandas as gpd
import numpy as np
from pyhdf.SD import SD, SDC
from rasterio.features import rasterize
from rasterio.transform import from_bounds

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "aerosol" / "mcd19a2_pilot"
BOUNDARY = ROOT / "data" / "processed" / "boundaries" / "syria_adm.gpkg"
OUT = ROOT / "data" / "readiness" / "project_closure_2026_11"
DATE = "2024-08-13"
DATE_DOY = datetime.strptime(DATE, "%Y-%m-%d").strftime("%Y%j")
TILES = ("h20v05", "h21v05")
PRODUCT_CRS = "+proj=sinu +R=6371007.181 +lon_0=0 +x_0=0 +y_0=0 +units=m +no_defs"
USER_GUIDE_AOD_VALID_RANGE = [-100, 8000]


def decode(value) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def attr_value(attrs: dict, name: str, default=None):
    value = attrs.get(name, default)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    return value


def required_valid_range(attrs: dict, sds_name: str) -> list[int]:
    value = attr_value(attrs, "valid_range")
    if value is None or len(value) != 2:
        raise ValueError(f"Missing or invalid per-granule valid_range for {sds_name}")
    lower, upper = int(value[0]), int(value[1])
    if lower >= upper:
        raise ValueError(f"Invalid per-granule valid_range for {sds_name}: {value}")
    return [lower, upper]


def range_valid_mask(
    values: np.ndarray, valid_range: list[int], fill: int
) -> np.ndarray:
    return (values >= valid_range[0]) & (values <= valid_range[1]) & (values != fill)


def extract_core_value(core: str, object_name: str):
    match = re.search(
        rf"OBJECT\s*=\s*{re.escape(object_name)}.*?VALUE\s*=\s*([^\r\n]+)",
        core,
        flags=re.DOTALL,
    )
    if not match:
        return None
    return match.group(1).strip().strip('"')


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
        raise ValueError("Could not parse sinusoidal grid bounds from StructMetadata.0")
    xmin, ymax = float(ul.group(1)), float(ul.group(2))
    xmax, ymin = float(lr.group(1)), float(lr.group(2))
    return xmin, ymin, xmax, ymax


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    out_csv = OUT / f"mcd19a2_sample_{DATE.replace('-', '_')}_syria_governorates_v1.csv"
    orbit_csv = OUT / f"mcd19a2_sample_{DATE.replace('-', '_')}_syria_orbit_governorates_v1.csv"
    out_json = OUT / f"mcd19a2_sample_{DATE.replace('-', '_')}_syria_summary_v1.json"
    outputs = (out_csv, orbit_csv, out_json)
    if any(path.exists() for path in outputs):
        raise SystemExit("Refusing to overwrite existing MCD19A2 pilot evidence.")

    missing = [
        tile
        for tile in TILES
        if not list(RAW.glob(f"MCD19A2.A{DATE_DOY}.{tile}.061.*.hdf"))
    ]
    if missing:
        raise SystemExit(f"Missing required MCD19A2 pilot tile files: {missing}")

    gdf = gpd.read_file(BOUNDARY, layer="adm1_governorates").to_crs("EPSG:4326")
    gdf = gdf.to_crs(PRODUCT_CRS).sort_values("adm1_pcode")
    rows_by_gov = {
        row.adm1_pcode: {
            "date": DATE,
            "adm1_pcode": row.adm1_pcode,
            "governorate_en": row.adm1_name,
            "tiles_intersecting": [],
            "footprint_pixels": 0,
            "pixel_orbit_records": 0,
            "aod_qa_valid_records": 0,
            "aod_best_quality_records": 0,
            "glint_flagged_best_quality_records": 0,
            "aod047_guide_valid_records": 0,
            "aod055_guide_valid_records": 0,
            "aod047_file_attribute_valid_records": 0,
            "aod055_file_attribute_valid_records": 0,
            "aod047_guide_only_records": 0,
            "aod055_guide_only_records": 0,
            "strict_clear_land_best_records": 0,
            "strict_file_attribute_range_records": 0,
            "strict_guide_range_records": 0,
            "strict_range_policy_difference_records": 0,
            "background_model_valid_records": 0,
            "smoke_model_valid_records": 0,
            "dust_model_valid_records": 0,
            "reserved_model_valid_records": 0,
            "dust_model_best_quality_records": 0,
            "dust_model_best_records": 0,
            "dust_model_guide_range_records": 0,
            "smoke_model_best_records": 0,
            "background_model_best_records": 0,
            "aod047_sum": 0.0,
            "aod055_sum": 0.0,
            "aod047_negative_valid_records": 0,
            "aod047_min_raw": None,
            "aod047_max_raw": None,
            "orbit_count": 0,
        }
        for row in gdf.itertuples()
    }
    orbit_rows = []
    file_metadata = []

    for tile in TILES:
        path = next(RAW.glob(f"MCD19A2.A{DATE_DOY}.{tile}.061.*.hdf"))
        hdf = SD(str(path), SDC.READ)
        global_attrs = hdf.attributes()
        struct_metadata = decode(global_attrs["StructMetadata.0"])
        core_metadata = decode(global_attrs["CoreMetadata.0"])
        xmin, ymin, xmax, ymax = parse_grid_bounds(struct_metadata)
        shape = (1200, 1200)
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

        datasets = {}
        for name in ("Optical_Depth_047", "Optical_Depth_055", "AOD_QA"):
            sds = hdf.select(name)
            datasets[name] = {
                "array": sds.get(),
                "attrs": sds.attributes(),
            }

        aod047 = datasets["Optical_Depth_047"]["array"]
        aod055 = datasets["Optical_Depth_055"]["array"]
        qa_array = datasets["AOD_QA"]["array"]
        qa_attrs = datasets["AOD_QA"]["attrs"]
        qa_fill = int(attr_value(qa_attrs, "_FillValue", 0))
        qa_valid_range = attr_value(qa_attrs, "valid_range", [1, 65535])
        qa_min, qa_max = int(qa_valid_range[0]), int(qa_valid_range[1])

        aod047_attrs = datasets["Optical_Depth_047"]["attrs"]
        aod055_attrs = datasets["Optical_Depth_055"]["attrs"]
        fill047 = int(attr_value(aod047_attrs, "_FillValue", -28672))
        fill055 = int(attr_value(aod055_attrs, "_FillValue", -28672))
        range047 = required_valid_range(aod047_attrs, "Optical_Depth_047")
        range055 = required_valid_range(aod055_attrs, "Optical_Depth_055")
        scale047 = float(attr_value(aod047_attrs, "scale_factor", 0.001))
        scale055 = float(attr_value(aod055_attrs, "scale_factor", 0.001))
        orbit_text = decode(global_attrs.get("Orbit_time_stamp", ""))
        orbit_times = re.findall(r"\d{11}[TA]", orbit_text)
        if len(orbit_times) != qa_array.shape[0]:
            raise ValueError(
                f"Orbit timestamp count does not match data stack for {path.name}"
            )

        for pcode, mask in masks.items():
            count = int(mask.sum())
            if count:
                rows_by_gov[pcode]["tiles_intersecting"].append(tile)
                rows_by_gov[pcode]["footprint_pixels"] += count
                rows_by_gov[pcode]["pixel_orbit_records"] += count * qa_array.shape[0]

        for orbit_index in range(qa_array.shape[0]):
            qa = qa_array[orbit_index].astype(np.uint16, copy=False)
            v047 = aod047[orbit_index]
            v055 = aod055[orbit_index]
            cloud = qa & 0b111
            surface = (qa >> 3) & 0b11
            adjacency = (qa >> 5) & 0b111
            aod_qa_code = (qa >> 8) & 0b1111
            glint = (qa >> 12) & 0b1
            aerosol_model = (qa >> 13) & 0b11
            qa_valid = (qa != qa_fill) & (qa >= qa_min) & (qa <= qa_max)
            valid047_guide = qa_valid & range_valid_mask(
                v047, USER_GUIDE_AOD_VALID_RANGE, fill047
            )
            valid055_guide = qa_valid & range_valid_mask(
                v055, USER_GUIDE_AOD_VALID_RANGE, fill055
            )
            # Primary policy: honor each SDS's own granule-level valid_range.
            valid047_file = qa_valid & range_valid_mask(v047, range047, fill047)
            valid055_file = qa_valid & range_valid_mask(v055, range055, fill055)
            valid_both_file = valid047_file & valid055_file
            valid_both_guide = valid047_guide & valid055_guide
            best = qa_valid & (aod_qa_code == 0)
            strict_file = (
                best
                & (cloud == 1)
                & (surface == 0)
                & (adjacency == 0)
                & (glint == 0)
                & valid_both_file
            )
            strict_guide = (
                best
                & (cloud == 1)
                & (surface == 0)
                & (adjacency == 0)
                & (glint == 0)
                & valid_both_guide
            )
            for pcode, mask in masks.items():
                if not mask.any():
                    continue
                count = int(mask.sum())
                m_valid_both = valid_both_file[mask]
                m_best = best[mask]
                m_glint = glint[mask]
                m_strict = strict_file[mask]
                m_strict_guide = strict_guide[mask]
                m_model = aerosol_model[mask]
                m047 = v047[mask]
                m055 = v055[mask]
                m_dust_valid = m_valid_both & (m_model == 2)
                m_smoke_valid = m_valid_both & (m_model == 1)
                m_background_valid = m_valid_both & (m_model == 0)
                m_reserved_valid = m_valid_both & (m_model == 3)
                m_dust_best = m_best & m_valid_both & (m_model == 2)
                dust_guide = m_strict_guide & (m_model == 2)
                dust = m_strict & (m_model == 2)
                smoke = m_strict & (m_model == 1)
                background = m_strict & (m_model == 0)
                rec = rows_by_gov[pcode]
                rec["aod_qa_valid_records"] += int(qa_valid[mask].sum())
                rec["aod_best_quality_records"] += int(m_best.sum())
                rec["glint_flagged_best_quality_records"] += int(
                    (m_best & (m_glint == 1)).sum()
                )
                rec["aod047_guide_valid_records"] += int(valid047_guide[mask].sum())
                rec["aod055_guide_valid_records"] += int(valid055_guide[mask].sum())
                rec["aod047_file_attribute_valid_records"] += int(
                    valid047_file[mask].sum()
                )
                rec["aod055_file_attribute_valid_records"] += int(
                    valid055_file[mask].sum()
                )
                rec["aod047_guide_only_records"] += int(
                    (valid047_guide[mask] & ~valid047_file[mask]).sum()
                )
                rec["aod055_guide_only_records"] += int(
                    (valid055_guide[mask] & ~valid055_file[mask]).sum()
                )
                rec["strict_clear_land_best_records"] += int(m_strict.sum())
                rec["strict_file_attribute_range_records"] += int(m_strict.sum())
                rec["strict_guide_range_records"] += int(m_strict_guide.sum())
                rec["strict_range_policy_difference_records"] += int(
                    (m_strict_guide & ~m_strict).sum()
                )
                rec["background_model_valid_records"] += int(m_background_valid.sum())
                rec["smoke_model_valid_records"] += int(m_smoke_valid.sum())
                rec["dust_model_valid_records"] += int(m_dust_valid.sum())
                rec["reserved_model_valid_records"] += int(m_reserved_valid.sum())
                rec["dust_model_best_quality_records"] += int(m_dust_best.sum())
                rec["dust_model_best_records"] += int(dust.sum())
                rec["dust_model_guide_range_records"] += int(dust_guide.sum())
                rec["smoke_model_best_records"] += int(smoke.sum())
                rec["background_model_best_records"] += int(background.sum())
                rec["aod047_sum"] += float(m047[m_strict].sum()) * scale047
                rec["aod055_sum"] += float(m055[m_strict].sum()) * scale055
                rec["aod047_negative_valid_records"] += int(
                    (m_strict & (m047 < 0)).sum()
                )
                if m_strict.any():
                    vmin, vmax = int(m047[m_strict].min()), int(m047[m_strict].max())
                    rec["aod047_min_raw"] = (
                        vmin
                        if rec["aod047_min_raw"] is None
                        else min(rec["aod047_min_raw"], vmin)
                    )
                    rec["aod047_max_raw"] = (
                        vmax
                        if rec["aod047_max_raw"] is None
                        else max(rec["aod047_max_raw"], vmax)
                    )
                rec["orbit_count"] += 1
                orbit_rows.append(
                    {
                        "date": DATE,
                        "tile": tile,
                        "orbit_index": orbit_index,
                        "orbit_timestamp": orbit_times[orbit_index],
                        "adm1_pcode": pcode,
                        "governorate_en": rec["governorate_en"],
                        "footprint_pixels": count,
                        "aod_qa_valid_records": int(qa_valid[mask].sum()),
                        "aod_best_quality_records": int(m_best.sum()),
                        "glint_flagged_best_quality_records": int(
                            (m_best & (m_glint == 1)).sum()
                        ),
                        "strict_clear_land_best_records": int(m_strict.sum()),
                        "strict_file_attribute_range_records": int(m_strict.sum()),
                        "strict_guide_range_records": int(m_strict_guide.sum()),
                        "dust_model_valid_records": int(m_dust_valid.sum()),
                        "smoke_model_valid_records": int(m_smoke_valid.sum()),
                        "background_model_valid_records": int(m_background_valid.sum()),
                        "dust_model_best_quality_records": int(m_dust_best.sum()),
                        "dust_model_best_records": int(dust.sum()),
                        "dust_model_guide_range_records": int(dust_guide.sum()),
                        "smoke_model_best_records": int(smoke.sum()),
                        "background_model_best_records": int(background.sum()),
                        "mean_aod047_strict": float(m047[m_strict].mean() * scale047)
                        if m_strict.any()
                        else None,
                        "mean_aod055_strict": float(m055[m_strict].mean() * scale055)
                        if m_strict.any()
                        else None,
                    }
                )

        file_metadata.append(
            {
                "file": str(path.relative_to(ROOT)),
                "tile": tile,
                "size_bytes": path.stat().st_size,
                "sha256": sha256_file(path),
                "orbit_amount": int(
                    global_attrs.get("Orbit_amount", qa_array.shape[0])
                ),
                "orbit_timestamps": orbit_times,
                "production_datetime": extract_core_value(
                    core_metadata, "PRODUCTIONDATETIME"
                ),
                "local_version_id": extract_core_value(core_metadata, "LOCALVERSIONID"),
                "reprocessing_actual": extract_core_value(
                    core_metadata, "REPROCESSINGACTUAL"
                ),
                "science_quality_flag": extract_core_value(
                    core_metadata, "SCIENCEQUALITYFLAG"
                ),
                "qa_percent_missing_data": extract_core_value(
                    core_metadata, "QAPERCENTMISSINGDATA"
                ),
                "qa_percent_out_of_bounds_data": extract_core_value(
                    core_metadata, "QAPERCENTOUTOFBOUNDSDATA"
                ),
                "aod047_fill": fill047,
                "aod047_valid_range_file_attribute": range047,
                "aod047_scale_factor": scale047,
                "aod055_fill": fill055,
                "aod055_valid_range_file_attribute": range055,
                "aod055_scale_factor": scale055,
                "user_guide_aod_valid_range": USER_GUIDE_AOD_VALID_RANGE,
                "file_attribute_user_guide_range_disagreement": list(range047)
                != USER_GUIDE_AOD_VALID_RANGE,
                "aod_qa_fill": qa_fill,
                "aod_qa_valid_range": [qa_min, qa_max],
                "aod_qa_data_description_includes_aerosol_model_bits_13_14": "13-14 Aerosol model"
                in decode(qa_attrs.get("data description", "")),
            }
        )
        hdf.end()

    gov_rows = []
    for rec in rows_by_gov.values():
        rec["tiles_intersecting"] = ";".join(sorted(set(rec["tiles_intersecting"])))
        rec["mean_aod047_strict"] = (
            rec["aod047_sum"] / rec["strict_clear_land_best_records"]
            if rec["strict_clear_land_best_records"]
            else None
        )
        rec["mean_aod055_strict"] = (
            rec["aod055_sum"] / rec["strict_clear_land_best_records"]
            if rec["strict_clear_land_best_records"]
            else None
        )
        rec["dust_model_share_of_strict_pct"] = (
            100 * rec["dust_model_best_records"] / rec["strict_clear_land_best_records"]
            if rec["strict_clear_land_best_records"]
            else None
        )
        gov_rows.append(rec)

    if not orbit_rows:
        raise RuntimeError(
            "No Syria governorate pixel masks intersected the pilot tiles."
        )
    for path, rows in ((out_csv, gov_rows), (orbit_csv, orbit_rows)):
        with path.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    summary = {
        "product": "NASA MAIAC MCD19A2 Collection 6.1",
        "dataset_doi": "10.5067/MODIS/MCD19A2.061",
        "date": DATE,
        "tiles": TILES,
        "granules": file_metadata,
        "governorates": len(gov_rows),
        "orbit_governorate_rows": len(orbit_rows),
        "syria_footprint_pixels": sum(r["footprint_pixels"] for r in gov_rows),
        "syria_pixel_orbit_records": sum(r["pixel_orbit_records"] for r in gov_rows),
        "syria_aod_qa_valid_records": sum(r["aod_qa_valid_records"] for r in gov_rows),
        "syria_aod_best_quality_records": sum(
            r["aod_best_quality_records"] for r in gov_rows
        ),
        "syria_glint_flagged_best_quality_records": sum(
            r["glint_flagged_best_quality_records"] for r in gov_rows
        ),
        "syria_aod047_guide_valid_records": sum(
            r["aod047_guide_valid_records"] for r in gov_rows
        ),
        "syria_aod055_guide_valid_records": sum(
            r["aod055_guide_valid_records"] for r in gov_rows
        ),
        "syria_strict_clear_land_best_records": sum(
            r["strict_clear_land_best_records"] for r in gov_rows
        ),
        "syria_strict_file_attribute_range_records": sum(
            r["strict_file_attribute_range_records"] for r in gov_rows
        ),
        "syria_strict_range_policy_difference_records": sum(
            r["strict_range_policy_difference_records"] for r in gov_rows
        ),
        "syria_background_model_valid_records": sum(
            r["background_model_valid_records"] for r in gov_rows
        ),
        "syria_smoke_model_valid_records": sum(
            r["smoke_model_valid_records"] for r in gov_rows
        ),
        "syria_dust_model_valid_records": sum(
            r["dust_model_valid_records"] for r in gov_rows
        ),
        "syria_reserved_model_valid_records": sum(
            r["reserved_model_valid_records"] for r in gov_rows
        ),
        "syria_dust_model_best_quality_records": sum(
            r["dust_model_best_quality_records"] for r in gov_rows
        ),
        "syria_dust_model_best_records": sum(
            r["dust_model_best_records"] for r in gov_rows
        ),
        "syria_dust_model_guide_range_records": sum(
            r["dust_model_guide_range_records"] for r in gov_rows
        ),
        "syria_smoke_model_best_records": sum(
            r["smoke_model_best_records"] for r in gov_rows
        ),
        "syria_background_model_best_records": sum(
            r["background_model_best_records"] for r in gov_rows
        ),
        "aod_valid_range_policy": "Primary screening honors the per-granule valid_range attribute of each AOD SDS; the published C6.1 User Guide range [-100, 8000] is retained as a sensitivity comparison only. Missing or malformed per-granule valid_range is a hard error.",
        "quality_policy": "AOD_QA != fill; AOD_QA bits 8-11 == 0000 (best quality); cloud bits 0-2 == clear (001); surface bits 3-4 == land (00); adjacency bits 5-7 == normal (000); glint bit 12 == 0 (no glint); each AOD SDS is within its own granule valid_range and not fill.",
        "aerosol_model_policy": "AOD_QA bits 13-14: 00 background, 01 smoke, 10 dust; model class is algorithm classification, not ground-truth aerosol composition.",
        "limitations": [
            "Single date and two sinusoidal tiles only; this is an access/schema/QA pilot, not a 29-month dust validation.",
            "AOD retrievals over bright salt pans may be persistently high or absent; the User Guide cautions about coastline artifacts, snow, and high terrain.",
            "The User Guide states that AOD is not retrieved above 4.2 km except when smoke/dust is detected; climatology may be substituted.",
            "Granule CoreMetadata reports ScienceQualityFlag=Not Investigated and must be retained as a caution.",
            "Granule SDS valid_range attributes differ from the published User Guide; per-granule attributes govern primary screening and the User Guide range is sensitivity-only.",
            "The current pilot maximum raw AOD is 4000; no record falls in the 6001-8000 interval, so the policy correction has zero numerical population effect in this pilot.",
            "Version 3 applies the separate AOD_QA glint bit 12 filter; version 2 is retained as a preliminary result and is superseded.",
            "Aerosol model classification is not independent confirmation of mineral dust; cross-checking against a separate dust product or station data remains necessary.",
            "No atmospheric correction was applied to VNP46A3 and no production indicator was modified.",
        ],
        "outputs": [
            str(out_csv.relative_to(ROOT)),
            str(orbit_csv.relative_to(ROOT)),
            str(out_json.relative_to(ROOT)),
        ],
        "raw_aerosol_files_modified": False,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
        "license_or_terms_accepted_by_assistant": False,
        "new_account_created": False,
    }
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "date": DATE,
                "tiles": TILES,
                "governorates": len(gov_rows),
                "orbit_governorate_rows": len(orbit_rows),
                "aod_best_quality_records": summary["syria_aod_best_quality_records"],
                "glint_flagged_best_quality_records": summary[
                    "syria_glint_flagged_best_quality_records"
                ],
                "strict_clear_land_best_records": summary[
                    "syria_strict_clear_land_best_records"
                ],
                "dust_model_valid_records": summary["syria_dust_model_valid_records"],
                "dust_model_best_records": summary["syria_dust_model_best_records"],
                "dust_model_guide_range_records": summary[
                    "syria_dust_model_guide_range_records"
                ],
                "outputs": summary["outputs"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
