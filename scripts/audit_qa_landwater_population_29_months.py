from pathlib import Path
from datetime import datetime
import re
import csv
import json
import collections

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
OUT = ROOT / "data/readiness/project_closure_2026_11"


def main():
    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent
    ensure_outputs_absent(
        (
            OUT / "qa_landwater_population_29_months.csv",
            OUT / "qa_landwater_population_29_months_summary.json",
        )
    )

    import numpy as np
    import h5py
    import geopandas as gpd
    import rasterio.features
    from rasterio.transform import from_bounds

    OUT.mkdir(parents=True, exist_ok=True)
    TILES = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
    SHAPE = (2400, 2400)
    THRESHOLDS = (0.5, 1.0, 1.5, 2.0)

    gdf = (
        gpd.read_file(
            ROOT / "data/processed/boundaries/syria_adm.gpkg", layer="adm1_governorates"
        )
        .to_crs("EPSG:4326")
        .sort_values("adm1_pcode")
    )
    masks = {
        tile: {
            row.adm1_pcode: rasterio.features.rasterize(
                [(row.geometry, 1)],
                out_shape=SHAPE,
                transform=from_bounds(*bounds, 2400, 2400),
                all_touched=False,
            ).astype(bool)
            for row in gdf.itertuples()
        }
        for tile, bounds in TILES.items()
    }

    granules = collections.defaultdict(dict)
    for path in RAW.glob("VNP46A3.A*.h5"):
        match = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", path.name)
        if match:
            month = datetime.strptime(match.group(1) + match.group(2), "%Y%j").strftime(
                "%Y_%m"
            )
            granules[month][match.group(3)] = path

    rows = []
    for month, pair in sorted(granules.items()):
        if set(pair) != set(TILES):
            continue
        by_gov = {
            row.adm1_pcode: {
                "month": month,
                "adm1_pcode": row.adm1_pcode,
                "governorate_en": row.adm1_name,
            }
            for row in gdf.itertuples()
        }
        for tile, path in pair.items():
            with h5py.File(path, "r") as h:
                ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                rad = ds["AllAngle_Composite_Snow_Free"][:]
                qa = ds["AllAngle_Composite_Snow_Free_Quality"][:]
                lwm = ds["Land_Water_Mask"][:]
            for pcode, mask in masks[tile].items():
                x, q, s = rad[mask], qa[mask], lwm[mask]
                valid = np.isfinite(x) & (x >= 0.0)
                invalid = ~valid
                q0, q1, q2, q255 = q == 0, q == 1, q == 2, q == 255
                land = np.isin(s, [0, 1])
                water = np.isin(s, [2, 3])
                coastal = s == 5
                known_surface = np.isin(s, [0, 1, 2, 3, 5])
                unknown = ~known_surface
                q0v = q0 & valid
                q1v = q1 & valid
                q2v = q2 & valid
                q255v = q255 & valid
                rec = by_gov[pcode]
                values = {
                    "footprint_pixels": len(x),
                    "radiance_valid_pixels": int(valid.sum()),
                    "radiance_invalid_pixels": int(invalid.sum()),
                    "qa0_all_pixels": int(q0.sum()),
                    "qa1_all_pixels": int(q1.sum()),
                    "qa2_all_pixels": int(q2.sum()),
                    "qa255_all_pixels": int(q255.sum()),
                    "qa0_valid_radiance": int(q0v.sum()),
                    "qa0_invalid_radiance": int((q0 & invalid).sum()),
                    "qa1_valid_radiance": int(q1v.sum()),
                    "qa2_valid_radiance": int(q2v.sum()),
                    "qa255_valid_radiance": int(q255v.sum()),
                    "land01_all_pixels": int(land.sum()),
                    "water23_all_pixels": int(water.sum()),
                    "coastal5_all_pixels": int(coastal.sum()),
                    "unknown_lwm_all_pixels": int(unknown.sum()),
                    "qa0_valid_land01": int((q0v & land).sum()),
                    "qa0_valid_water23": int((q0v & water).sum()),
                    "qa0_valid_coastal5": int((q0v & coastal).sum()),
                    "qa0_valid_unknown_lwm": int((q0v & unknown).sum()),
                }
                for threshold in THRESHOLDS:
                    tag = str(threshold).replace(".", "_")
                    values[f"pip_allvalid_gt_{tag}_count"] = int(
                        (valid & (x > threshold)).sum()
                    )
                    values[f"pip_qa0_all_gt_{tag}_count"] = int(
                        (q0v & (x > threshold)).sum()
                    )
                    values[f"pip_qa0_land01_gt_{tag}_count"] = int(
                        (q0v & land & (x > threshold)).sum()
                    )
                for key, value in values.items():
                    rec[key] = rec.get(key, 0) + value
        for rec in by_gov.values():
            rec["qa0_valid_pct_of_valid"] = (
                (100 * rec["qa0_valid_radiance"] / rec["radiance_valid_pixels"])
                if rec["radiance_valid_pixels"]
                else None
            )
            rec["land01_pct_of_qa0_valid"] = (
                (100 * rec["qa0_valid_land01"] / rec["qa0_valid_radiance"])
                if rec["qa0_valid_radiance"]
                else None
            )
            rec["coastal5_pct_of_qa0_valid"] = (
                (100 * rec["qa0_valid_coastal5"] / rec["qa0_valid_radiance"])
                if rec["qa0_valid_radiance"]
                else None
            )
            for threshold in THRESHOLDS:
                tag = str(threshold).replace(".", "_")
                for population, denominator in [
                    ("allvalid", rec["radiance_valid_pixels"]),
                    ("qa0_all", rec["qa0_valid_radiance"]),
                    ("qa0_land01", rec["qa0_valid_land01"]),
                ]:
                    count = rec[f"pip_{population}_gt_{tag}_count"]
                    rec[f"pip_{population}_gt_{tag}_pct"] = (
                        (100 * count / denominator) if denominator else None
                    )
            rows.append(rec)
        print(
            month,
            "governorates",
            len(by_gov),
            "pixels",
            sum(r["footprint_pixels"] for r in by_gov.values()),
            flush=True,
        )

    if not rows:
        raise RuntimeError("No complete monthly tile pairs found")

    fields = list(rows[0])
    csv_path = OUT / "qa_landwater_population_29_months.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "months": len({r["month"] for r in rows}),
        "governorate_month_rows": len(rows),
        "source": "Raw VNP46A3 Collection 2.0 Suomi-NPP HDF5, AllAngle_Composite_Snow_Free, its Quality layer, and Land_Water_Mask",
        "spatial_method": "Pixel-center rasterization of the 14 ADM1 polygons separately on h21v05 and h22v05; all governorate pixel selections are summed without fractional boundary weighting.",
        "radiance_validity": "finite radiance >= 0.0; exact -999.9 Fill and all other negative/non-finite values excluded; valid zero retained.",
        "qa_semantics": {
            "0": "Good quality",
            "1": "Poor quality",
            "2": "Gap filled",
            "255": "Fill",
        },
        "surface_classes": {
            "0": "Land & Desert",
            "1": "Land no Desert",
            "2": "Inland Water",
            "3": "Sea Water",
            "5": "Coastal (interpretation of analytical population pending)",
            "255": "Fill/unknown",
        },
        "pip_definition": "Unweighted count of valid radiance pixels strictly greater than threshold divided by the named pixel population. This is not an urban/settlement classification.",
        "thresholds_nW_cm2_sr": list(THRESHOLDS),
        "limitations": [
            "This audit quantifies population differences; it does not establish which population is scientifically preferred.",
            "Class 5 is reported separately and is not assigned to land or water.",
            "QA and Land_Water_Mask are independent categorical dimensions; marginal totals must not be treated as their intersection.",
            "No dust, snow, atmospheric, sensor-platform, or causal validation is performed by this audit.",
        ],
        "output": str(csv_path.relative_to(ROOT)),
    }
    json_path = OUT / "qa_landwater_population_29_months_summary.json"
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("SUMMARY", json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
