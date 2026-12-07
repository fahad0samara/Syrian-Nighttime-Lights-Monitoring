from __future__ import annotations
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import h5py
import numpy as np
import geopandas as gpd
import rasterio.features
from rasterio.transform import from_bounds

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "rasters"
BOUNDARY = ROOT / "data" / "processed" / "boundaries" / "syria_adm.gpkg"
OUT = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "lut_window_monthly_impact_2026_12_05_v3"
)
DATA = "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"
TILES = {
    "h21v05": from_bounds(30.0, 30.0, 40.0, 40.0, 2400, 2400),
    "h22v05": from_bounds(40.0, 30.0, 50.0, 40.0, 2400, 2400),
}
MONTHS = {
    "2024-07": "2024183",
    "2024-08": "2024214",
    "2024-09": "2024245",
    "2024-10": "2024275",
    "2024-11": "2024306",
}
FIELDS = {
    "snow_free": (
        "AllAngle_Composite_Snow_Free",
        "AllAngle_Composite_Snow_Free_Quality",
        "AllAngle_Composite_Snow_Free_Num",
    ),
    "snow_covered": (
        "AllAngle_Composite_Snow_Covered",
        "AllAngle_Composite_Snow_Covered_Quality",
        "AllAngle_Composite_Snow_Covered_Num",
    ),
}
QA_CODES = (0, 1, 2, 255)
LWM_CODES = (0, 1, 2, 3, 5, 255)


