from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from scipy.stats import pearsonr, spearmanr

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
SUBSETS = CLOSURE / "noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
MCD = CLOSURE / "mcd19a2_8day_sample_2023_2025"
SNOW = CLOSURE / "mod10a1f_daily_summary_2023_2025"
IMS = CLOSURE / "noaa_ims_mod10a1f_snow_crosscheck_2026_12_05"
OUTPUT = CLOSURE / "noaa20_bias_dust_snow_monthly_screen_2026_12_06"


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def weighted_bias(rows: list[dict], weight_key: str, bias_key: str) -> dict[str, dict]:
    totals = defaultdict(lambda: [0.0, 0])
    for row in rows:
        n = int(row[weight_key])
        totals[row["month"]][0] += n * float(row[bias_key])
        totals[row["month"]][1] += n
    return {
        month: {"bias": total / n, "n": n} for month, (total, n) in totals.items() if n
    }


def correlation(x: list[float], y: list[float]) -> dict:
    sp = spearmanr(x, y)
    pr = pearsonr(x, y)
    return {
        "n": len(x),
        "spearman_rho": float(sp.statistic),
        "spearman_p_descriptive_only": float(sp.pvalue),
        "pearson_r": float(pr.statistic),
        "pearson_p_descriptive_only": float(pr.pvalue),
    }


