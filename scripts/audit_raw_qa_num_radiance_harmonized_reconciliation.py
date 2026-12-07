from pathlib import Path
from datetime import datetime
import re
import json
import collections
import numpy as np
import pandas as pd
import h5py
import geopandas as gpd
import rasterio.features
from rasterio.transform import from_bounds

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
OUT = ROOT / "data/readiness/project_closure_2026_11"
PROC = ROOT / "data/processed/release_candidate_2026_11"
TILES = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
FILL_RAD = np.float32(-999.9)
FILL_NUM = np.uint16(65535)


def main():
    outputs = [
        OUT / "raw_qa_num_radiance_harmonized_reconciliation_29_months.csv",
        OUT / "raw_qa_num_radiance_harmonized_reconciliation_29_months.json",
    ]
    existing = [p for p in outputs if p.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing evidence: " + ", ".join(map(str, existing))
        )
    OUT.mkdir(parents=True, exist_ok=True)
    gdf = (
        gpd.read_file(
            ROOT / "data/processed/boundaries/syria_adm.gpkg",
            layer="adm1_governorates",
        )
        .to_crs("EPSG:4326")
        .sort_values("adm1_pcode")
    )
    masks = {
        tile: {
            row.adm1_pcode: rasterio.features.rasterize(
                [(row.geometry, 1)],
                out_shape=(2400, 2400),
                transform=from_bounds(*bounds, 2400, 2400),
                all_touched=False,
            ).astype(bool)
            for row in gdf.itertuples()
        }
        for tile, bounds in TILES.items()
    }
    files = collections.defaultdict(dict)
    for path in RAW.glob("VNP46A3.A*.h5"):
        match = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", path.name)
        if match:
            month = datetime.strptime(match.group(1) + match.group(2), "%Y%j").strftime(
                "%Y_%m"
            )
            files[month][match.group(3)] = path

    metrics = pd.read_csv(PROC / "governorate_metrics_harmonized.csv").set_index(
        ["month", "adm1_pcode"]
    )
    quality = pd.read_csv(PROC / "governorate_quality_harmonized.csv").set_index(
        ["month", "adm1_pcode"]
    )

    def first_value(row, *names):
        for name in names:
            value = row[name]
            if pd.notna(value):
                return float(value)
        return np.nan

    rows = []
    for month, pair in sorted(files.items()):
        if set(pair) != set(TILES):
            continue
        accum = {code: {"rad": [], "num": [], "qa": []} for code in gdf.adm1_pcode}
        for tile, path in pair.items():
            with h5py.File(path, "r") as h:
                ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                rad = ds["AllAngle_Composite_Snow_Free"][:]
                qa = ds["AllAngle_Composite_Snow_Free_Quality"][:]
                num = ds["AllAngle_Composite_Snow_Free_Num"][:]
            for code, mask in masks[tile].items():
                accum[code]["rad"].append(rad[mask])
                accum[code]["qa"].append(qa[mask])
                accum[code]["num"].append(num[mask])

        for code, arrays in accum.items():
            r = np.concatenate(arrays["rad"])
            q = np.concatenate(arrays["qa"])
            n = np.concatenate(arrays["num"])
            rad_valid = np.isfinite(r) & (r >= 0) & (r != FILL_RAD)
            num_valid_sds = n != FILL_NUM
            q0, q1, q2, q255 = q == 0, q == 1, q == 2, q == 255
            rad_values = r[rad_valid].astype(np.float64)
            # Monthly production scripts calculate Num descriptive statistics on valid-radiance cells.
            num_on_valid_radiance = n[rad_valid].astype(np.float64)
            rec = {
                "month": month,
                "adm1_pcode": code,
                "raw_total": int(len(r)),
                "raw_valid_rad": int(rad_valid.sum()),
                "raw_fill_rad": int((~rad_valid).sum()),
                "raw_q0": int(q0.sum()),
                "raw_q1": int(q1.sum()),
                "raw_q2": int(q2.sum()),
                "raw_q255": int(q255.sum()),
                "raw_q0_validrad": int((q0 & rad_valid).sum()),
                "raw_q1_validrad": int((q1 & rad_valid).sum()),
                "raw_q2_validrad": int((q2 & rad_valid).sum()),
                "raw_num_sds_valid_all": int(num_valid_sds.sum()),
                "raw_num_fill_all": int((~num_valid_sds).sum()),
                "raw_num_count_on_validrad": int(rad_valid.sum()),
                "raw_num_min_on_validrad": float(num_on_valid_radiance.min())
                if len(num_on_valid_radiance)
                else None,
                "raw_num_median_on_validrad": float(np.median(num_on_valid_radiance))
                if len(num_on_valid_radiance)
                else None,
                "raw_num_mean_on_validrad": float(
                    num_on_valid_radiance.mean(dtype=np.float64)
                )
                if len(num_on_valid_radiance)
                else None,
                "raw_num_max_on_validrad": float(num_on_valid_radiance.max())
                if len(num_on_valid_radiance)
                else None,
                "raw_num_zero_on_validrad": int((num_on_valid_radiance == 0).sum()),
                "raw_rad_sum": float(rad_values.sum(dtype=np.float64)),
                "raw_rad_mean": float(rad_values.mean()) if len(rad_values) else None,
            }
            mk = metrics.loc[(month, code)]
            qk = quality.loc[(month, code)]
            comparisons = {
                "total_pixels": (rec["raw_total"], mk.total_pixels),
                "valid_pixels": (rec["raw_valid_rad"], mk.valid_pixels),
                "fill_pixels": (rec["raw_fill_rad"], mk.fill_pixels),
                "radiance_sum": (rec["raw_rad_sum"], mk.radiance_sum_float64),
                "radiance_mean": (rec["raw_rad_mean"], mk.mean_radiance),
                "q0_all": (
                    rec["raw_q0"],
                    first_value(qk, "q0_count_all", "qa_q0_all_count"),
                ),
                "q1_all": (
                    rec["raw_q1"],
                    first_value(qk, "q1_count_all", "qa_q1_all_count"),
                ),
                "q2_all": (
                    rec["raw_q2"],
                    first_value(qk, "q2_count_all", "qa_q2_all_count"),
                ),
                "q255_all": (
                    rec["raw_q255"],
                    first_value(qk, "q255_count_all", "qa_q255_all_count"),
                ),
                "q0_validrad": (
                    rec["raw_q0_validrad"],
                    first_value(qk, "q0_count_valid_rad", "qa_q0_valid_radiance_count"),
                ),
                "q1_validrad": (
                    rec["raw_q1_validrad"],
                    first_value(qk, "q1_count_valid_rad", "qa_q1_valid_radiance_count"),
                ),
                "q2_validrad": (
                    rec["raw_q2_validrad"],
                    first_value(qk, "q2_count_valid_rad", "qa_q2_valid_radiance_count"),
                ),
                "num_count_on_validrad": (
                    rec["raw_num_count_on_validrad"],
                    qk.num_valid_pixels,
                ),
                "num_fill_all": (rec["raw_num_fill_all"], qk.num_fill_count),
                "num_min_on_validrad": (rec["raw_num_min_on_validrad"], qk.num_min),
                "num_median_on_validrad": (
                    rec["raw_num_median_on_validrad"],
                    qk.num_median,
                ),
                "num_mean_on_validrad": (rec["raw_num_mean_on_validrad"], qk.num_mean),
                "num_max_on_validrad": (rec["raw_num_max_on_validrad"], qk.num_max),
            }
            for name, (raw_value, source_value) in comparisons.items():
                if pd.isna(source_value):
                    status = "UNAVAILABLE_IN_SOURCE_SCHEMA"
                    match_value = None
                else:
                    tol = (
                        0.00011
                        if name == "radiance_sum"
                        else 0.011
                        if name in ("num_mean_on_validrad", "radiance_mean")
                        else 0.00011
                        if name == "num_median_on_validrad"
                        else 0.000001
                    )
                    match_value = abs(float(raw_value) - float(source_value)) <= tol
                    status = "PASS" if match_value else "MISMATCH"
                rec[name + "_status"] = status
                rec[name + "_match"] = match_value
                rec[name + "_raw"] = raw_value
                rec[name + "_source"] = (
                    None if pd.isna(source_value) else float(source_value)
                )
            rec["all_available_comparisons_match"] = all(
                value is not False
                for key, value in rec.items()
                if key.endswith("_match")
            )
            rows.append(rec)

    if not rows:
        raise RuntimeError(
            "No complete monthly HDF5 tile pairs available for reconciliation"
        )

    csv_path = OUT / "raw_qa_num_radiance_harmonized_reconciliation_29_months.csv"
    pd.DataFrame(rows).to_csv(csv_path, index=False, encoding="utf-8-sig")
    check_names = [
        key.removesuffix("_match")
        for key in rows[0]
        if key.endswith("_match") and key != "all_available_comparisons_match"
    ]
    summary = {
        "audit": "Independent raw HDF5 recomputation versus harmonized governorate tables",
        "months": len(files),
        "rows": len(rows),
        "expected_rows": 406,
        "comparisons": {
            name: {
                "pass": sum(row[name + "_status"] == "PASS" for row in rows),
                "mismatch": sum(row[name + "_status"] == "MISMATCH" for row in rows),
                "unavailable": sum(
                    row[name + "_status"] == "UNAVAILABLE_IN_SOURCE_SCHEMA"
                    for row in rows
                ),
            }
            for name in check_names
        },
        "rows_all_available_fields_match": sum(
            row["all_available_comparisons_match"] for row in rows
        ),
        "rows_with_any_mismatch": sum(
            not row["all_available_comparisons_match"] for row in rows
        ),
        "definitions": {
            "radiance_valid": "finite, >=0, not exact float32 -999.9; zero retained",
            "num_statistics_population": "Num values selected by the monthly source workflow's valid-radiance mask; Num fill is separately counted over the full footprint",
            "qa": "Snow-Free QA categories counted independently of Num fill; QA aliases reconciled across schema versions",
            "unavailable": "Null fields in the harmonized source schema are not treated as failed comparisons",
        },
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "outputs": [
            "raw_qa_num_radiance_harmonized_reconciliation_29_months.csv",
            "raw_qa_num_radiance_harmonized_reconciliation_29_months.json",
        ],
    }
    (OUT / "raw_qa_num_radiance_harmonized_reconciliation_29_months.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    for name in check_names:
        bad = [row for row in rows if row[name + "_status"] == "MISMATCH"]
        if bad:
            print(
                "\n",
                name,
                "first mismatches",
                [
                    (
                        row["month"],
                        row["adm1_pcode"],
                        row[name + "_raw"],
                        row[name + "_source"],
                    )
                    for row in bad[:8]
                ],
            )


if __name__ == "__main__":
    main()
