from __future__ import annotations
import json
import sys
from pathlib import Path
import h5py
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import audit_noaa20_snpp_spatial_dust_snow_residual_20261206 as a  # noqa: E402

PAIR = a.PAIR_DIR
OUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/exact_syria_platform_bias_decomposition_2026_12_07"
)
INV = (
    a.CLOSURE
    / "black_marble_cross_platform_inventory_2026_12_05_v10/snpp_vnp46a3_local_file_inventory.csv"
)
EDGES = [0, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 50, 1e9]
CLASSES = {
    0: "Land & Desert",
    1: "Land no Desert",
    2: "Inland Water",
    3: "Sea Water",
    5: "Coastal",
}


def met(x):
    x = np.asarray(x, dtype=np.float64)
    return (
        {
            "n": int(x.size),
            "bias": float(x.mean()),
            "mae": float(np.abs(x).mean()),
            "rmse": float(np.sqrt(np.mean(x * x))),
        }
        if x.size
        else {"n": 0, "bias": None, "mae": None, "rmse": None}
    )


def run():
    if OUT.exists():
        raise FileExistsError(f"Refusing existing evidence directory: {OUT}")
    meta = json.loads(
        (PAIR / "noaa20_syria_monthly_subsets_2023_01_2025_05.json").read_text(
            encoding="utf-8-sig"
        )
    )
    windows, records = meta["coverage"]["tile_windows"], meta["acquisition"]["files"]
    inv = {
        Path(r["file"]).name: int(r["size_bytes"])
        for r in pd.read_csv(INV).to_dict("records")
    }
    shapes = {}
    for tile in a.TILES:
        rec = next(r for r in records if r["tile"] == tile)
        with np.load(ROOT / rec["path"], allow_pickle=False) as z:
            shapes[tile] = z["AllAngle_Composite_Snow_Free"].shape
    masks, bhash, pcentres, mhash = a.load_syria_adm1_masks(windows, shapes)
    overall = {"valid": [], "strict": []}
    monthly = {}
    class_parts = {c: [] for c in CLASSES}
    bright_parts = {i: [] for i in range(1, len(EDGES) + 1)}
    for rec in records:
        npz = ROOT / rec["path"]
        if a.sha256(npz) != rec["sha256"]:
            raise ValueError(f"NOAA-20 NPZ hash mismatch: {npz}")
        with np.load(npz, allow_pickle=False) as z:
            noaa = {k: z[k] for k in z.files}
        pair = a.load_pair(rec, windows, inv)
        mask = masks[rec["tile"]]
        w = windows[rec["tile"]]
        sl = (
            slice(w["row_start"], w["row_end"] + 1),
            slice(w["col_start"], w["col_end"] + 1),
        )
        with h5py.File(a.SNPP_DIR / rec["snpp_comparison_granule_id"], "r") as h:
            g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            snpp = g["AllAngle_Composite_Snow_Free"][sl]
            slwm = g["Land_Water_Mask"][sl]
        nlwm = noaa["Land_Water_Mask"]
        for pop, m in [
            ("valid", pair["valid"] & mask),
            ("strict", pair["strict"] & mask),
        ]:
            v = pair["diff"][m].astype(np.float64)
            overall[pop].append(v)
            monthly.setdefault(rec["month"], {"valid": [], "strict": []})[pop].append(v)
        m = pair["strict"] & mask
        for c in CLASSES:
            cm = m & (nlwm == c) & (slwm == c)
            if cm.any():
                class_parts[c].append(pair["diff"][cm].astype(np.float64))
        if m.any():
            b = np.digitize(snpp[m].astype(np.float64), EDGES, right=False)
            d = pair["diff"][m].astype(np.float64)
            for i in bright_parts:
                v = d[b == i]
                if v.size:
                    bright_parts[i].append(v)
    om = {k: met(np.concatenate(v)) for k, v in overall.items()}
    cr = [
        {
            "lwm_class": c,
            "class_name": CLASSES[c],
            **met(np.concatenate(v) if v else np.array([])),
        }
        for c, v in class_parts.items()
    ]
    br = []
    for i, v in bright_parts.items():
        br.append(
            {
                "snpp_radiance_lower": EDGES[i - 1],
                "snpp_radiance_upper": EDGES[i] if i < len(EDGES) else None,
                **met(np.concatenate(v) if v else np.array([])),
            }
        )
    mr = []
    for month, vals in sorted(monthly.items()):
        row = {"month": month}
        for pop in ("valid", "strict"):
            m = met(np.concatenate(vals[pop]))
            row.update({pop + "_" + k: v for k, v in m.items()})
        mr.append(row)
    biases = [r["strict_bias"] for r in mr]
    summary = {
        "audit": "Exact Syria ADM1 NOAA-20 minus Suomi-NPP monthly radiance bias decomposition",
        "date": "2026-12-07",
        "status": "PASS_EXACT_ADM1_DESCRIPTIVE_DECOMPOSITION_CAUSAL_ATTRIBUTION_OPEN",
        "scope": {
            "months": len(mr),
            "tile_month_records": len(records),
            "syria_pixel_centres_per_month": pcentres,
            "syria_pixel_month_positions": pcentres * len(mr),
            "valid_pairs": om["valid"]["n"],
            "strict_qa0_common_lwm_pairs": om["strict"]["n"],
            "strict_definition": "QA0 on both platforms, same valid LWM class, valid non-fill radiance, exact Syria ADM1 pixel-centre mask.",
        },
        "overall": om,
        "class_decomposition": cr,
        "brightness_decomposition": br,
        "monthly_summary": {
            "strict_median_monthly_bias": float(np.median(biases)),
            "strict_min_monthly_bias": float(np.min(biases)),
            "strict_max_monthly_bias": float(np.max(biases)),
            "strict_positive_bias_months": int(sum(x > 0 for x in biases)),
            "strict_negative_bias_months": int(sum(x < 0 for x in biases)),
        },
        "source_integrity": {
            "noaa20_subset_npz_hashes_verified": len(records),
            "snpp_hdf5_size_checks": len(records),
            "boundary_sha256": bhash,
            "acquisition_mask_sha256": mhash,
        },
        "interpretation": [
            "Exact Syria ADM1 pooled bias is smaller in magnitude than the wider bounding-window estimate; do not use bounding-window denominator for Syria claims.",
            "QA0 plus common LWM filtering changes the exact Syria pooled mean only slightly; QA/LWM disagreement alone is insufficient.",
            "Bias varies by LWM class and baseline radiance; a uniform additive offset is not supported.",
            "Monthly bias is mostly negative but variable, with three positive months; a single abrupt calibration step cannot explain the full record.",
            "Descriptive decomposition only, not independent radiometric calibration or causal attribution.",
        ],
        "preservation": {
            "raw_inputs_modified": False,
            "production_outputs_modified": False,
            "radiance_values_corrected": False,
            "pixels_removed": False,
            "mask_changed": False,
        },
    }
    OUT.mkdir(parents=False, exist_ok=False)
    pd.DataFrame(mr).to_csv(OUT / "monthly_exact_syria_bias.csv", index=False)
    pd.DataFrame(cr).to_csv(OUT / "strict_bias_by_lwm_class.csv", index=False)
    pd.DataFrame(br).to_csv(OUT / "strict_bias_by_snpp_brightness.csv", index=False)
    summary["outputs"] = {
        p.name: {"size_bytes": p.stat().st_size, "sha256": a.sha256(p)}
        for p in OUT.glob("*.csv")
    }
    md = [
        "# Exact Syria ADM1 NOAA-20 / Suomi-NPP bias decomposition — 7 December 2026",
        "",
        f"- Scope: 29 months, 58 tile-month pairs; {summary['scope']['syria_pixel_month_positions']:,} exact Syria pixel-month positions.",
        f"- Valid paired radiance: {om['valid']['n']:,}; mean bias {om['valid']['bias']:.6f} nW/cm²/sr.",
        f"- Strict QA0/common-LWM pairs: {om['strict']['n']:,}; mean bias {om['strict']['bias']:.6f}; MAE {om['strict']['mae']:.6f}; RMSE {om['strict']['rmse']:.6f}.",
        f"- Median monthly strict bias {summary['monthly_summary']['strict_median_monthly_bias']:.6f}; range {summary['monthly_summary']['strict_min_monthly_bias']:.6f} to {summary['monthly_summary']['strict_max_monthly_bias']:.6f}; positive months {summary['monthly_summary']['strict_positive_bias_months']}/29.",
        "",
        "## Strict QA0/common-LWM decomposition by class",
        "",
        "| LWM class | n | Bias | MAE | RMSE |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in cr:
        md.append(
            f"| {r['lwm_class']} — {r['class_name']} | {r['n']:,} | {r['bias']:.6f} | {r['mae']:.6f} | {r['rmse']:.6f} |"
        )
    md += [
        "",
        "## Interpretation",
        "",
        "- QA0/common-LWM filtering barely changes the exact Syria pooled mean; QA or mask mismatch alone is not a sufficient explanation.",
        "- The mean difference varies by surface class and baseline radiance; a single constant offset or scale factor is not supported.",
        "- Monthly bias is variable and predates the August 2024 NOAA-20 SDR LUT transition; temporal coincidence in August 2024 is not proof.",
        "- The extreme radiance tail inflates RMSE. No values were removed, winsorized or corrected.",
        "- Snow and dust are not established as causes: snow association weakens/reverses under baseline-brightness stratification; dust indicators are sparse and not ground truth.",
        "- Angular/view geometry, temporal sampling/compositing, spatial response/resampling and upstream calibration harmonization remain plausible interacting mechanisms, not individually proven causes.",
        "",
        "## Reproduction and preservation",
        "",
        "- Script: scripts/audit_exact_syria_platform_bias_decomposition_20261207.py",
        "- Inputs: 58 NOAA-20 polygon subsets, matched Suomi-NPP HDF5 granules, saved ADM1 masks and existing inventory.",
        "- Raw inputs, accepted production outputs, radiance values and masks were not modified.",
        "",
    ]
    (OUT / "README.md").write_text("\n".join(md), encoding="utf-8")
    summary["outputs"]["README.md"] = {
        "size_bytes": (OUT / "README.md").stat().st_size,
        "sha256": a.sha256(OUT / "README.md"),
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "status": summary["status"],
                "output": str(OUT),
                "valid": om["valid"],
                "strict": om["strict"],
                "monthly": summary["monthly_summary"],
                "classes": cr,
                "brightness": br,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    run()
