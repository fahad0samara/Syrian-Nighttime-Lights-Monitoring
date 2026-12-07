from pathlib import Path
from datetime import datetime
import re
import csv
import json
import collections
import numpy as np
import h5py
import geopandas as gpd
import rasterio.features
from rasterio.transform import from_bounds

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
OUT = ROOT / "data/readiness/project_closure_2026_11"
TILES = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
SHAPE = (2400, 2400)
FILL_RAD = np.float32(-999.9)
FILL_NUM = np.uint16(65535)
FILL_QA = np.uint8(255)
FILL_PLATFORM = np.uint8(255)


def main():
    output_paths = [
        OUT / "snow_qa_num_platform_29_months.csv",
        OUT / "snow_qa_num_platform_29_months_summary.json",
    ]
    existing = [path for path in output_paths if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing evidence: "
            + ", ".join(str(path) for path in existing)
        )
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
    granules = collections.defaultdict(dict)
    for path in RAW.glob("VNP46A3.A*.h5"):
        match = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", path.name)
        if match:
            month = datetime.strptime(match.group(1) + match.group(2), "%Y%j").strftime(
                "%Y_%m"
            )
            granules[month][match.group(3)] = path

    rows = []
    snow_free_qa1_num_gt3_hist = collections.Counter()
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
                arrays = {
                    "sf_rad": ds["AllAngle_Composite_Snow_Free"][:],
                    "sc_rad": ds["AllAngle_Composite_Snow_Covered"][:],
                    "sf_qa": ds["AllAngle_Composite_Snow_Free_Quality"][:],
                    "sc_qa": ds["AllAngle_Composite_Snow_Covered_Quality"][:],
                    "sf_num": ds["AllAngle_Composite_Snow_Free_Num"][:],
                    "sc_num": ds["AllAngle_Composite_Snow_Covered_Num"][:],
                    "platform": ds["DNB_Platform"][:],
                }
            for pcode, mask in masks[tile].items():
                a = {k: v[mask] for k, v in arrays.items()}
                sfv = (
                    np.isfinite(a["sf_rad"])
                    & (a["sf_rad"] >= 0)
                    & (a["sf_rad"] != FILL_RAD)
                )
                scv = (
                    np.isfinite(a["sc_rad"])
                    & (a["sc_rad"] >= 0)
                    & (a["sc_rad"] != FILL_RAD)
                )
                sfnumv = a["sf_num"] != FILL_NUM
                scnumv = a["sc_num"] != FILL_NUM
                sfqa, scqa = a["sf_qa"], a["sc_qa"]
                sfq0, sfq1, sfq2 = sfqa == 0, sfqa == 1, sfqa == 2
                scq0, scq1, scq2 = scqa == 0, scqa == 1, scqa == 2
                sfqa_other = ~np.isin(sfqa, [0, 1, 2, FILL_QA])
                scqa_other = ~np.isin(scqa, [0, 1, 2, FILL_QA])
                sf_num_gt3 = sfnumv & (a["sf_num"] > 3)
                sf_num_le3 = sfnumv & (a["sf_num"] <= 3)
                snow_free_qa1_num_gt3_hist.update(
                    int(v) for v in a["sf_num"][sfq1 & sf_num_gt3 & sfv]
                )
                sc_num_gt3 = scnumv & (a["sc_num"] > 3)
                sc_num_le3 = scnumv & (a["sc_num"] <= 3)
                platform = a["platform"]
                rec = by_gov[pcode]
                values = {
                    "footprint_pixels": len(mask.nonzero()[0]),
                    "snow_free_valid_radiance": int(sfv.sum()),
                    "snow_covered_valid_radiance": int(scv.sum()),
                    "snow_free_fill_radiance": int((~sfv).sum()),
                    "snow_covered_fill_radiance": int((~scv).sum()),
                    "both_snow_layers_valid": int((sfv & scv).sum()),
                    "snow_free_qa0": int(sfq0.sum()),
                    "snow_free_qa1": int(sfq1.sum()),
                    "snow_free_qa2": int(sfq2.sum()),
                    "snow_free_qa255": int((sfqa == FILL_QA).sum()),
                    "snow_free_qa_other_codes": int(sfqa_other.sum()),
                    "snow_covered_qa0": int(scq0.sum()),
                    "snow_covered_qa1": int(scq1.sum()),
                    "snow_covered_qa2": int(scq2.sum()),
                    "snow_covered_qa255": int((scqa == FILL_QA).sum()),
                    "snow_covered_qa_other_codes": int(scqa_other.sum()),
                    "snow_free_num_valid": int(sfnumv.sum()),
                    "snow_free_num_fill": int((~sfnumv).sum()),
                    "snow_free_num_gt3": int(sf_num_gt3.sum()),
                    "snow_free_num_le3": int(sf_num_le3.sum()),
                    "snow_covered_num_valid": int(scnumv.sum()),
                    "snow_covered_num_fill": int((~scnumv).sum()),
                    "snow_covered_num_gt3": int(sc_num_gt3.sum()),
                    "snow_covered_num_le3": int(sc_num_le3.sum()),
                    "snow_free_qa0_num_le3_cross_tab": int((sfq0 & sf_num_le3).sum()),
                    "snow_free_qa1_num_gt3_cross_tab": int((sfq1 & sf_num_gt3).sum()),
                    "snow_free_qa1_num_gt3_cross_tab_valid_radiance": int(
                        (sfq1 & sf_num_gt3 & sfv).sum()
                    ),
                    "snow_covered_qa0_num_le3_cross_tab": int(
                        (scq0 & sc_num_le3).sum()
                    ),
                    "snow_covered_qa1_num_gt3_cross_tab": int(
                        (scq1 & sc_num_gt3).sum()
                    ),
                    "snow_covered_qa1_num_gt3_cross_tab_valid_radiance": int(
                        (scq1 & sc_num_gt3 & scv).sum()
                    ),
                    "snow_free_qa0_valid_radiance": int((sfq0 & sfv).sum()),
                    "snow_free_qa1_valid_radiance": int((sfq1 & sfv).sum()),
                    "snow_free_qa2_valid_radiance": int((sfq2 & sfv).sum()),
                    "snow_covered_qa0_valid_radiance": int((scq0 & scv).sum()),
                    "snow_covered_qa1_valid_radiance": int((scq1 & scv).sum()),
                    "snow_covered_qa2_valid_radiance": int((scq2 & scv).sum()),
                    "snow_free_qa0_radiance_sum": float(
                        a["sf_rad"][sfq0 & sfv].astype(np.float64).sum(dtype=np.float64)
                    ),
                    "snow_free_qa1_radiance_sum": float(
                        a["sf_rad"][sfq1 & sfv].astype(np.float64).sum(dtype=np.float64)
                    ),
                    "snow_free_qa2_radiance_sum": float(
                        a["sf_rad"][sfq2 & sfv].astype(np.float64).sum(dtype=np.float64)
                    ),
                    "snow_covered_qa0_radiance_sum": float(
                        a["sc_rad"][scq0 & scv].astype(np.float64).sum(dtype=np.float64)
                    ),
                    "snow_covered_qa1_radiance_sum": float(
                        a["sc_rad"][scq1 & scv].astype(np.float64).sum(dtype=np.float64)
                    ),
                    "snow_covered_qa2_radiance_sum": float(
                        a["sc_rad"][scq2 & scv].astype(np.float64).sum(dtype=np.float64)
                    ),
                    "both_layers_qa0_valid": int((sfq0 & scq0 & sfv & scv).sum()),
                    "platform_class0_suomi_npp": int((platform == 0).sum()),
                    "platform_class1_noaa20": int((platform == 1).sum()),
                    "platform_class2_noaa21": int((platform == 2).sum()),
                    "platform_class3_noaa20_noaa21_combined": int(
                        (platform == 3).sum()
                    ),
                    "platform_class255_fill": int((platform == FILL_PLATFORM).sum()),
                    "platform_other_codes": int(
                        (~np.isin(platform, [0, 1, 2, 3, 255])).sum()
                    ),
                    "snow_free_radiance_sum_valid": float(
                        a["sf_rad"][sfv].astype(np.float64).sum(dtype=np.float64)
                    ),
                    "snow_covered_radiance_sum_valid": float(
                        a["sc_rad"][scv].astype(np.float64).sum(dtype=np.float64)
                    ),
                    "paired_valid_pixel_count": int((sfv & scv).sum()),
                    "paired_snow_free_radiance_sum": float(
                        a["sf_rad"][sfv & scv].astype(np.float64).sum(dtype=np.float64)
                    ),
                    "paired_snow_covered_radiance_sum": float(
                        a["sc_rad"][sfv & scv].astype(np.float64).sum(dtype=np.float64)
                    ),
                }
                rec.update(
                    {
                        k: rec.get(k, 0) + v
                        if isinstance(v, (int, float)) and v is not None
                        else v
                        for k, v in values.items()
                    }
                )
        for rec in by_gov.values():
            rec["snow_free_mean_radiance_valid"] = (
                (rec["snow_free_radiance_sum_valid"] / rec["snow_free_valid_radiance"])
                if rec["snow_free_valid_radiance"]
                else None
            )
            rec["snow_covered_mean_radiance_valid"] = (
                (
                    rec["snow_covered_radiance_sum_valid"]
                    / rec["snow_covered_valid_radiance"]
                )
                if rec["snow_covered_valid_radiance"]
                else None
            )
            rec["paired_mean_snow_free"] = (
                (rec["paired_snow_free_radiance_sum"] / rec["paired_valid_pixel_count"])
                if rec["paired_valid_pixel_count"]
                else None
            )
            rec["paired_mean_snow_covered"] = (
                (
                    rec["paired_snow_covered_radiance_sum"]
                    / rec["paired_valid_pixel_count"]
                )
                if rec["paired_valid_pixel_count"]
                else None
            )
            rows.append(rec)
        print(month, "governorates", len(by_gov), flush=True)

    if not rows:
        raise RuntimeError("No complete monthly granule pairs found")
    fields = list(rows[0])
    csv_path = OUT / "snow_qa_num_platform_29_months.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    # Independent internal accounting and platform/QA summary
    totals = collections.Counter()
    for r in rows:
        for k, v in r.items():
            if isinstance(v, (int, float)) and v is not None and "mean" not in k:
                totals[k] += v
    months = sorted({r["month"] for r in rows})
    checks = {
        "governorate_month_rows_406": len(rows) == 406,
        "all_months_29": len(months) == 29,
        "platform_classes_partition_footprint": all(
            r["platform_class0_suomi_npp"]
            + r["platform_class1_noaa20"]
            + r["platform_class2_noaa21"]
            + r["platform_class3_noaa20_noaa21_combined"]
            + r["platform_class255_fill"]
            + r["platform_other_codes"]
            == r["footprint_pixels"]
            for r in rows
        ),
        "qa_classes_partition_footprint": all(
            r["snow_free_qa0"]
            + r["snow_free_qa1"]
            + r["snow_free_qa2"]
            + r["snow_free_qa255"]
            + r["snow_free_qa_other_codes"]
            == r["footprint_pixels"]
            and r["snow_covered_qa0"]
            + r["snow_covered_qa1"]
            + r["snow_covered_qa2"]
            + r["snow_covered_qa255"]
            + r["snow_covered_qa_other_codes"]
            == r["footprint_pixels"]
            for r in rows
        ),
        "num_valid_fill_partition_footprint": all(
            r["snow_free_num_valid"] + r["snow_free_num_fill"] == r["footprint_pixels"]
            and r["snow_covered_num_valid"] + r["snow_covered_num_fill"]
            == r["footprint_pixels"]
            for r in rows
        ),
        "radiance_valid_fill_partition_footprint": all(
            r["snow_free_valid_radiance"] + r["snow_free_fill_radiance"]
            == r["footprint_pixels"]
            and r["snow_covered_valid_radiance"] + r["snow_covered_fill_radiance"]
            == r["footprint_pixels"]
            for r in rows
        ),
    }
    structural_keys = tuple(checks)
    quality_means = {}
    for layer in ("snow_free", "snow_covered"):
        for qa in (0, 1, 2):
            count = totals[f"{layer}_qa{qa}_valid_radiance"]
            radiance_sum = totals[f"{layer}_qa{qa}_radiance_sum"]
            quality_means[f"{layer}_qa{qa}"] = {
                "valid_radiance_pixels": int(count),
                "mean_radiance": float(radiance_sum / count) if count else None,
            }
    summary = {
        "months": len(months),
        "governorate_month_rows": len(rows),
        "method": "Raw VNP46A3 C2 HDF5; same pixel-center governorate masks; radiance valid only if finite and >=0 and not exact -999.9; Num fill 65535; QA fill 255; platform fill 255.",
        "qa_num_semantics_reference": "NASA Black Marble Collection 2.0 User Guide and raw HDF5 SDS attributes: QA=0 Good quality; QA=1 Poor quality; QA=2 Gap filled; QA=255 Fill. Num is a separate number-of-observations field (valid 0-65534; fill 65535). No deterministic threshold mapping between QA and Num is specified; their cross-tab is descriptive only.",
        "platform_codes": {
            "0": "Suomi-NPP",
            "1": "NOAA-20",
            "2": "NOAA-21",
            "3": "NOAA-20 and NOAA-21 combined",
            "255": "Fill",
        },
        "checks": checks,
        "all_structural_checks_pass": all(checks[k] for k in structural_keys),
        "qa_num_cross_tab_interpretation": "QA quality classes and Num observation counts are separate fields; combinations such as QA=1 with Num>3 are not contradictions.",
        "snow_free_qa1_num_gt3_cross_tab": {
            "cross_tab_pixels": int(totals["snow_free_qa1_num_gt3_cross_tab"]),
            "cross_tab_valid_radiance_pixels": int(
                totals["snow_free_qa1_num_gt3_cross_tab_valid_radiance"]
            ),
            "qa1_valid_radiance_pixels": int(totals["snow_free_qa1_valid_radiance"]),
            "share_of_snow_free_qa1_valid_radiance_pct": float(
                100
                * totals["snow_free_qa1_num_gt3_cross_tab_valid_radiance"]
                / totals["snow_free_qa1_valid_radiance"]
            )
            if totals["snow_free_qa1_valid_radiance"]
            else None,
            "num_value_histogram": dict(sorted(snow_free_qa1_num_gt3_hist.items())),
            "status": "DESCRIPTIVE_CROSS_TAB_NOT_CONFLICT",
        },
        "qa_num_cross_tab_counts": {
            "snow_free_qa0_num_le3": int(totals["snow_free_qa0_num_le3_cross_tab"]),
            "snow_free_qa1_num_gt3": int(totals["snow_free_qa1_num_gt3_cross_tab"]),
            "snow_covered_qa0_num_le3": int(
                totals["snow_covered_qa0_num_le3_cross_tab"]
            ),
            "snow_covered_qa1_num_gt3": int(
                totals["snow_covered_qa1_num_gt3_cross_tab"]
            ),
        },
        "quality_strata_radiance_means": quality_means,
        "platform_pixel_counts": {
            "suomi_npp": int(totals["platform_class0_suomi_npp"]),
            "noaa20": int(totals["platform_class1_noaa20"]),
            "noaa21": int(totals["platform_class2_noaa21"]),
            "noaa20_noaa21_combined": int(
                totals["platform_class3_noaa20_noaa21_combined"]
            ),
            "fill": int(totals["platform_class255_fill"]),
        },
        "totals": dict(totals),
        "interpretation_limits": [
            "Snow-covered and snow-free composites describe separate temporal observation subsets; their difference is not a direct estimate of residual snow contamination in the snow-free composite.",
            "QA=1 means Poor quality, not <=3 observations. Num is an independent observation count; do not infer QA class from Num or label QA/Num cross-tab combinations as conflicts.",
            "DNB_Platform class counts describe platform attribution in the monthly composite; they do not constitute radiometric cross-calibration.",
            "This VNP46A3 archive has no per-pixel aerosol optical depth or dust concentration layer; independent daily/ancillary data are needed for dust attribution.",
        ],
        "output": str(csv_path.relative_to(ROOT)),
    }
    summary_path = OUT / "snow_qa_num_platform_29_months_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("SUMMARY", json.dumps(summary), flush=True)
    if not all(checks[k] for k in structural_keys):
        raise SystemExit(
            "A structural audit check failed; inspect output before interpretation."
        )


if __name__ == "__main__":
    main()