def build_screen() -> tuple[list[dict], dict, dict]:
    tile_path = SUBSETS / "noaa20_snpp_29_month_tile_comparison.csv"
    strict_path = (
        SUBSETS / "noaa20_strict_qa0_common_lwm_interior_radiance_by_month_class.csv"
    )
    mcd_path = MCD / "mcd19a2_8day_sample_monthly_national_2023_2025.csv"
    snow_path = SNOW / "mod10a1f_monthly_national_2023_2025.csv"
    mcd_diag_path = (
        MCD / "mcd19a2_8day_sample_quality_and_dust_diagnostics_2023_2025.json"
    )
    mcd_validation_path = (
        MCD / "mcd19a2_8day_sample_integrity_validation_2023_2025.json"
    )
    snow_meta_path = SNOW / "mod10a1f_daily_summary_metadata_2023_2025.json"
    snow_validation_path = SNOW / "mod10a1f_daily_summary_validation_2026_12_05.json"
    ims_path = IMS / "noaa_ims_mod10a1f_snow_crosscheck.json"

    tile_rows = read_csv(tile_path)
    strict_rows = [
        row
        for row in read_csv(strict_path)
        if row["scope"] == "month_class"
        and row["tile"] == "ALL"
        and row["population"] == "strict_interior_qa0_same_lwm"
    ]
    mcd_rows = {row["month"]: row for row in read_csv(mcd_path)}
    snow_rows = {
        row["month"]: row for row in read_csv(snow_path) if row["province_id"] == "0"
    }
    all_bias = weighted_bias(
        tile_rows, "paired_valid_radiance_pixels", "all_valid_bias_noaa20_minus_snpp"
    )
    strict_bias = weighted_bias(strict_rows, "n", "bias_noaa20_minus_snpp")
    months = sorted(set(all_bias) & set(strict_bias) & set(mcd_rows) & set(snow_rows))
    if len(months) != 29 or len(tile_rows) != 58:
        raise ValueError("Expected 29 aligned months and 58 tile comparison rows")

    rows = []
    for month in months:
        a, s = mcd_rows[month], snow_rows[month]
        rows.append(
            {
                "month": month,
                "all_valid_paired_pixels": all_bias[month]["n"],
                "all_valid_bias_noaa20_minus_snpp": all_bias[month]["bias"],
                "strict_interior_qa0_same_lwm_pixels": strict_bias[month]["n"],
                "strict_interior_qa0_same_lwm_bias_noaa20_minus_snpp": strict_bias[
                    month
                ]["bias"],
                "mcd19a2_sample_dates": int(a["sample_dates"]),
                "mcd19a2_expected_sample_dates": int(a["expected_sample_dates"]),
                "mcd19a2_mean_aod047_strict": float(a["mean_aod047_strict"]),
                "mcd19a2_mean_aod055_strict": float(a["mean_aod055_strict"]),
                "mcd19a2_dust_model_share_of_strict_pct": float(
                    a["dust_model_share_of_strict_pct"]
                ),
                "mcd19a2_dust_model_best_records": int(a["dust_model_best_records"]),
                "mod10a1f_direct_valid_share": float(
                    s["mean_daily_direct_valid_share_of_polygon_pixels"]
                ),
                "mod10a1f_direct_snow_positive_fraction_of_valid": float(
                    s["direct_snow_positive_fraction_of_valid"]
                ),
                "mod10a1f_direct_strict_snow_fraction": float(
                    s["direct_strict_snow_fraction"]
                ),
                "mod10a1f_gapfilled_snow_positive_fraction_of_valid": float(
                    s["gapfilled_snow_positive_fraction_of_valid"]
                ),
                "mod10a1f_missing_tile_input_pixel_days": int(
                    s["missing_tile_input_pixel_days"]
                ),
            }
        )

    def run_correlations(bias_key: str) -> dict:
        y = [float(row[bias_key]) for row in rows]
        metrics = {
            "MCD19A2_AOD047_strict": "mcd19a2_mean_aod047_strict",
            "MCD19A2_AOD055_strict": "mcd19a2_mean_aod055_strict",
            "MCD19A2_algorithmic_dust_model_share": "mcd19a2_dust_model_share_of_strict_pct",
            "MOD10A1F_direct_snow_positive_fraction": "mod10a1f_direct_snow_positive_fraction_of_valid",
            "MOD10A1F_direct_strict_snow_fraction": "mod10a1f_direct_strict_snow_fraction",
            "MOD10A1F_gapfilled_snow_positive_fraction": "mod10a1f_gapfilled_snow_positive_fraction_of_valid",
        }
        result = {}
        for name, key in metrics.items():
            x = [float(row[key]) for row in rows]
            result[name] = {
                "monthly_levels": correlation(x, y),
                "first_differences": correlation(
                    [x[i] - x[i - 1] for i in range(1, len(x))],
                    [y[i] - y[i - 1] for i in range(1, len(y))],
                ),
            }
        return result

    mcd_diag = json.loads(mcd_diag_path.read_text(encoding="utf-8"))
    mcd_validation = json.loads(mcd_validation_path.read_text(encoding="utf-8"))
    snow_meta = json.loads(snow_meta_path.read_text(encoding="utf-8"))
    snow_validation = json.loads(snow_validation_path.read_text(encoding="utf-8"))
    ims = json.loads(ims_path.read_text(encoding="utf-8"))
    input_paths = [
        tile_path,
        strict_path,
        mcd_path,
        snow_path,
        mcd_diag_path,
        mcd_validation_path,
        snow_meta_path,
        snow_validation_path,
        ims_path,
    ]
    input_hashes = {
        str(path.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for path in input_paths
    }

    mcd_totals = mcd_diag["record_totals"]
    mcd_dust_share = mcd_totals["dust_model_best_share_of_strict_pct"]
    snow_direct_shares = [
        float(row["mod10a1f_direct_snow_positive_fraction_of_valid"]) for row in rows
    ]
    snow_strict_shares = [
        float(row["mod10a1f_direct_strict_snow_fraction"]) for row in rows
    ]
    national_correlations = {
        "all_valid_monthly_bias": run_correlations("all_valid_bias_noaa20_minus_snpp"),
        "strict_interior_qa0_same_lwm_monthly_bias": run_correlations(
            "strict_interior_qa0_same_lwm_bias_noaa20_minus_snpp"
        ),
    }
    summary = {
        "audit": "National monthly screening of dust/aerosol and snow covariates against Syrian NOAA-20 minus SNPP monthly radiance bias",
        "date": "2026-12-06",
        "sample": {
            "months": len(rows),
            "tile_rows": len(tile_rows),
            "months_joined": len(months),
            "mcd19a2_dates_per_month": sorted(
                {int(row["mcd19a2_sample_dates"]) for row in rows}
            ),
            "mcd19a2_expected_dates_per_month": sorted(
                {int(row["mcd19a2_expected_sample_dates"]) for row in rows}
            ),
        },
        "MCD19A2": {
            "granules": mcd_diag["granule_metadata_count"],
            "sample_dates": mcd_diag["audit"]["sample_dates"],
            "sampling": mcd_diag["audit"]["sampling_rule"],
            "science_quality_flags": mcd_diag["science_quality_flag_counts"],
            "strict_clear_land_best_records": mcd_totals[
                "strict_clear_land_best_records"
            ],
            "dust_model_best_records": mcd_totals["dust_model_best_records"],
            "dust_model_best_share_of_strict_pct": mcd_dust_share,
            "integrity_validation": {
                "size_hash_matches": mcd_validation["size_hash_matches"],
                "size_hash_mismatches": len(mcd_validation["size_hash_mismatches"]),
                "rollup_validation_errors": mcd_validation["audit_rollup_errors"],
            },
            "dust_model_monthly_share_min_pct": min(
                float(row["mcd19a2_dust_model_share_of_strict_pct"]) for row in rows
            ),
            "dust_model_monthly_share_max_pct": max(
                float(row["mcd19a2_dust_model_share_of_strict_pct"]) for row in rows
            ),
            "limitations": mcd_diag["audit"]["limitations"],
        },
        "MOD10A1F": {
            "days": snow_meta["days"],
            "governorates": snow_meta["governorates"],
            "missing_tile_input_dates": snow_meta[
                "unique_dates_with_any_missing_tile_input"
            ],
            "days_with_zero_direct_valid_national": snow_validation[
                "days_with_zero_direct_valid_national"
            ],
            "days_with_zero_gapfilled_valid_national": snow_validation[
                "days_with_zero_gapfilled_valid_national"
            ],
            "direct_snow_positive_fraction_min_max": [
                min(snow_direct_shares),
                max(snow_direct_shares),
            ],
            "direct_strict_snow_fraction_min_max": [
                min(snow_strict_shares),
                max(snow_strict_shares),
            ],
            "limitations": snow_meta["warnings"],
        },
        "NOAA_IMS_snow_context": {
            "status": ims["status"],
            "valid_dates": ims["temporal_alignment"]["unique_valid_dates"],
            "governorate_date_rows": ims["sample"]["joined_rows"],
            "direct_snow_date_governorate_residual_rank_r": ims["sample"][
                "comparisons"
            ]["all_sample_dates"]["direct_snow_fraction"][
                "date_governorate_residual_rank_r"
            ],
            "strict_snow_date_governorate_residual_rank_r": ims["sample"][
                "comparisons"
            ]["all_sample_dates"]["strict_qa0_snow_fraction"][
                "date_governorate_residual_rank_r"
            ],
            "ground_validation": False,
            "shared_input_dependency_cannot_be_excluded": True,
        },
        "correlations": national_correlations,
        "spatial_limitation": "No paired SNPP monthly pixel arrays or governorate-level NOAA-20-minus-SNPP residual table are present in this readiness subset. Only tile-level paired summaries (58 rows) and NOAA-20-only monthly NPZ arrays are available; therefore this is a national time-series screen, not a governorate/pixel-level residual analysis.",
        "interpretation": [
            "Across 29 national months, monthly-level Pearson and Spearman associations between the radiance bias and the tested AOD, algorithmic dust share, and MOD10A1F snow fractions are weak; first-difference correlations are also close to zero.",
            "The MCD19A2 aerosol model dust class is sparse: 18,283 best-quality records among 32,641,832 strict clear-land best records (0.0560%). AOD is aerosol loading, not mineral-dust-specific; all 232 granules have ScienceQualityFlag=Not Investigated. This is not an independent dust validation dataset.",
            "MOD10A1F has 882 daily dates, but the snow fraction is the proportion of valid pixel-days with NDSI>0, not physical fractional snow-covered area. Missing tile days and zero-valid days are retained as coverage limitations.",
            "The NOAA IMS cross-check provides an external multisensor comparator but not ground truth; it may share satellite inputs, uses a coarser 4 km grid, and its pooled association attenuates after date/governorate controls.",
            "These aggregate screens do not exclude localized dust/snow effects. Governorate/pixel residual analysis is blocked by absence of paired SNPP pixel arrays in the available readiness subset.",
            "No causal attribution, outlier removal, radiance correction, raw-data modification, or production-output modification is justified.",
        ],
        "source_hashes": input_hashes,
        "preservation": {
            "network_requests": 0,
            "raw_inputs_modified": False,
            "production_outputs_modified": False,
            "values_removed_or_corrected": False,
        },
        "release_status": "PARTIALLY_COMPLETE",
    }
    return rows, summary, input_hashes


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing evidence: {OUTPUT}")
    rows, summary, _ = build_screen()
    OUTPUT.mkdir()
    with (OUTPUT / "monthly_residual_screen.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (OUTPUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    validation = {
        "date": "2026-12-06",
        "status": "PASS_NATIONAL_MONTHLY_SCREEN_ONLY",
        "months": 29,
        "joined_months": 29,
        "source_files_hashed": len(summary["source_hashes"]),
        "spatial_residual_validation": "BLOCKED_NO_PAIRED_SNPP_PIXEL_ARRAYS",
        "dust_ground_validation": "NOT_AVAILABLE",
        "snow_ground_validation": "NOT_AVAILABLE",
        "causal_attribution": "NOT_ESTABLISHED",
        "raw_or_production_changes": False,
    }
    (OUTPUT / "validation_record.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    readme = """# Dust and snow residual screening ? 6 December 2026\n\nThis is a national monthly screening analysis, not a pixel-level residual validation. It joins 29 months of paired NOAA-20/SNPP tile-level bias summaries to MCD19A2 C6.1 aerosol/dust-model sample summaries (four dates per month) and MOD10A1F V061 daily snow summaries. It separately carries forward the existing NOAA IMS multisensor snow comparator as context.\n\nThe monthly correlations between radiance bias and AOD, the algorithmic dust class, and MOD10A1F snow fractions are weak. First-difference correlations are also close to zero. This does not demonstrate that dust or snow has no localized effect. MCD19A2's dust model class accounts for only 0.0560% of strict clear-land best-quality records; AOD is not dust-specific; all 232 MCD19A2 granules are marked ScienceQualityFlag=Not Investigated. MOD10A1F's positive-pixel fraction is not physical fractional snow-covered area and has missing/zero-valid days. NOAA IMS is an external multisensor comparator, not ground truth, and may share satellite inputs.\n\nNo paired SNPP monthly pixel arrays or governorate-level NOAA-20-minus-SNPP residuals exist in this readiness subset; the NPZ arrays are NOAA-20 only. Consequently the requested spatially resolved dust/snow residual test remains blocked until paired SNPP arrays or governorate-level residual outputs are available.\n\nNo raw or production data were changed, no values were removed or corrected, and no causal attribution is made. Release remains PARTIALLY_COMPLETE.\n"""
    (OUTPUT / "README.md").write_text(readme, encoding="utf-8")
    hashes = []
    for path in sorted(OUTPUT.iterdir()):
        if path.is_file():
            body = path.read_bytes()
            hashes.append(
                {
                    "path": path.name,
                    "size_bytes": len(body),
                    "sha256": hashlib.sha256(body).hexdigest(),
                }
            )
    (OUTPUT / "artifact_hashes.json").write_text(
        json.dumps({"artifacts": hashes}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(rows)} monthly rows to {OUTPUT}")
    print(
        json.dumps(
            {
                "MCD19A2": summary["MCD19A2"],
                "MOD10A1F": summary["MOD10A1F"],
                "correlations": summary["correlations"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
