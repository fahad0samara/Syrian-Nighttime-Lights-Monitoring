"""Read-only 29-month QA-by-Land/Water indicator sensitivity reconstruction."""

from __future__ import annotations
import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/rasters"
BOUNDARY = ROOT / "data/processed/boundaries/syria_adm.gpkg"
SOURCE = (
    ROOT / "data/processed/release_candidate_2026_11/national_raw_summary_29_months.csv"
)
OUT = (
    ROOT
    / "data/processed/release_candidate_2026_11/qa_lwm_indicator_sensitivity_29_months_2026_12_04"
)
TILES = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
SHAPE = (2400, 2400)
GROUPS = ("land", "water", "coastal", "unknown")
QAS = ("qa0", "qa1", "qa2", "qa255", "qa_other")
FIELDS = [
    "month",
    "region_type",
    "region_id",
    "region_name",
    "lwm_group",
    "qa_group",
    "footprint_pixels",
    "class_pixels",
    "valid_radiance_pixels",
    "valid_radiance_coverage_pct",
    "qa_share_of_group_valid_pct",
    "lwm_share_of_all_valid_pct",
    "radiance_sum_float64",
    "mean_radiance",
    "pip_gt1_count",
    "pip_gt1_pct_of_valid",
]


def month_from_name(name):
    m = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", name)
    return (
        datetime.strptime(m.group(1) + m.group(2), "%Y%j").strftime("%Y_%m")
        if m
        else None
    )


def group_masks(lwm):
    return {
        "land": np.isin(lwm, [0, 1]),
        "water": np.isin(lwm, [2, 3]),
        "coastal": lwm == 5,
        "unknown": ~np.isin(lwm, [0, 1, 2, 3, 5]),
    }


def qa_masks(qa):
    return {
        "qa0": qa == 0,
        "qa1": qa == 1,
        "qa2": qa == 2,
        "qa255": qa == 255,
        "qa_other": ~np.isin(qa, [0, 1, 2, 255]),
    }


def _metric(rad, mask):
    vals = rad[mask & np.isfinite(rad) & (rad >= 0)].astype(np.float64, copy=False)
    n = int(mask.sum())
    v = int(vals.size)
    total = float(vals.sum(dtype=np.float64))
    return {
        "footprint_pixels": n,
        "valid_radiance_pixels": v,
        "radiance_sum_float64": total,
        "pip_gt1_count": int(np.count_nonzero(vals > 1.0)),
    }


def _pct(a, b):
    return round(100.0 * a / b, 6) if b else None


def _assert_partition(parts, total, label):
    for field in (
        "footprint_pixels",
        "valid_radiance_pixels",
        "radiance_sum_float64",
        "pip_gt1_count",
    ):
        values = [part[field] for part in parts]
        if field == "radiance_sum_float64":
            if abs(sum(values) - total[field]) > 1e-7 * max(1.0, abs(total[field])):
                raise AssertionError(f"{label}: {field} partition mismatch")
        elif sum(values) != total[field]:
            raise AssertionError(f"{label}: {field} partition mismatch")