def sha256(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def summarize(x):
    x = x[np.isfinite(x) & (x != np.float32(-999.9))]
    if not x.size:
        return {
            "n": 0,
            "mean": None,
            "median": None,
            "p95": None,
            "p99": None,
            "sum": 0.0,
        }
    return {
        "n": int(x.size),
        "mean": float(np.mean(x, dtype=np.float64)),
        "median": float(np.median(x)),
        "p95": float(np.percentile(x, 95, method="linear")),
        "p99": float(np.percentile(x, 99, method="linear")),
        "sum": float(np.sum(x, dtype=np.float64)),
    }


def attr_text(v):
    if isinstance(v, (bytes, np.bytes_)):
        return v.decode(errors="replace")
    return str(v) if v is not None else ""


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    adm0 = gpd.read_file(BOUNDARY, layer="adm0_national")
    if len(adm0) != 1:
        raise AssertionError(f"Expected one ADM0 polygon, got {len(adm0)}")
    masks = {
        tile: rasterio.features.rasterize(
            list(adm0.geometry),
            out_shape=(2400, 2400),
            transform=tr,
            fill=0,
            default_value=1,
        ).astype(bool)
        for tile, tr in TILES.items()
    }
    footprint = {t: int(m.sum()) for t, m in masks.items()}
    if footprint != {"h21v05": 837282, "h22v05": 233022}:
        raise AssertionError(f"Footprint mismatch {footprint}")
    rows = []
    qa_rows = []
    lwm_rows = []
    qa_lwm_rows = []
    pair_rows = []
    source_rows = []
    for month, doy in MONTHS.items():
        ta = {"lwm": []}
        ta.update(
            {f"{layer}_{kind}": [] for layer in FIELDS for kind in ("rad", "qa", "num")}
        )
        for tile in ("h21v05", "h22v05"):
            matches = list(RAW.glob(f"VNP46A3.A{doy}.{tile}.002.*.h5"))
            if len(matches) != 1:
                raise FileNotFoundError(f"{month} {tile}: {len(matches)} files")
            granule = matches[0]
            with h5py.File(granule, "r") as h:
                fields = h[DATA]
                a = h.attrs
                pointer = attr_text(a.get("InputPointer", b""))
                ids = [x for x in pointer.split(",") if x]
                d1 = [x.split(".")[1][1:] for x in ids if x.startswith("VNP46A1.A")]
                d2 = [x.split(".")[1][1:] for x in ids if x.startswith("VNP46A2.A")]
                source_rows.append(
                    {
                        "month": month,
                        "tile": tile,
                        "file": granule.name,
                        "sha256": sha256(granule),
                        "pge_name": attr_text(a.get("PGE_Name")),
                        "pge_version": attr_text(a.get("PGEVersion")),
                        "algorithm_version": attr_text(a.get("AlgorithmVersion")),
                        "platform": attr_text(a.get("PlatformShortName")),
                        "number_of_input_granules": attr_text(
                            a.get("NumberofInputGranules")
                        ),
                        "inputpointer_count": len(ids),
                        "inputpointer_a1_count": len(d1),
                        "inputpointer_a2_count": len(d2),
                        "inputpointer_issue_871_a1_dates": sum(
                            "2024226" <= d <= "2024272" for d in d1
                        ),
                        "inputpointer_issue_871_a2_dates": sum(
                            "2024226" <= d <= "2024279" for d in d2
                        ),
                    }
                )
                m = masks[tile]
                ta["lwm"].append(fields["Land_Water_Mask"][:][m])
                for layer, (rn, qn, nn) in FIELDS.items():
                    ta[f"{layer}_rad"].append(fields[rn][:][m])
                    ta[f"{layer}_qa"].append(fields[qn][:][m])
                    ta[f"{layer}_num"].append(fields[nn][:][m])
        ar = {k: np.concatenate(v) for k, v in ta.items()}
        lwm = ar["lwm"]
        for layer in FIELDS:
            rad, qa, num = ar[f"{layer}_rad"], ar[f"{layer}_qa"], ar[f"{layer}_num"]
            valid = np.isfinite(rad) & (rad != np.float32(-999.9))
            s = summarize(rad)
            rows.append(
                {
                    "month": month,
                    "layer": layer,
                    "total_pixels": int(rad.size),
                    "valid_pixels": int(valid.sum()),
                    "fill_pixels": int((~valid).sum()),
                    "valid_pct": float(valid.mean() * 100),
                    **s,
                    "positive_pixels": int((valid & (rad > 0)).sum()),
                    "zero_pixels": int((valid & (rad == 0)).sum()),
                    "valid_num_mean": float(np.mean(num[valid], dtype=np.float64))
                    if valid.any()
                    else None,
                    "valid_num_median": float(np.median(num[valid]))
                    if valid.any()
                    else None,
                }
            )
            for code in QA_CODES:
                mask = valid & (qa == code)
                st = summarize(rad[mask])
                qa_rows.append(
                    {
                        "month": month,
                        "layer": layer,
                        "qa": code,
                        "qa_pixels": int((qa == code).sum()),
                        "valid_pixels": int(mask.sum()),
                        "valid_pct_total": float(mask.sum() / rad.size * 100),
                        "mean": st["mean"],
                        "median": st["median"],
                        "p95": st["p95"],
                    }
                )
            for code in LWM_CODES:
                mask = valid & (lwm == code)
                st = summarize(rad[mask])
                lwm_rows.append(
                    {
                        "month": month,
                        "layer": layer,
                        "lwm": code,
                        "valid_pixels": int(mask.sum()),
                        "mean": st["mean"],
                        "median": st["median"],
                        "p95": st["p95"],
                    }
                )
            for qcode in QA_CODES:
                for lcode in LWM_CODES:
                    mask = valid & (qa == qcode) & (lwm == lcode)
                    st = summarize(rad[mask])
                    qa_lwm_rows.append(
                        {
                            "month": month,
                            "layer": layer,
                            "qa": qcode,
                            "lwm": lcode,
                            "valid_pixels": int(mask.sum()),
                            "mean": st["mean"],
                            "median": st["median"],
                            "p95": st["p95"],
                        }
                    )
        sf, sc = ar["snow_free_rad"], ar["snow_covered_rad"]
        sfq, scq = ar["snow_free_qa"], ar["snow_covered_qa"]
        common = (
            np.isfinite(sf)
            & (sf != np.float32(-999.9))
            & np.isfinite(sc)
            & (sc != np.float32(-999.9))
            & np.isin(lwm, (0, 1))
            & (sfq == 0)
            & (scq == 0)
        )
        pair_rows.append(
            {
                "month": month,
                "common_valid_qa0_land_pixels": int(common.sum()),
                "snow_free_mean_common": float(np.mean(sf[common], dtype=np.float64))
                if common.any()
                else None,
                "snow_covered_mean_common": float(np.mean(sc[common], dtype=np.float64))
                if common.any()
                else None,
                "snow_free_median_common": float(np.median(sf[common]))
                if common.any()
                else None,
                "snow_covered_median_common": float(np.median(sc[common]))
                if common.any()
                else None,
                "interpretation": "Descriptive paired-support diagnostic only; Snow-Free and Snow-Covered are separate product composites, not interchangeable observations.",
            }
        )
    checks = []
    ref = ROOT / "data" / "processed" / "viirs"
    for month in ("2024-08", "2024-09", "2024-10"):
        stem = month.replace("-", "_")
        with (ref / stem / f"national_metrics_{stem}.csv").open(
            encoding="utf-8-sig", newline=""
        ) as f:
            expected = next(csv.DictReader(f))
        observed = next(
            r for r in rows if r["month"] == month and r["layer"] == "snow_free"
        )
        for field in ("total_pixels", "valid_pixels", "fill_pixels"):
            exp = int(expected[field])
            obs = int(observed[field])
            checks.append(
                {
                    "month": month,
                    "field": field,
                    "expected": exp,
                    "observed": obs,
                    "pass": exp == obs,
                }
            )
        for field, outfield in (
            ("radiance_sum_float64", "sum"),
            ("mean_radiance", "mean"),
        ):
            exp = float(expected[field])
            obs = float(observed[outfield])
            checks.append(
                {
                    "month": month,
                    "field": field,
                    "expected": exp,
                    "observed": obs,
                    "abs_diff": abs(exp - obs),
                    "pass": abs(exp - obs) <= 5.1e-5,
                }
            )
    temporal_changes = []
    snow_free_by_month = {r["month"]: r for r in rows if r["layer"] == "snow_free"}
    snow_covered_qa2 = {
        r["month"]: r["valid_pct_total"]
        for r in qa_rows
        if r["layer"] == "snow_covered" and r["qa"] == 2
    }
    snow_free_qa0 = {
        r["month"]: r["valid_pct_total"]
        for r in qa_rows
        if r["layer"] == "snow_free" and r["qa"] == 0
    }
    for previous, current in zip(list(MONTHS)[:-1], list(MONTHS)[1:]):
        a, b = snow_free_by_month[previous], snow_free_by_month[current]
        temporal_changes.append(
            {
                "from_month": previous,
                "to_month": current,
                "snow_free_mean_pct_change": (b["mean"] / a["mean"] - 1.0) * 100.0,
                "snow_free_p95_pct_change": (b["p95"] / a["p95"] - 1.0) * 100.0,
                "positive_pixel_count_pct_change": (
                    b["positive_pixels"] / a["positive_pixels"] - 1.0
                )
                * 100.0,
                "observation_count_mean_pct_change": (
                    b["valid_num_mean"] / a["valid_num_mean"] - 1.0
                )
                * 100.0,
                "snow_free_qa0_pct": snow_free_qa0[current],
                "snow_covered_qa2_gapfill_pct": snow_covered_qa2[current],
                "interpretation": "Temporal co-movement only; not a causal attribution to LUT, geolocation, or environmental drivers.",
            }
        )
    payload = {
        "audit": "LUT-window monthly VIIRS radiance, QA, LWM, and snow-regime impact diagnostic",
        "date_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Read-only recalculation from five monthly VNP46A3 HDF5 months (Jul-Nov 2024), national Syria ADM0 mask, both h21v05/h22v05 tiles. Detailed QA/LWM/snow diagnostics focus on Aug-Oct event months.",
        "national_footprint": footprint,
        "source_granules": source_rows,
        "monthly_layer_metrics": rows,
        "qa_stratified_metrics": qa_rows,
        "lwm_stratified_metrics": lwm_rows,
        "qa_lwm_cross_tab": qa_lwm_rows,
        "paired_snow_regime_diagnostic": pair_rows,
        "temporal_change_summary": temporal_changes,
        "reconciliation_to_existing_aug_oct_snow_free_summaries": checks,
        "all_reconciliations_pass": all(x["pass"] for x in checks),
        "limitations": [
            "Monthly VNP46A3 InputPointer lists contributing daily VNP46A1/A2 granules but cannot attribute monthly pixel values to individual daily inputs.",
            "PGE556 2.0.5 metadata is monthly product processing provenance, not proof every daily input used a corrected L1B LUT.",
            "These are SNPP VNP46A3 products; no matching NOAA-20 monthly HDF5 was present in the local raw raster folder.",
            "Snow-Free and Snow-Covered are separate composites; paired comparison is descriptive, not a causal calibration test.",
            "This is a national raster-footprint summary, not a population-weighted or built-up-area-only estimate.",
        ],
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
        "downloads": False,
        "gate_disposition": "OPEN_LUT_PIXEL_IMPACT_NOT_CAUSALLY_IDENTIFIED",
        "release_status": "PARTIALLY_COMPLETE",
    }
    (OUT / "lut_window_monthly_impact.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    for filename, records in [
        ("monthly_layer_metrics.csv", rows),
        ("qa_stratified_metrics.csv", qa_rows),
        ("lwm_stratified_metrics.csv", lwm_rows),
        ("qa_lwm_cross_tab.csv", qa_lwm_rows),
        ("paired_snow_regime_diagnostic.csv", pair_rows),
        ("temporal_change_summary.csv", temporal_changes),
        ("source_granule_provenance.csv", source_rows),
        ("reconciliation_checks.csv", checks),
    ]:
        if records:
            keys = list(dict.fromkeys(k for r in records for k in r))
            with (OUT / filename).open("w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=keys)
                w.writeheader()
                w.writerows(records)
    lines = [
        "# LUT-window monthly impact diagnostic",
        "",
        f"Generated: {payload['date_utc']}",
        "",
        "## Scope",
        payload["scope"],
        "",
        f"All checks pass: {payload['all_reconciliations_pass']}",
        "",
        "| Month | Layer | Valid % | Mean | Median | P95 |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['month']} | {r['layer']} | {r['valid_pct']:.4f} | {r['mean']:.6f} | {r['median']:.6f} | {r['p95']:.6f} |"
        )
    lines += [
        "",
        "QA and LWM stratification: see qa_stratified_metrics.csv, lwm_stratified_metrics.csv, and qa_lwm_cross_tab.csv.",
        "",
        "## Interpretation limits",
    ]
    lines += ["- " + x for x in payload["limitations"]]
    lines += [
        "",
        f"Gate: {payload['gate_disposition']}",
        "No raw or production files were modified.",
    ]
    (OUT / "lut_window_monthly_impact.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "output_dir": str(OUT.relative_to(ROOT)),
                "months": len(MONTHS),
                "monthly_layer_rows": len(rows),
                "qa_rows": len(qa_rows),
                "lwm_rows": len(lwm_rows),
                "pair_rows": len(pair_rows),
                "source_granules": len(source_rows),
                "reconciliation_pass": payload["all_reconciliations_pass"],
                "reconciliation_checks": checks,
                "pge_versions": sorted({x["pge_version"] for x in source_rows}),
                "raw_inputs_modified": False,
                "production_outputs_modified": False,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
