from pathlib import Path
from datetime import datetime
import re
import csv
import json
import hashlib
import collections

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution: python scripts/<builder>.py
    from staged_output_set import run_staged_output_set
import numpy as np
import h5py
import geopandas as gpd
import rasterio.features
from rasterio.transform import from_bounds

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
OUT = ROOT / "data/processed/release_candidate_2026_11"
BOUND = ROOT / "data/processed/boundaries/syria_adm.gpkg"
tiles = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
shape = (2400, 2400)
thresholds = [0.1, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0]


def valid_coverage_pct(valid_pixels: int, mask_pixels: int):
    """Share of rasterized in-boundary pixel centers with valid radiance; not area-weighted."""
    if mask_pixels <= 0 or valid_pixels < 0 or valid_pixels > mask_pixels:
        raise ValueError("Invalid valid-pixel or rasterized-mask denominator")
    return round(valid_pixels / mask_pixels * 100.0, 6)


def _build_into(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    gdf = (
        gpd.read_file(BOUND, layer="adm1_governorates")
        .to_crs("EPSG:4326")
        .sort_values("adm1_pcode")
    )
    if len(gdf) != 14:
        raise SystemExit(f"Expected 14 governorates, got {len(gdf)}")
    masks = {
        t: {
            r.adm1_pcode: rasterio.features.rasterize(
                [(r.geometry, 1)],
                out_shape=shape,
                transform=from_bounds(*b, 2400, 2400),
                all_touched=False,
            ).astype(bool)
            for r in gdf.itertuples()
        }
        for t, b in tiles.items()
    }
    syria_masks = {t: np.logical_or.reduce(list(masks[t].values())) for t in tiles}
    boundary_hash = hashlib.sha256(BOUND.read_bytes()).hexdigest()
    gran = collections.defaultdict(dict)
    for p in RAW.glob("VNP46A3.A*.h5"):
        m = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", p.name)
        if m:
            gran[datetime.strptime(m.group(1) + m.group(2), "%Y%j").strftime("%Y_%m")][
                m.group(3)
            ] = p
    out = []
    nat = []
    for mo, pair in sorted(gran.items()):
        if set(pair) != set(tiles):
            raise SystemExit(f"Incomplete pair {mo}")
        for code in list(gdf.adm1_pcode) + ["SYRIA"]:
            counts = collections.Counter()
            for t, p in pair.items():
                with h5py.File(p, "r") as h:
                    ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                    rad = ds["AllAngle_Composite_Snow_Free"][:]
                valid = np.isfinite(rad) & (rad != np.float32(-999.9))
                if code == "SYRIA":
                    region_mask = syria_masks[t]
                else:
                    region_mask = masks[t][code]
                vals = rad[region_mask & valid]
                counts["mask"] += int(region_mask.sum())
                counts["valid"] += int(vals.size)
                for th in thresholds:
                    counts[f"t{th:g}"] += int(np.count_nonzero(vals > th))
            for th in thresholds:
                count = counts[f"t{th:g}"]
                pct = (count / counts["valid"] * 100.0) if counts["valid"] else None
                row = {
                    "month": mo,
                    "adm1_pcode": code,
                    "threshold_nw_cm2_sr": th,
                    "valid_radiance_pixels": counts["valid"],
                    "mask_rasterized_pixels": counts["mask"],
                    "valid_radiance_coverage_pct": valid_coverage_pct(
                        counts["valid"], counts["mask"]
                    ),
                    "pixels_above_threshold": count,
                    "percent_valid_pixels_above_threshold": round(pct, 6)
                    if pct is not None
                    else None,
                    "boundary_sha256": boundary_hash,
                    "denominator": "all valid radiance pixels; exact Fill -999.9 and non-finite excluded; valid zero retained",
                }
                (nat if code == "SYRIA" else out).append(row)
        print(mo, "completed", flush=True)
    for name, rows in [
        ("pip_threshold_sensitivity_governorate_3654_rows.csv", out),
        ("pip_threshold_sensitivity_national_261_rows.csv", nat),
    ]:
        with (output_dir / name).open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    meta = {
        "months": len(gran),
        "governorates": 14,
        "thresholds_nw_cm2_sr": thresholds,
        "governorate_rows": len(out),
        "national_rows": len(nat),
        "status": "DESCRIPTIVE_SENSITIVITY_ANALYSIS_NOT_A_THRESHOLD_RECOMMENDATION",
        "interpretation": "Thresholds are scenario values for sensitivity analysis only. No threshold is designated as lit/urban/industrial truth. No causal or physical-source attribution is supported.",
        "source_product": "NASA VNP46A3 Collection 2.0 AllAngle_Composite_Snow_Free",
        "validity": "Exact float32 Fill -999.9 and non-finite excluded; valid zeros retained.",
        "assignment": "14 governorate masks, pixel-center rasterization, all_touched=False.",
        "threshold_percentage_definition": "100 * pixels_above_threshold / valid_radiance_pixels; a share of valid raster pixels, not a land-area-weighted share.",
        "spatial_coverage_definition": "100 * valid_radiance_pixels / mask_rasterized_pixels; mask_rasterized_pixels counts pixel centers assigned to the region by the existing two-tile rasterization.",
        "spatial_coverage_caveat": "Coverage is pixel-count based, not geodesic-area weighted. It measures valid radiance availability inside the rasterized mask, not population or land-area coverage.",
        "small_governorate_caveat": "SY01 has only 652 rasterized pixel centers in this two-tile grid; its percentages are sensitive to a small spatial denominator and should not be ranked against larger governorates without scale/uncertainty context.",
        "boundary_sha256": boundary_hash,
    }
    (output_dir / "pip_threshold_sensitivity_metadata.json").write_text(
        json.dumps(meta, indent=2), encoding="utf-8"
    )
    print("FINAL", json.dumps(meta), flush=True)


def main() -> None:
    result = run_staged_output_set(
        OUT,
        "build_pip_threshold_sensitivity",
        [
            "pip_threshold_sensitivity_governorate_3654_rows.csv",
            "pip_threshold_sensitivity_national_261_rows.csv",
            "pip_threshold_sensitivity_metadata.json",
        ],
        _build_into,
    )
    print("staged output set", result, flush=True)


if __name__ == "__main__":
    main()
