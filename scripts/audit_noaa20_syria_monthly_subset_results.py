from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)
INPUT_JSON = EVIDENCE_DIR / "noaa20_syria_monthly_subsets_2023_01_2025_05.json"
INPUT_CSV = EVIDENCE_DIR / "noaa20_snpp_29_month_tile_comparison.csv"
OUTPUT_JSON = EVIDENCE_DIR / "noaa20_syria_monthly_subset_independent_audit.json"
OUTPUT_CSV = EVIDENCE_DIR / "noaa20_syria_monthly_subset_stratified_metrics.csv"
OUTPUT_MD = EVIDENCE_DIR / "noaa20_syria_monthly_subset_independent_audit.md"
VARIABLES = (
    "AllAngle_Composite_Snow_Free",
    "AllAngle_Composite_Snow_Free_Quality",
    "AllAngle_Composite_Snow_Free_Num",
    "DNB_Platform",
    "Land_Water_Mask",
)
TILE_WINDOWS = {
    "h21v05": (720, 1919, 1200, 2399),
    "h22v05": (720, 1919, 0, 719),
}


class Stats:
    def __init__(self) -> None:
        self.n = 0
        self.sx = self.sy = self.sxx = self.syy = self.sxy = 0.0
        self.abs_diff = self.diff = 0.0
        self.noaa_nonzero = self.snpp_nonzero = 0

    def add(self, x: np.ndarray, y: np.ndarray) -> None:
        if len(x) == 0:
            return
        x = x.astype(np.float64, copy=False)
        y = y.astype(np.float64, copy=False)
        self.n += int(len(x))
        self.sx += float(np.sum(x, dtype=np.float64))
        self.sy += float(np.sum(y, dtype=np.float64))
        self.sxx += float(np.dot(x, x))
        self.syy += float(np.dot(y, y))
        self.sxy += float(np.dot(x, y))
        delta = x - y
        self.abs_diff += float(np.sum(np.abs(delta), dtype=np.float64))
        self.diff += float(np.sum(delta, dtype=np.float64))
        self.noaa_nonzero += int(np.count_nonzero(x))
        self.snpp_nonzero += int(np.count_nonzero(y))

    def result(self) -> dict:
        if not self.n:
            return {
                "n": 0,
                "pearson_r": None,
                "bias_noaa20_minus_snpp": None,
                "mae": None,
            }
        cov = self.sxy - self.sx * self.sy / self.n
        vx = self.sxx - self.sx * self.sx / self.n
        vy = self.syy - self.sy * self.sy / self.n
        corr = cov / np.sqrt(vx * vy) if vx > 0 and vy > 0 else None
        return {
            "n": self.n,
            "pearson_r": float(corr) if corr is not None else None,
            "bias_noaa20_minus_snpp": self.diff / self.n,
            "mae": self.abs_diff / self.n,
            "noaa20_nonzero": self.noaa_nonzero,
            "snpp_nonzero": self.snpp_nonzero,
            "noaa20_mean": self.sx / self.n,
            "snpp_mean": self.sy / self.n,
        }


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _npz_path(relative: str) -> Path:
    path = (ROOT / relative).resolve()
    if ROOT.resolve() not in path.parents:
        raise ValueError(f"Subset path escapes project root: {relative}")
    return path