def _sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build():
    import geopandas as gpd
    import h5py
    import rasterio.features
    from rasterio.transform import from_bounds

    if not SOURCE.is_file() or not BOUNDARY.is_file():
        raise FileNotFoundError(
            "Required 29-month source summary or ADM1 boundary missing"
        )
    with SOURCE.open(encoding="utf-8-sig", newline="") as f:
        expected = list(csv.DictReader(f))
    months = [r["month"] for r in expected]
    if len(months) != 29 or len(set(months)) != 29:
        raise ValueError(f"Expected 29 unique source months, got {len(months)}")
    gdf = (
        gpd.read_file(BOUNDARY, layer="adm1_governorates")
        .to_crs("EPSG:4326")
        .sort_values("adm1_pcode")
    )
    if len(gdf) != 14 or gdf.adm1_pcode.duplicated().any():
        raise ValueError("Expected 14 unique ADM1 polygons")
    masks = {
        tile: {
            r.adm1_pcode: rasterio.features.rasterize(
                [(r.geometry, 1)],
                out_shape=SHAPE,
                transform=from_bounds(*bounds, SHAPE[1], SHAPE[0]),
                all_touched=False,
            ).astype(bool)
            for r in gdf.itertuples()
        }
        for tile, bounds in TILES.items()
    }
    granules = defaultdict(dict)
    for p in RAW.glob("VNP46A3.A*.h5"):
        month = month_from_name(p.name)
        if month in months:
            m = re.search(r"\.(h2[12]v05)\.002\.", p.name)
            if m:
                tile = m.group(1)
                if tile in granules[month]:
                    raise ValueError(f"Duplicate granule {month}/{tile}")
                granules[month][tile] = p
    missing = {
        m: sorted(set(TILES) - set(granules.get(m, {})))
        for m in months
        if set(granules.get(m, {})) != set(TILES)
    }
    if missing:
        raise FileNotFoundError(f"Incomplete tile pairs: {missing}")
    rows = []
    granule_records = []
    checks = []
    for month in months:
        regions = {
            "SYRIA": {
                "name": "Syria",
                "masks": {
                    tile: np.logical_or.reduce(list(tm.values()))
                    for tile, tm in masks.items()
                },
            }
        }
        for r in gdf.itertuples():
            regions[r.adm1_pcode] = {
                "name": r.adm1_name,
                "masks": {tile: tm[r.adm1_pcode] for tile, tm in masks.items()},
            }
        # Accumulate raw pixel counts/sums by region, LWM group and QA class.
        acc = {}
        for region in regions:
            for group in GROUPS + ("all",):
                for qa in QAS + ("all",):
                    acc[(region, group, qa)] = {
                        "footprint_pixels": 0,
                        "valid_radiance_pixels": 0,
                        "radiance_sum_float64": 0.0,
                        "pip_gt1_count": 0,
                    }
        for tile, path in granules[month].items():
            with h5py.File(path, "r") as h:
                ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                rad = ds["AllAngle_Composite_Snow_Free"][:]
                qa = ds["AllAngle_Composite_Snow_Free_Quality"][:]
                lwm = ds["Land_Water_Mask"][:]
            if rad.shape != SHAPE or qa.shape != SHAPE or lwm.shape != SHAPE:
                raise ValueError(f"Unexpected raster shape {path.name}")
            gm = group_masks(lwm)
            qm = qa_masks(qa)
            granule_records.append(
                {
                    "month": month,
                    "tile": tile,
                    "path": str(path.relative_to(ROOT)),
                    "size_bytes": path.stat().st_size,
                    "sha256": _sha256(path),
                }
            )
            for region, info in regions.items():
                spatial = info["masks"][tile]
                for group in GROUPS:
                    gmask = spatial & gm[group]
                    for qa_name in QAS:
                        qmask = gmask & qm[qa_name]
                        x = _metric(rad, qmask)
                        target = acc[(region, group, qa_name)]
                        for k in target:
                            target[k] += x[k]
                    x = _metric(rad, gmask)
                    target = acc[(region, group, "all")]
                    for k in target:
                        target[k] += x[k]
                for qa_name in QAS:
                    x = _metric(rad, spatial & qm[qa_name])
                    target = acc[(region, "all", qa_name)]
                    for k in target:
                        target[k] += x[k]
                x = _metric(rad, spatial)
                target = acc[(region, "all", "all")]
                for k in target:
                    target[k] += x[k]
            del rad, qa, lwm, gm, qm
        # Convert accumulators to rows with explicit denominators and percentages.
        for region, info in regions.items():
            overall = acc[(region, "all", "all")]
            for group in GROUPS + ("all",):
                group_total = acc[(region, group, "all")]
                for qa_name in QAS + ("all",):
                    v = acc[(region, group, qa_name)]
                    row = {
                        "month": month,
                        "region_type": "national"
                        if region == "SYRIA"
                        else "governorate",
                        "region_id": region,
                        "region_name": info["name"],
                        "lwm_group": group,
                        "qa_group": qa_name,
                        **v,
                    }
                    row["valid_radiance_coverage_pct"] = _pct(
                        v["valid_radiance_pixels"], v["footprint_pixels"]
                    )
                    row["qa_share_of_group_valid_pct"] = (
                        _pct(
                            v["valid_radiance_pixels"],
                            group_total["valid_radiance_pixels"],
                        )
                        if qa_name != "all"
                        else 100.0
                        if v["valid_radiance_pixels"]
                        else None
                    )
                    row["lwm_share_of_all_valid_pct"] = (
                        _pct(
                            v["valid_radiance_pixels"], overall["valid_radiance_pixels"]
                        )
                        if group != "all"
                        else 100.0
                        if v["valid_radiance_pixels"]
                        else None
                    )
                    row["mean_radiance"] = (
                        v["radiance_sum_float64"] / v["valid_radiance_pixels"]
                        if v["valid_radiance_pixels"]
                        else None
                    )
                    row["pip_gt1_pct_of_valid"] = _pct(
                        v["pip_gt1_count"], v["valid_radiance_pixels"]
                    )
                    rows.append(row)
            # Partition QA and LWM classes: all marginal and joint counts must reconcile.
            for group in GROUPS:
                _assert_partition(
                    [acc[(region, group, q)] for q in QAS],
                    acc[(region, group, "all")],
                    f"QA partition {month}/{region}/{group}",
                )
            for q in QAS:
                _assert_partition(
                    [acc[(region, g, q)] for g in GROUPS],
                    acc[(region, "all", q)],
                    f"LWM partition {month}/{region}/{q}",
                )
            _assert_partition(
                [acc[(region, g, "all")] for g in GROUPS],
                overall,
                f"LWM total {month}/{region}",
            )
        # National counts must equal the sum of all 14 governorates for each stratum.
        for group in GROUPS + ("all",):
            for q in QAS + ("all",):
                _assert_partition(
                    [acc[(r, group, q)] for r in regions if r != "SYRIA"],
                    acc[("SYRIA", group, q)],
                    f"National/governorate {month}/{group}/{q}",
                )
        checks.append(
            {
                "month": month,
                "regions_checked": 15,
                "qa_partition_checks": 15 * len(GROUPS),
                "lwm_partition_checks": 15 * len(QAS),
                "national_governorate_checks": len(GROUPS + ("all",))
                * len(QAS + ("all",)),
            }
        )
        print("PROCESSED", month, "rows", len(rows), flush=True)
    out_rows = sorted(
        rows,
        key=lambda r: (
            r["month"],
            r["region_type"],
            r["region_id"],
            r["lwm_group"],
            r["qa_group"],
        ),
    )
    OUT.mkdir(parents=True, exist_ok=False)
    csv_path = OUT / "qa_lwm_indicator_sensitivity.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out_rows)
    meta = {
        "audit": "29-month raw VNP46A3 Snow-Free radiance indicator sensitivity by joint QA ? Land_Water_Mask strata",
        "date": "2026-12-04",
        "months": months,
        "national_month_rows": 29,
        "governorate_month_rows": 406,
        "regions": 15,
        "lwm_groups": list(GROUPS) + ["all"],
        "qa_groups": list(QAS) + ["all"],
        "expected_output_rows": len(out_rows),
        "output_rows": len(out_rows),
        "radiance_validity": "finite and >=0; valid zero retained; exact fill -999.9 and other negative/non-finite excluded",
        "pip_definition": "strictly greater than 1.0 nW/cm2/sr divided by valid radiance pixels in the same joint QA ? LWM population",
        "qa_definitions": {
            "qa0": "Good quality",
            "qa1": "Poor quality",
            "qa2": "Gap filled",
            "qa255": "Fill",
            "qa_other": "Other/unrecognized QA codes",
        },
        "lwm_definitions": {
            "land": "codes 0 and 1",
            "water": "codes 2 and 3",
            "coastal": "code 5 kept separate",
            "unknown": "all other codes, including 255 Fill",
        },
        "spatial_method": "Pixel-center rasterization of 14 ADM1 polygons separately on h21v05/h22v05, all_touched=False; Syria national mask is the union of governorate masks per tile",
        "weighting": "unweighted pixel counts; no fractional edge or geodesic area weighting",
        "raw_granules": granule_records,
        "partition_checks": checks,
        "all_partition_checks_passed": True,
        "limitations": [
            "This is a descriptive sensitivity analysis, not independent radiometric validation or causal attribution.",
            "QA and LWM are separate categorical dimensions; only the joint cross-tab rows are intersections.",
            "Land/water/coastal/unknown populations are kept separate; coastal is not assigned to land or water.",
            "Small governorates have small pixel denominators and should not be ranked against large governorates without scale context.",
            "PIP >1 is a radiance threshold indicator, not an urban/settlement classification.",
            "Snow-covered radiance, dust residuals, LUT provenance and platform comparability are not validated by this audit.",
        ],
        "source_boundary_sha256": hashlib.sha256(BOUNDARY.read_bytes()).hexdigest(),
        "source_national_summary_sha256": hashlib.sha256(
            SOURCE.read_bytes()
        ).hexdigest(),
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "network_access": False,
        "downloads": False,
    }
    (OUT / "metadata.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return meta


if __name__ == "__main__":
    m = build()
    print(
        json.dumps(
            {
                "output": str(OUT.relative_to(ROOT)),
                "rows": m["output_rows"],
                "granules": len(m["raw_granules"]),
                "checks": len(m["partition_checks"]),
            },
            ensure_ascii=False,
        )
    )
