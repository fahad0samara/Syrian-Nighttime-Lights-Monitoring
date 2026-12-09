from __future__ import annotations
import csv
import json
import hashlib
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import h5py

ROOT = Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
sys.path.insert(0, str(ROOT / "scripts"))
import audit_noaa20_snpp_spatial_dust_snow_residual_20261206 as base  # noqa: E402

PAIR = base.PAIR_DIR
STAGE = ROOT / "data/staging/platform_triple_sample_2025_02"
NEW = ROOT / "data/raw/platform_comparison_2025_02"
OUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/daily_a2_spatial_block_bootstrap_2025_02_07_08"
)
if OUT.exists():
    raise FileExistsError(f"No overwrite: {OUT}")
meta = json.loads(
    (PAIR / "noaa20_syria_monthly_subsets_2023_01_2025_05.json").read_text(
        encoding="utf-8-sig"
    )
)
windows = meta["coverage"]["tile_windows"]
shapes = {}
for tile in base.TILES:
    rec = next(r for r in meta["acquisition"]["files"] if r["tile"] == tile)
    with np.load(ROOT / rec["path"], allow_pickle=False) as z:
        shapes[tile] = z["AllAngle_Composite_Snow_Free"].shape
masks, boundary_hash, syria_centres, mask_hashes = base.load_syria_adm1_masks(
    windows, shapes
)
expected = {}
with (STAGE / "input_integrity.csv").open(encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        expected[r["filename"]] = r


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def locate(name):
    if name.startswith(("VJ146A2", "VJ246A2")):
        p = NEW / name
    else:
        hits = list((ROOT / "data/raw").rglob(name))
        if len(hits) != 1:
            raise RuntimeError(
                f"{name}: expected one local SNPP source, got {len(hits)}"
            )
        p = hits[0]
    if not p.is_file():
        raise FileNotFoundError(p)
    r = expected[name]
    digest = sha(p)
    if p.stat().st_size != int(r["size_bytes"]) or digest != r["sha256"]:
        raise RuntimeError(f"Independent staged-input integrity mismatch: {name}")
    return p, digest


products = {"NOAA20": "VJ146A2", "NOAA21": "VJ246A2", "SNPP": "VNP46A2"}
days = ["2025038", "2025039"]
classes = [0, 1, 2, 3, 5]
strata = ["base_QA0_QFvalid", "strict_common_LWM_night", "high_cloud_clear_sensitivity"]
observations = {
    (s, p): {"block": [], "diff": []}
    for s in strata
    for p in ["NOAA20_minus_SNPP", "NOAA21_minus_SNPP", "NOAA20_minus_NOAA21"]
}
counts = []
input_rows = []
metadata = []
for tile in base.TILES:
    w = windows[tile]
    sl = (
        slice(w["row_start"], w["row_end"] + 1),
        slice(w["col_start"], w["col_end"] + 1),
    )
    syria = masks[tile]
    rr = np.arange(w["row_start"], w["row_end"] + 1, dtype=np.int32)[:, None]
    cc = np.arange(w["col_start"], w["col_end"] + 1, dtype=np.int32)[None, :]
    block = (base.TILES.index(tile) * 1000000 + (rr // 20) * 1000 + (cc // 20)).astype(
        np.int64
    )
    for day in days:
        arr = {}
        qa = {}
        qf = {}
        coords = {}
        attrs = {}
        for label, prod in products.items():
            name = f"{prod}.A{day}.{tile}.002."
            if label == "SNPP":
                hits = list((ROOT / "data/raw").rglob(name + "*.h5"))
                if len(hits) != 1:
                    raise RuntimeError(
                        f"{name}: expected one SNPP granule, got {len(hits)}"
                    )
                path = hits[0]
            else:
                hits = list(NEW.glob(name + "*.h5"))
                if len(hits) != 1:
                    raise RuntimeError(
                        f"{name}: expected one downloaded NOAA granule, got {len(hits)}"
                    )
                path = hits[0]
            path, digest = locate(path.name)
            with h5py.File(path, "r") as h:
                g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                required = [
                    "DNB_BRDF-Corrected_NTL",
                    "Mandatory_Quality_Flag",
                    "QF_Cloud_Mask",
                    "lat",
                    "lon",
                ]
                missing = [k for k in required if k not in g]
                if missing:
                    raise RuntimeError(f"{path.name}: missing {missing}")
                ds = g["DNB_BRDF-Corrected_NTL"]
                scale = float(np.asarray(ds.attrs.get("scale_factor", [1])).ravel()[0])
                offset = float(np.asarray(ds.attrs.get("offset", [0])).ravel()[0])
                fill = float(
                    np.asarray(ds.attrs.get("_FillValue", [-999.9])).ravel()[0]
                )
                if scale != 1.0 or offset != 0.0:
                    raise RuntimeError(
                        f"Unexpected scale/offset in {path.name}: {scale}/{offset}"
                    )
                arr[label] = ds[sl].astype(np.float32) * scale + offset
                qa[label] = g["Mandatory_Quality_Flag"][sl]
                qf[label] = g["QF_Cloud_Mask"][sl]
                coords[label] = (g["lat"][:], g["lon"][:])
                attrs[label] = {
                    "platform": str(h.attrs.get("PlatformShortName")),
                    "pge_version": str(h.attrs.get("PGEVersion")),
                    "pge_number": str(h.attrs.get("PGENumber")),
                    "production_time": str(h.attrs.get("ProductionTime")),
                    "file": path.name,
                    "size_bytes": path.stat().st_size,
                    "sha256": digest,
                    "scale_factor": scale,
                    "offset": offset,
                    "fill_value": fill,
                }
            input_rows.append(attrs[label])
        for label in ("NOAA20", "NOAA21"):
            for axis in (0, 1):
                if not np.array_equal(coords[label][axis], coords["SNPP"][axis]):
                    raise RuntimeError(f"Coordinate axes differ: {label}/{day}/{tile}")
        rad_valid = np.ones(syria.shape, dtype=bool)
        qf_valid = np.ones(syria.shape, dtype=bool)
        qa0 = np.ones(syria.shape, dtype=bool)
        lwm = {}
        night = {}
        cloud_ok = np.ones(syria.shape, dtype=bool)
        for label in products:
            x = arr[label]
            fill = attrs[label]["fill_value"]
            rad_valid &= np.isfinite(x) & (x >= 0) & (x != fill)
            qa0 &= qa[label] == 0
            qf_valid &= qf[label] != 65535
            lwm[label] = ((qf[label] >> 1) & 7).astype(np.uint8)
            night[label] = (qf[label] & 1) == 0
            cloud_quality = ((qf[label] >> 4) & 3) == 3
            cloud_clear = (
                (((qf[label] >> 6) & 3) <= 1)
                & (((qf[label] >> 8) & 1) == 0)
                & (((qf[label] >> 9) & 1) == 0)
            )
            cloud_ok &= cloud_quality & cloud_clear
        common_lwm = (
            (lwm["SNPP"] == lwm["NOAA20"])
            & (lwm["SNPP"] == lwm["NOAA21"])
            & np.isin(lwm["SNPP"], classes)
        )
        common_night = night["SNPP"] & night["NOAA20"] & night["NOAA21"]
        base_mask = syria & rad_valid & qa0 & qf_valid
        strict = base_mask & common_lwm & common_night
        cloud = strict & cloud_ok
        selected = {
            "base_QA0_QFvalid": base_mask,
            "strict_common_LWM_night": strict,
            "high_cloud_clear_sensitivity": cloud,
        }
        for label, sel in selected.items():
            ix = np.flatnonzero(sel)
            b = block.ravel()[ix]
            for pair, a, bname in [
                ("NOAA20_minus_SNPP", "NOAA20", "SNPP"),
                ("NOAA21_minus_SNPP", "NOAA21", "SNPP"),
                ("NOAA20_minus_NOAA21", "NOAA20", "NOAA21"),
            ]:
                observations[(label, pair)]["block"].append(b)
                observations[(label, pair)]["diff"].append(
                    (arr[a].ravel()[ix] - arr[bname].ravel()[ix]).astype(np.float64)
                )
        counts.append(
            {
                "date": day,
                "tile": tile,
                "syria_pixels": int(syria.sum()),
                "base_n": int(base_mask.sum()),
                "strict_n": int(strict.sum()),
                "cloud_clear_n": int(cloud.sum()),
                "lwm_common_n": int((syria & common_lwm).sum()),
                "night_common_n": int((syria & common_night).sum()),
                "coordinates_identical": True,
            }
        )
        print(
            f"PAIR_OK {day} {tile} base={int(base_mask.sum())} strict={int(strict.sum())} cloud_clear={int(cloud.sum())}",
            flush=True,
        )
# Reconcile raw pixel metrics to the already-approved pilot pooled table, then add block-bootstrap uncertainty.
old = pd.read_csv(STAGE / "pooled_metrics.csv")
filter_map = {
    "base_QA0_QFvalid": "QA0_all_platforms_QF_valid_syria",
    "strict_common_LWM_night": "strict_QA0_common_LWM_night_syria",
    "high_cloud_clear_sensitivity": "strict_high_cloud_clear_QA0_common_LWM_night_syria",
}
rows = []
rng = np.random.default_rng(20261208)
for (stratum, pair), v in observations.items():
    diff = np.concatenate(v["diff"])
    block = np.concatenate(v["block"])
    u, inv = np.unique(block, return_inverse=True)
    sums = np.bincount(inv, weights=diff)
    ns = np.bincount(inv).astype(np.float64)
    reps = 3000
    boot = np.empty(reps, dtype=np.float64)
    for start in range(0, reps, 250):
        end = min(start + 250, reps)
        draw = rng.integers(0, len(u), size=(end - start, len(u)))
        boot[start:end] = sums[draw].sum(axis=1) / ns[draw].sum(axis=1)
    ref = old[(old["comparison"] == pair) & (old["filter"] == filter_map[stratum])]
    if len(ref) != 1:
        raise RuntimeError(f"No unique reference metrics for {stratum}/{pair}")
    ref = ref.iloc[0]
    bias = float(diff.mean())
    mae = float(np.abs(diff).mean())
    rmse = float(np.sqrt(np.mean(diff * diff)))
    if (
        int(diff.size) != int(ref["n"])
        or abs(bias - float(ref["weighted_bias"])) > 1e-6
        or abs(mae - float(ref["weighted_mae"])) > 1e-6
        or abs(rmse - float(ref["weighted_rmse"])) > 1e-6
    ):
        raise RuntimeError(
            f"Pixel metrics do not reproduce approved pilot for {stratum}/{pair}: n={diff.size}, bias={bias}, reference={ref.to_dict()}"
        )
    rows.append(
        {
            "stratum": stratum,
            "pair": pair,
            "n": int(diff.size),
            "bias": bias,
            "mae": mae,
            "rmse": rmse,
            "spatial_blocks": int(len(u)),
            "block_width_pixels": 20,
            "bootstrap_replicates": reps,
            "ci95_low": float(np.quantile(boot, 0.025)),
            "ci95_high": float(np.quantile(boot, 0.975)),
            "reference_metrics_reproduced": True,
            "reference_bias_abs_delta": abs(bias - float(ref["weighted_bias"])),
        }
    )
OUT.mkdir(parents=True)
pd.DataFrame(rows).to_csv(OUT / "spatial_block_bootstrap.csv", index=False)
pd.DataFrame(counts).to_csv(OUT / "tile_day_sample_counts.csv", index=False)
pd.DataFrame(input_rows).to_csv(OUT / "verified_input_granules.csv", index=False)
summary = {
    "status": "PASS_EXISTING_DAILY_A2_PILOT_REPRODUCED_WITH_SPATIAL_BLOCK_UNCERTAINTY",
    "dates": ["2025-02-07", "2025-02-08"],
    "tiles": list(base.TILES),
    "products": products,
    "collection": "002",
    "method": "Reproduced the existing pilot filters exactly: radiance valid, Mandatory_Quality_Flag==0 and QF_Cloud_Mask non-fill on all three platforms; strict adds matching valid QF-derived land/water class and night flag on all three; high-cloud-clear sensitivity adds high quality cloud mask, clear/probably-clear detection and no shadow/cirrus on all three. Spatial block bootstrap resamples 20x20 source-grid pixel blocks, aggregating both dates within each geographic block.",
    "scope": {
        "syria_pixel_centres_per_date": syria_centres,
        "tile_day_records": len(counts),
        "base_pixels": int(sum(x["base_n"] for x in counts)),
        "strict_pixels": int(sum(x["strict_n"] for x in counts)),
        "cloud_clear_pixels": int(sum(x["cloud_clear_n"] for x in counts)),
        "all_platform_coordinates_identical": True,
        "all_12_source_sha256_and_sizes_match_existing_integrity_register": True,
    },
    "results": rows,
    "integrity": {
        "verified_granules": len(input_rows),
        "unique_granules": len({x["file"] for x in input_rows}),
        "boundary_sha256": boundary_hash,
        "acquisition_mask_sha256": mask_hashes,
        "reference_metrics": "All 9 pair/filter pooled metric rows reproduced within 1e-6 against data/staging/platform_triple_sample_2025_02/pooled_metrics.csv.",
    },
    "limitations": [
        "Two dates and two tiles only; not a 29-month platform characterization.",
        "Daily A2 is not monthly A3; do not merge these metrics with the 29-month A3 bias estimates.",
        "Spatial block intervals address within-grid spatial dependence, but do not provide temporal or seasonal generalization from only two dates.",
        "No correction factor, pixel deletion from source, or production data change is justified.",
    ],
    "preservation": {
        "existing_raw_files_modified": False,
        "production_outputs_modified": False,
        "radiance_corrected": False,
        "pixels_removed_from_source": False,
    },
}
(OUT / "summary.json").write_text(
    json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
md = [
    "# Daily three-platform A2 pilot â€” spatial block uncertainty addendum",
    "",
    "This addendum reproduces the already-approved daily A2 pilot using the exact same QF_Cloud_Mask-derived LWM/night filters and confirms the existing pooled metrics before adding spatial block-bootstrap intervals.",
    "",
    "- Sample: 7â€“8 February 2025; h21v05/h22v05; exact Syria ADM1 pixel-centre masks.",
    "- 12 source granules independently rechecked against the existing SHA-256/size register; all coordinate axes match.",
    "- All 9 pooled pair/filter rows reproduce the existing pilot within 1e-6.",
    "- Bootstrap: 3,000 replicates, resampling 20x20 geographic pixel blocks; both dates are aggregated within each block.",
    "",
    "## Spatial block-bootstrap results",
    "",
]
for r in rows:
    md.append(
        f"- {r['stratum']} / {r['pair']}: n={r['n']:,}, bias={r['bias']:.6f}, block-bootstrap 95% CI [{r['ci95_low']:.6f}, {r['ci95_high']:.6f}], blocks={r['spatial_blocks']:,}."
    )
md += (
    ["", "## Limits", ""]
    + [f"- {x}" for x in summary["limitations"]]
    + [
        "",
        "Reproduction script: `scripts/audit_three_platform_a2_spatial_block_bootstrap_2025_02_07_08.py`. No source, production, or accepted output values were changed.",
    ]
)
(OUT / "README.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print(
    json.dumps(
        {
            "status": summary["status"],
            "output": str(OUT.relative_to(ROOT)),
            "scope": summary["scope"],
            "results": rows,
        },
        ensure_ascii=False,
    )
)