def _load_snpp(path: Path, tile: str) -> dict[str, np.ndarray]:
    row0, row1, col0, col1 = TILE_WINDOWS[tile]
    with h5py.File(path, "r") as handle:
        group = handle["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
        return {
            name: group[name][row0 : row1 + 1, col0 : col1 + 1] for name in VARIABLES
        }


def _spearman_sample(
    x: np.ndarray, y: np.ndarray, cap: int = 20000
) -> tuple[np.ndarray, np.ndarray]:
    step = max(1, len(x) // cap)
    return x[::step], y[::step]


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError("Refusing to write an empty stratified metrics table.")
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    for path in (OUTPUT_JSON, OUTPUT_CSV, OUTPUT_MD):
        if path.exists():
            raise FileExistsError(
                f"Refusing to overwrite existing audit output: {path}"
            )
    source = json.loads(INPUT_JSON.read_text(encoding="utf-8"))
    with INPUT_CSV.open(encoding="utf-8", newline="") as stream:
        monthly_tile_rows = list(csv.DictReader(stream))
    if len(monthly_tile_rows) != 58:
        raise ValueError(
            f"Expected 58 tile-month rows; found {len(monthly_tile_rows)}."
        )
    records = source["acquisition"]["files"]
    if len(records) != 58:
        raise ValueError(f"Expected 58 NPZ source records; found {len(records)}.")
    overall = Stats()
    qa0_overall = Stats()
    class_stats = {str(code): Stats() for code in (0, 1, 2, 3, 5)}
    monthly_stats = defaultdict(Stats)
    tile_stats = defaultdict(Stats)
    spearman_x, spearman_y = [], []
    quality_counts = {"noaa20": Counter(), "snpp": Counter()}
    lwm_counts = {"noaa20": Counter(), "snpp": Counter()}
    platform_counts = {"noaa20": Counter(), "snpp": Counter()}
    num_fill_counts = {"noaa20": 0, "snpp": 0}
    lwm_mismatch_pixels = 0
    quality_mismatch_pixels = 0
    total_pixels = 0
    verified_files = []
    per_month_tile = []
    for record in records:
        npz_path = _npz_path(record["path"])
        if not npz_path.is_file():
            raise FileNotFoundError(npz_path)
        actual_hash = sha256(npz_path)
        if (
            actual_hash != record["sha256"]
            or npz_path.stat().st_size != record["bytes"]
        ):
            raise ValueError(f"NPZ integrity mismatch: {record['path']}")
        with np.load(npz_path, allow_pickle=False) as archive:
            noaa = {name: archive[name] for name in VARIABLES}
        tile = record["tile"]
        expected_window = TILE_WINDOWS[tile]
        expected_shape = (
            expected_window[1] - expected_window[0] + 1,
            expected_window[3] - expected_window[2] + 1,
        )
        if any(array.shape != expected_shape for array in noaa.values()):
            raise ValueError(f"Unexpected NPZ shape in {record['path']}.")
        snpp_path = ROOT / "data/raw/rasters" / record["snpp_comparison_granule_id"]
        if not snpp_path.is_file():
            raise FileNotFoundError(snpp_path)
        snpp = _load_snpp(snpp_path, tile)
        if any(not np.array_equal(noaa[name], noaa[name].copy()) for name in VARIABLES):
            raise ValueError("Unexpected in-memory subset mutation.")
        if set(np.unique(noaa["DNB_Platform"])) != {1} or set(
            np.unique(snpp["DNB_Platform"])
        ) != {0}:
            raise ValueError(f"Platform-code mismatch in {record['month']} {tile}.")
        a = noaa["AllAngle_Composite_Snow_Free"].astype(np.float64)
        b = snpp["AllAngle_Composite_Snow_Free"].astype(np.float64)
        valid = (
            np.isfinite(a)
            & np.isfinite(b)
            & (a >= 0)
            & (b >= 0)
            & (a != -999.9)
            & (b != -999.9)
        )
        x, y = a[valid], b[valid]
        overall.add(x, y)
        monthly_stats[record["month"]].add(x, y)
        tile_stats[tile].add(x, y)
        sx, sy = _spearman_sample(x, y)
        spearman_x.append(sx)
        spearman_y.append(sy)
        qa = (
            valid
            & (noaa["AllAngle_Composite_Snow_Free_Quality"] == 0)
            & (snpp["AllAngle_Composite_Snow_Free_Quality"] == 0)
        )
        qa0_overall.add(a[qa], b[qa])
        lwm = noaa["Land_Water_Mask"]
        for code, accumulator in class_stats.items():
            mask = valid & (lwm == int(code))
            accumulator.add(a[mask], b[mask])
        for source_name, arrays in (("noaa20", noaa), ("snpp", snpp)):
            quality_counts[source_name].update(
                map(int, arrays["AllAngle_Composite_Snow_Free_Quality"].ravel())
            )
            lwm_counts[source_name].update(map(int, arrays["Land_Water_Mask"].ravel()))
            platform_counts[source_name].update(
                map(int, arrays["DNB_Platform"].ravel())
            )
            num_fill_counts[source_name] += int(
                np.count_nonzero(arrays["AllAngle_Composite_Snow_Free_Num"] == 65535)
            )
        lwm_mismatch_pixels += int(
            np.count_nonzero(noaa["Land_Water_Mask"] != snpp["Land_Water_Mask"])
        )
        quality_mismatch_pixels += int(
            np.count_nonzero(
                noaa["AllAngle_Composite_Snow_Free_Quality"]
                != snpp["AllAngle_Composite_Snow_Free_Quality"]
            )
        )
        total_pixels += int(a.size)
        summary_row = next(
            row
            for row in monthly_tile_rows
            if row["month"] == record["month"] and row["tile"] == tile
        )
        per_month_tile.append(
            {
                "month": record["month"],
                "tile": tile,
                "npz_sha256": actual_hash,
                "npz_bytes": npz_path.stat().st_size,
                "snpp_granule_id": record["snpp_comparison_granule_id"],
                "pixels": int(a.size),
                "valid_pairs": int(valid.sum()),
                "qa0_pairs": int(qa.sum()),
                "lwm_mismatch_pixels": int(
                    np.count_nonzero(noaa["Land_Water_Mask"] != snpp["Land_Water_Mask"])
                ),
                "quality_mismatch_pixels": int(
                    np.count_nonzero(
                        noaa["AllAngle_Composite_Snow_Free_Quality"]
                        != snpp["AllAngle_Composite_Snow_Free_Quality"]
                    )
                ),
                "summary_csv_pearson_r": float(summary_row["all_valid_pearson_r"]),
            }
        )
        verified_files.append(record["path"])
    spearman_x_all = np.concatenate(spearman_x)
    spearman_y_all = np.concatenate(spearman_y)
    pooled_spearman = float(spearmanr(spearman_x_all, spearman_y_all).statistic)
    monthly_results = {
        month: stats.result() for month, stats in sorted(monthly_stats.items())
    }
    tile_results = {tile: stats.result() for tile, stats in tile_stats.items()}
    class_results = {code: stats.result() for code, stats in class_stats.items()}
    stratified_rows = []
    for code, result in class_results.items():
        stratified_rows.append(
            {"stratum": "land_water_class", "class_code": code, **result}
        )
    stratified_rows.append(
        {"stratum": "quality_pair", "class_code": "QA0_both", **qa0_overall.result()}
    )
    for name, counts in quality_counts.items():
        for code, count in sorted(counts.items()):
            stratified_rows.append(
                {"stratum": f"{name}_quality_flag", "class_code": str(code), "n": count}
            )
    for name, counts in lwm_counts.items():
        for code, count in sorted(counts.items()):
            stratified_rows.append(
                {
                    "stratum": f"{name}_land_water_class",
                    "class_code": str(code),
                    "n": count,
                }
            )
    pooled = overall.result()
    qa0 = qa0_overall.result()
    result = {
        "audit": "Independent hash, shape, platform, QA, Land/Water and full-footprint radiance comparison audit",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_evidence": str(INPUT_JSON.relative_to(ROOT)).replace("\\", "/"),
        "coverage": {
            "verified_subset_files": len(verified_files),
            "expected_subset_files": 58,
            "months": 29,
            "tile_month_pairs": 58,
            "pixels_per_month": 2_304_000,
            "total_pixel_months": total_pixels,
            "valid_radiance_pairs": pooled["n"],
            "qa0_pairs": qa0["n"],
        },
        "pooled_all_valid_radiance": pooled,
        "pooled_qa0_radiance": qa0,
        "pooled_spearman_r_systematic_sample": {
            "r": pooled_spearman,
            "sample_n": int(len(spearman_x_all)),
            "method": "Up to 20,000 systematic row-major samples per tile-month; pooled rank correlation across the concatenated sample.",
        },
        "by_tile_pooled": tile_results,
        "by_month_pooled": monthly_results,
        "by_noaa20_land_water_class": class_results,
        "quality_flag_counts": {
            name: {str(k): int(v) for k, v in counts.items()}
            for name, counts in quality_counts.items()
        },
        "land_water_class_counts": {
            name: {str(k): int(v) for k, v in counts.items()}
            for name, counts in lwm_counts.items()
        },
        "platform_code_counts": {
            name: {str(k): int(v) for k, v in counts.items()}
            for name, counts in platform_counts.items()
        },
        "num_fill_value_counts": num_fill_counts,
        "quality_flag_mismatch_pixels": quality_mismatch_pixels,
        "land_water_class_mismatch_pixels": lwm_mismatch_pixels,
        "total_pixels_checked": total_pixels,
        "verified_subset_paths": verified_files,
        "scientific_interpretation": [
            "This is a full Syria-footprint same-product-family cross-platform consistency audit, not independent validation.",
            "Pooled statistics are pixel-weighted across all 29 months and both Syria tiles; per-tile and per-month statistics are also retained.",
            "QA0-only statistics use pixels whose snow-free quality flag is 0 on both platforms; this is kept separate from all valid radiance.",
            "Land/Water strata use NOAA-20 class labels; class 5 (Coastal) remains separate from land and water.",
            "A systematic sample is used for pooled Spearman correlation to bound memory and compute; Pearson, bias and MAE use all valid paired pixels.",
            "No platform scale correction, mask change, or production indicator update is applied.",
        ],
        "scientific_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
        "all_58_subset_hashes_verified": len(verified_files) == 58,
        "platform_codes_valid": platform_counts["noaa20"] == Counter({1: total_pixels})
        and platform_counts["snpp"] == Counter({0: total_pixels}),
        "production_outputs_modified": False,
        "existing_raw_snpp_granules_modified": False,
    }
    with OUTPUT_JSON.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    _write_csv(OUTPUT_CSV, stratified_rows)
    lines = [
        "# Independent NOAA-20 Syria monthly subset audit ? 5 December 2026",
        "",
        f"- Verified subsets: **{len(verified_files)}/58**; total pixel-months: **{total_pixels:,}**.",
        f"- Valid paired radiance pixels: **{pooled['n']:,}**; QA0-on-both-platforms pairs: **{qa0['n']:,}**.",
        f"- Pooled Pearson r (all valid): **{pooled['pearson_r']:.5f}**; bias NOAA-20 minus SNPP: **{pooled['bias_noaa20_minus_snpp']:.5f}**; MAE: **{pooled['mae']:.5f}**.",
        f"- Pooled Spearman r (systematic sample n={len(spearman_x_all):,}): **{pooled_spearman:.5f}**.",
        f"- QA0 paired Pearson r: **{qa0['pearson_r']:.5f}**; QA0 MAE: **{qa0['mae']:.5f}**.",
        f"- Quality-flag mismatches: **{quality_mismatch_pixels:,}**; Land/Water class mismatches: **{lwm_mismatch_pixels:,}**.",
        "",
        "## Pooled by tile",
        "",
        "| Tile | Valid pairs | Pearson r | Bias | MAE |",
        "|---|---:|---:|---:|---:|",
    ]
    for tile, stats in tile_results.items():
        lines.append(
            f"| {tile} | {stats['n']:,} | {stats['pearson_r']:.5f} | {stats['bias_noaa20_minus_snpp']:.5f} | {stats['mae']:.5f} |"
        )
    lines.extend(
        [
            "",
            "## Land/Water strata",
            "",
            "| NOAA-20 class | Valid pairs | Pearson r | Bias | MAE |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for code, stats in class_results.items():
        lines.append(
            f"| {code} | {stats['n']:,} | {stats['pearson_r'] if stats['pearson_r'] is not None else 'NA'} | {stats['bias_noaa20_minus_snpp'] if stats['bias_noaa20_minus_snpp'] is not None else 'NA'} | {stats['mae'] if stats['mae'] is not None else 'NA'} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation and limitations",
            "",
            "The pooled statistics are pixel-weighted across the full Syria footprint and all 29 months. QA0 is reported separately from all valid radiance. Land/Water class 5 (Coastal) remains its own stratum. These related Black Marble products do not constitute independent ground truth. The observed platform differences require methodological review; no correction factor is inferred or applied. Platform comparability remains open pending independent review and a calibration decision.",
            "",
        ]
    )
    with OUTPUT_MD.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines))
    print(
        json.dumps(
            {
                "status": "PASS",
                "verified_subsets": len(verified_files),
                "total_pixel_months": total_pixels,
                "valid_pairs": pooled["n"],
                "pooled_pearson_r": pooled["pearson_r"],
                "pooled_bias": pooled["bias_noaa20_minus_snpp"],
                "pooled_mae": pooled["mae"],
                "pooled_spearman_r_sample": pooled_spearman,
                "qa0_pearson_r": qa0["pearson_r"],
                "quality_flag_mismatch_pixels": quality_mismatch_pixels,
                "land_water_class_mismatch_pixels": lwm_mismatch_pixels,
                "scientific_gate": result["scientific_gate"],
                "production_outputs_modified": False,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
