"""Audit January 2024 QA and land/water intersections without mixing composite layers."""

from pathlib import Path
import csv
import json

import numpy as np

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
OUT = ROOT / "data/readiness/project_closure_2026_11"
TILES = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
SHAPE = (2400, 2400)
RAD_FILL = np.float32(-999.9)
LWM_CLASSES = {
    0: "land_desert",
    1: "land_no_desert",
    2: "inland_water",
    3: "sea_water",
    5: "coastal",
}


def main():
    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent
    ensure_outputs_absent(
        (
            OUT / "jan2024_qa_snow_landwater_intersections.csv",
            OUT / "jan2024_qa_snow_landwater_intersections.json",
        )
    )

    import geopandas as gpd
    import h5py
    import rasterio.features
    from rasterio.transform import from_bounds

    OUT.mkdir(parents=True, exist_ok=True)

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
    files = {}
    for tile in TILES:
        matches = list(RAW.glob(f"VNP46A3.A2024001.{tile}.002.*.h5"))
        if len(matches) != 1:
            raise RuntimeError(
                f"Expected exactly one Jan 2024 {tile} granule, found {len(matches)}"
            )
        files[tile] = matches[0]

    rows = []
    for gov in gdf.itertuples():
        rec = {
            "month": "2024-01",
            "adm1_pcode": gov.adm1_pcode,
            "governorate_en": gov.adm1_name,
        }
        for layer in ("snow_free", "snow_covered"):
            for field in (
                "footprint_pixels",
                "valid_radiance_pixels",
                "qa0_valid",
                "qa1_valid",
                "qa2_valid",
                "qa_other_valid",
            ):
                rec[f"{layer}_{field}"] = 0
        for code, label in LWM_CLASSES.items():
            rec[f"lwm_{label}_footprint"] = 0
            rec[f"qa1_valid_{label}"] = 0
            rec[f"qa0_valid_{label}"] = 0
        rec["lwm_unknown_footprint"] = 0
        rec["qa1_valid_lwm_unknown"] = 0
        rec["qa0_valid_lwm_unknown"] = 0
        for tile, path in files.items():
            mask = masks[tile][gov.adm1_pcode]
            if not mask.any():
                continue
            with h5py.File(path, "r") as h:
                ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                lwm = ds["Land_Water_Mask"][:]
                for layer, stem in (
                    ("snow_free", "Snow_Free"),
                    ("snow_covered", "Snow_Covered"),
                ):
                    rad = ds[f"AllAngle_Composite_{stem}"][:]
                    qa = ds[f"AllAngle_Composite_{stem}_Quality"][:]
                    valid = np.isfinite(rad) & (rad >= 0) & (rad != RAD_FILL)
                    q0, q1, q2 = qa == 0, qa == 1, qa == 2
                    rec[f"{layer}_footprint_pixels"] += int(mask.sum())
                    rec[f"{layer}_valid_radiance_pixels"] += int((mask & valid).sum())
                    rec[f"{layer}_qa0_valid"] += int((mask & valid & q0).sum())
                    rec[f"{layer}_qa1_valid"] += int((mask & valid & q1).sum())
                    rec[f"{layer}_qa2_valid"] += int((mask & valid & q2).sum())
                    rec[f"{layer}_qa_other_valid"] += int(
                        (mask & valid & ~(q0 | q1 | q2)).sum()
                    )
                    if layer == "snow_free":
                        for code, label in LWM_CLASSES.items():
                            surface = lwm == code
                            rec[f"lwm_{label}_footprint"] += int((mask & surface).sum())
                            rec[f"qa1_valid_{label}"] += int(
                                (mask & valid & q1 & surface).sum()
                            )
                            rec[f"qa0_valid_{label}"] += int(
                                (mask & valid & q0 & surface).sum()
                            )
                        unknown = ~np.isin(lwm, list(LWM_CLASSES))
                        rec["lwm_unknown_footprint"] += int((mask & unknown).sum())
                        rec["qa1_valid_lwm_unknown"] += int(
                            (mask & valid & q1 & unknown).sum()
                        )
                        rec["qa0_valid_lwm_unknown"] += int(
                            (mask & valid & q0 & unknown).sum()
                        )
        for layer in ("snow_free", "snow_covered"):
            denom = rec[f"{layer}_valid_radiance_pixels"]
            rec[f"{layer}_qa1_share_valid_pct"] = (
                100 * rec[f"{layer}_qa1_valid"] / denom if denom else None
            )
        q1den = rec["snow_free_qa1_valid"]
        rec["snow_free_qa1_land01_share_pct"] = (
            100
            * (rec["qa1_valid_land_desert"] + rec["qa1_valid_land_no_desert"])
            / q1den
            if q1den
            else None
        )
        rows.append(rec)

    csv_path = OUT / "jan2024_qa_snow_landwater_intersections.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "audit": "January 2024 QA and Land_Water_Mask intersection by governorate",
        "source": "Local VNP46A3 Collection 2.0 HDF5; h21v05 and h22v05",
        "spatial_method": "Per-governorate pixel-center rasterization on each tile; all_touched=False; tile counts summed.",
        "radiance_validity": "finite, >=0, and not exact float32 FillValue -999.9; valid zero retained.",
        "qa_semantics": {
            "0": "Good quality",
            "1": "Poor quality",
            "2": "Gap filled",
            "255": "Fill",
        },
        "lwm_semantics": {str(k): v for k, v in LWM_CLASSES.items()},
        "key_guardrail": "Snow-Free QA is intersected with Land_Water_Mask. Snow-Covered QA and radiance are reported only as separate marginal layer statistics; they are not pixelwise paired with Snow-Free QA1 because the composites represent different observation subsets.",
        "limitations": [
            "descriptive cross-tab only; no cause attribution",
            "class 5 coastal remains separate from land and water",
            "unknown/fill LWM values remain separate",
            "QA categories are product-derived, not independent atmospheric validation",
        ],
        "rows": len(rows),
        "checks": {
            "fourteen_governorates": len(rows) == 14,
            "snow_free_qa_partition_within_valid": all(
                r["snow_free_qa0_valid"]
                + r["snow_free_qa1_valid"]
                + r["snow_free_qa2_valid"]
                + r["snow_free_qa_other_valid"]
                == r["snow_free_valid_radiance_pixels"]
                for r in rows
            ),
            "snow_covered_qa_partition_within_valid": all(
                r["snow_covered_qa0_valid"]
                + r["snow_covered_qa1_valid"]
                + r["snow_covered_qa2_valid"]
                + r["snow_covered_qa_other_valid"]
                == r["snow_covered_valid_radiance_pixels"]
                for r in rows
            ),
            "snow_free_lwm_partition_within_footprint": all(
                sum(r[f"lwm_{label}_footprint"] for label in LWM_CLASSES.values())
                + r["lwm_unknown_footprint"]
                == r["snow_free_footprint_pixels"]
                for r in rows
            ),
            "qa1_lwm_intersections_within_qa1": all(
                sum(r[f"qa1_valid_{label}"] for label in LWM_CLASSES.values())
                + r["qa1_valid_lwm_unknown"]
                == r["snow_free_qa1_valid"]
                for r in rows
            ),
            "qa0_lwm_intersections_within_qa0": all(
                sum(r[f"qa0_valid_{label}"] for label in LWM_CLASSES.values())
                + r["qa0_valid_lwm_unknown"]
                == r["snow_free_qa0_valid"]
                for r in rows
            ),
        },
        "output": str(csv_path.relative_to(ROOT)),
    }
    if not all(summary["checks"].values()):
        raise AssertionError(summary["checks"])
    json_path = OUT / "jan2024_qa_snow_landwater_intersections.json"
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"checks": summary["checks"], "governorates": rows}, indent=2))


if __name__ == "__main__":
    main()
