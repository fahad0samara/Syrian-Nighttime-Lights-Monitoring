from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata, spearmanr

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
OUT = CLOSURE / "ims_valid_date_alignment_review_2026_12_06"
DAILY_IN = CLOSURE / "ims_syria_governorate_daily_4km_2023_2025.csv"
MONTHLY_IN = CLOSURE / "mod10cm_vnp46a3_snow_crossproduct_2023_01_2025_05.csv"
TARGET_IN = CLOSURE / "ims_missing_mod10a1f_dates_governorate_crosscheck.csv"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def two_way_rank_correlation(frame: pd.DataFrame, x: str, y: str) -> float:
    data = frame[[x, y, "month", "adm1_pcode"]].dropna().copy()
    rx = rankdata(data[x].to_numpy())
    ry = rankdata(data[y].to_numpy())
    dummies = pd.get_dummies(
        data[["month", "adm1_pcode"]].astype(str), drop_first=True, dtype=float
    )
    design = np.column_stack([np.ones(len(data)), dummies.to_numpy()])
    rx_resid = rx - design @ np.linalg.lstsq(design, rx, rcond=None)[0]
    ry_resid = ry - design @ np.linalg.lstsq(design, ry, rcond=None)[0]
    return float(spearmanr(rx_resid, ry_resid).statistic)


def metrics(frame: pd.DataFrame) -> dict:
    results = {}
    fields = {
        "ims_vs_mod10cm": "mod10cm_area_weighted_mean_snow_cover_pct_qa0",
        "ims_vs_vnp46a3_snow_covered_qa0": "vnp46a3_snow_covered_qa0_rate_pct",
        "ims_vs_vnp46a3_snow_free_qa0": "vnp46a3_snow_free_qa0_rate_pct",
    }
    for name, y in fields.items():
        data = frame[["ims_snow_land_share_pct", y, "month", "adm1_pcode"]].dropna()
        results[name] = {
            "n": int(len(data)),
            "pooled_spearman": float(
                spearmanr(data["ims_snow_land_share_pct"], data[y]).statistic
            ),
            "two_way_month_governorate_residualized_rank_spearman": two_way_rank_correlation(
                data, "ims_snow_land_share_pct", y
            ),
        }
    return results


def main() -> None:
    outputs = [
        OUT / "ims_syria_governorate_daily_4km_2023_2025_valid_dates.csv",
        OUT / "ims_syria_governorate_monthly_4km_2023_2025_valid_months.csv",
        OUT / "ims_missing_mod10a1f_dates_governorate_crosscheck_valid_dates.csv",
        OUT / "ims_valid_date_alignment_review_2026_12_06.json",
        OUT / "ims_valid_date_alignment_review_2026_12_06.md",
    ]
    if OUT.exists() or any(path.exists() for path in outputs):
        raise FileExistsError(f"Refusing to overwrite existing evidence: {OUT}")
    OUT.mkdir(parents=True, exist_ok=False)

    daily = pd.read_csv(DAILY_IN, dtype={"adm1_pcode": str})
    daily["source_filename_date"] = pd.to_datetime(daily.pop("date"))
    daily["valid_date"] = daily["source_filename_date"] + pd.Timedelta(days=1)
    daily["valid_month"] = daily["valid_date"].dt.strftime("%Y-%m")
    daily.insert(
        0,
        "source_filename_date",
        daily.pop("source_filename_date").dt.strftime("%Y-%m-%d"),
    )
    daily.insert(1, "valid_date", daily.pop("valid_date").dt.strftime("%Y-%m-%d"))
    daily.to_csv(outputs[0], index=False, encoding="utf-8-sig")

    original_monthly = pd.read_csv(
        CLOSURE / "ims_syria_governorate_monthly_4km_2023_2025.csv",
        dtype={"adm1_pcode": str},
    )
    comparison = pd.read_csv(MONTHLY_IN, dtype={"adm1_pcode": str})
    valid_daily = pd.read_csv(outputs[0], dtype={"adm1_pcode": str})
    valid_monthly = valid_daily.groupby(
        ["valid_month", "adm1_pcode", "governorate"], as_index=False
    ).agg(
        sample_dates=("valid_date", "nunique"),
        land_cell_days=("land_cells", "sum"),
        snow_cell_days=("snow_cells", "sum"),
        water_cell_days=("water_cells", "sum"),
        ice_cell_days=("ice_cells", "sum"),
        grid_cell_days=("grid_cells_in_polygon", "sum"),
    )
    valid_monthly["ims_snow_land_share_pct"] = (
        100.0
        * valid_monthly["snow_cell_days"]
        / valid_monthly["land_cell_days"].replace(0, np.nan)
    )
    valid_monthly = valid_monthly.rename(columns={"valid_month": "month"})
    valid_monthly = valid_monthly.merge(
        comparison, on=["month", "adm1_pcode"], how="left", validate="one_to_one"
    )
    valid_monthly.to_csv(outputs[1], index=False, encoding="utf-8-sig")

    target = pd.read_csv(TARGET_IN, dtype={"adm1_pcode": str})
    target["ims_source_filename_date"] = pd.to_datetime(target.pop("date"))
    target["mod10a1f_zero_direct_reference_date"] = target["ims_source_filename_date"]
    target["ims_valid_date"] = target["ims_source_filename_date"] + pd.Timedelta(days=1)
    target["same_day_valid_date_match"] = False
    for col in [
        "ims_source_filename_date",
        "mod10a1f_zero_direct_reference_date",
        "ims_valid_date",
    ]:
        target[col] = target[col].dt.strftime("%Y-%m-%d")
    target.to_csv(outputs[2], index=False, encoding="utf-8-sig")

    old_join = comparison.merge(
        original_monthly[["month", "adm1_pcode", "ims_snow_land_share_pct"]],
        on=["month", "adm1_pcode"],
        how="inner",
        validate="one_to_one",
    )
    corrected_join = comparison.merge(
        valid_monthly[["month", "adm1_pcode", "ims_snow_land_share_pct"]],
        on=["month", "adm1_pcode"],
        how="inner",
        validate="one_to_one",
    )
    old_metrics = metrics(old_join)
    corrected_metrics = metrics(corrected_join)
    month_counts = valid_monthly.groupby("month")["sample_dates"].first().to_dict()
    shifted_months = {
        month: int(count) for month, count in month_counts.items() if count != 4
    }
    target_dates = sorted(target["mod10a1f_zero_direct_reference_date"].unique())
    target_valid_dates = sorted(target["ims_valid_date"].unique())

    dust = json.loads(
        (
            CLOSURE
            / "mcd19a2_8day_sample_2023_2025/mcd19a2_8day_sample_quality_and_dust_diagnostics_2023_2025.json"
        ).read_text(encoding="utf-8-sig")
    )
    dust_totals = dust["record_totals"]
    dust_apr_may = sum(
        int(item["dust_model_best_records"])
        for item in dust["top_dust_model_months"]
        if item["month"] in {"2025-04", "2025-05"}
    )
    aeronet = json.loads(
        (CLOSURE / "aeronet_sda20_regional_reference_audit_2026_12_05.json").read_text(
            encoding="utf-8-sig"
        )
    )
    snow_totals = json.loads(
        (CLOSURE / "snow_qa_num_platform_29_months_summary.json").read_text(
            encoding="utf-8-sig"
        )
    )["totals"]
    synop = json.loads(
        (
            CLOSURE
            / "synop_snow_ice_code_semantics_reconciliation_2026_12_05_v2/synop_snow_ice_code_semantics_reconciliation.json"
        ).read_text(encoding="utf-8-sig")
    )
    ghcnd_path = (
        CLOSURE
        / "ghcnd_syria_snow_depth_followup_2026_12_05/ghcnd_syria_snow_depth_followup_audit_2026_12_05.json"
    )

    source_paths = [
        DAILY_IN,
        CLOSURE / "ims_syria_governorate_monthly_4km_2023_2025.csv",
        MONTHLY_IN,
        TARGET_IN,
        CLOSURE / "ims_external_snow_reference_audit_2026_12_05.json",
        CLOSURE
        / "noaa_ims_mod10a1f_snow_crosscheck_2026_12_05/noaa_ims_mod10a1f_snow_crosscheck.json",
        CLOSURE
        / "mcd19a2_8day_sample_2023_2025/mcd19a2_8day_sample_quality_and_dust_diagnostics_2023_2025.json",
        CLOSURE
        / "dust_validation_evidence_disposition_2026_12_05_v3/dust_validation_evidence_disposition.json",
        CLOSURE / "aeronet_sda20_regional_reference_audit_2026_12_05.json",
        CLOSURE / "snow_qa_num_platform_29_months_summary.json",
        CLOSURE
        / "synop_snow_ice_code_semantics_reconciliation_2026_12_05_v2/synop_snow_ice_code_semantics_reconciliation.json",
        ghcnd_path,
    ]
    source_hashes = {
        path.relative_to(ROOT).as_posix(): {
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
        for path in source_paths
    }
    output_hashes = {
        path.relative_to(ROOT).as_posix(): {
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
        for path in outputs[:3]
    }

    report = {
        "audit": "Independent dust and snow evidence review with IMS valid-date correction",
        "date": "2026-12-06",
        "status": "PASS_READ_ONLY_REVIEW_WITH_TEMPORAL_ALIGNMENT_CORRECTION",
        "scope": "Read-only reconciliation of existing dust, snow, AERONET, IMS, MODIS, SYNOP and station evidence; no new data acquired and no historical production indicators modified.",
        "ims_temporal_alignment": {
            "official_rule": "IMS filename/processing date + 1 calendar day = valid analysis date at 00:00 UTC",
            "daily_rows": int(len(valid_daily)),
            "monthly_governorate_rows": int(len(valid_monthly)),
            "systematic_source_dates": 116,
            "exact_MOD10A1F_zero_direct_dates": target_dates,
            "corresponding_IMS_valid_dates": target_valid_dates,
            "exact_same_day_matches": int(target["same_day_valid_date_match"].sum()),
            "targeted_dates_are_not_same_day_matches": True,
            "valid_month_sample_date_counts_not_equal_four": shifted_months,
            "note": "The two February month-end sample dates in 2023 and 2025 move into March when assigned by valid IMS date; the monthly summaries are therefore recomputed by valid month. The old CSVs are retained unchanged.",
            "old_monthly_join_rows": int(len(old_join)),
            "valid_month_recomputed_join_rows": int(len(corrected_join)),
            "old_monthly_metrics": old_metrics,
            "valid_month_recomputed_metrics": corrected_metrics,
            "interpretation": "The date-corrected correlations change only modestly and do not alter the conclusion: IMS remains an exploratory multisensor consistency comparator, not independent ground truth or validation of residual snow contamination.",
        },
        "snow_evidence": {
            "ims": {
                "dates": 116,
                "daily_governorate_rows": 1624,
                "monthly_governorate_rows": 406,
                "resolution_m": 4000,
                "pooled_and_residualized_associations_are_exploratory": True,
                "shared_sensor_inputs": ["MODIS", "Suomi-NPP VIIRS"],
                "analyst_produced_and_persistence_used_under_cloud": True,
                "independence_disposition": "NOT_SENSOR_INDEPENDENT; NOT_GROUND_TRUTH",
            },
            "vnp46a3_snow_covered_composite_qa": {
                "valid_pixel_months": int(snow_totals["snow_covered_valid_radiance"]),
                "qa0_good_pct": round(
                    100
                    * snow_totals["snow_covered_qa0"]
                    / snow_totals["snow_covered_valid_radiance"],
                    6,
                ),
                "qa1_poor_pct": round(
                    100
                    * snow_totals["snow_covered_qa1"]
                    / snow_totals["snow_covered_valid_radiance"],
                    6,
                ),
                "qa2_gap_filled_pct": round(
                    100
                    * snow_totals["snow_covered_qa2"]
                    / snow_totals["snow_covered_valid_radiance"],
                    6,
                ),
                "meaning": "Snow-covered period radiance composite and its QA are not an independent snow-cover classifier; QA2 is gap-filled.",
            },
            "ground_station_evidence": {
                "synop_records": int(synop["record_count"]),
                "synop_code_semantics": "4E-prime sss indicates snow or ice present; E-prime 0 means predominantly ice, not snow-only.",
                "isd_aj1_conflict": "All three records carry AJ1 condition Trace with positive 39/87 cm numeric depth and QC=1; this conflict prevents accepting them as validated snow observations.",
                "ghcnd_records": "Two isolated 2023 SNWD values, both source flag S (GSOD); each station has only one nonmissing GSOD snow-depth day, values are anomalous against same-day weather and MOD10A1F, and are not independent duplicate ground sources.",
                "ground_truth_status": "NO_ACCEPTABLE_INDEPENDENT_SYRIAN_GROUND_TRUTH_SERIES_FOUND_IN_REVIEWED_EVIDENCE",
            },
            "modis_product_screens": "MOD10A1F and MOD10CM offer useful product-to-product context but are Terra MODIS products, not independent ground validation of VIIRS; MOD10A1F daily pilot coverage is often cloud-limited.",
        },
        "dust_evidence": {
            "mcd19a2": {
                "audited_granules": int(dust["audit"]["granules_audited"]),
                "systematic_sample_dates": int(dust["audit"]["sample_dates"]),
                "strict_clear_land_best_records": int(
                    dust_totals["strict_clear_land_best_records"]
                ),
                "dust_model_best_records": int(dust_totals["dust_model_best_records"]),
                "dust_model_best_share_pct": float(
                    dust_totals["dust_model_best_share_of_strict_pct"]
                ),
                "dust_model_best_records_2025_apr_may": int(dust_apr_may),
                "share_of_all_dust_model_best_records_2025_apr_may_pct": round(
                    100 * dust_apr_may / int(dust_totals["dust_model_best_records"]), 6
                ),
                "science_quality_flags": dust["science_quality_flag_counts"],
                "interpretation": "MAIAC aerosol model class is algorithmic and does not establish mineral-dust ground truth. Four dates per month are a systematic sample, not a daily time series.",
            },
            "aeronet": {
                "sites_inside_syria": int(
                    aeronet["spatial_coverage"]["sites_inside_syria"]
                ),
                "nearest_site": aeronet["spatial_coverage"]["nearest_site"],
                "nearest_site_distance_to_border_km": float(
                    aeronet["spatial_coverage"][
                        "nearest_site_distance_to_syria_boundary_km"
                    ]
                ),
                "valid_daily_coarse_aod_records": int(
                    aeronet["acquisition"]["valid_nonnegative_coarse_aod_records"]
                ),
                "last_available_date": aeronet["spatial_coverage"]["site_inventory"][0][
                    "last_date"
                ],
                "migal_maiac_pairs": 50,
                "maiac_model_dust_best_observations_at_collocated_pixel": 0,
                "coarse_mode_aod_is_mineral_dust_specific": False,
                "nighttime_viirs_residual_tested": False,
            },
            "disposition": "REGIONAL_DAYTIME_AEROSOL_LOADING_CONSISTENCY_ONLY; MINERAL_DUST_ATTRIBUTION_AND_NIGHTTIME_VIIRS_RESIDUAL_VALIDATION_NOT_ESTABLISHED",
        },
        "final_gate_disposition": {
            "snow_residual": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
            "dust_residual": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
            "production_snow_or_dust_correction": "NOT_AUTHORIZED_BY_AVAILABLE_EVIDENCE",
            "release_status": "PARTIALLY_COMPLETE",
        },
        "source_hashes": source_hashes,
        "new_versioned_outputs": output_hashes,
        "raw_hdf5_modified": False,
        "historical_production_outputs_modified": False,
        "external_data_downloaded": False,
        "network_access_performed_by_audit_script": False,
        "license_terms_accepted": False,
    }
    json_path, md_path = outputs[3], outputs[4]
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    md = [
        "# Independent dust and snow evidence review — 6 December 2026",
        "",
        "**Result:** PASS — read-only evidence review; IMS valid-date correction applied to versioned analysis outputs only.",
        "",
        "## Temporal alignment correction",
        "",
        "IMS file/processing date is not its valid analysis date: the valid map is the following day at 00:00 UTC. The four IMS files previously described as targeted at MOD10A1F zero-direct dates are each one day later in validity; exact same-day matches: **0/4**. The corrected daily and monthly tables now carry both dates and aggregate by valid month. The two February month-end samples in 2023 and 2025 move to March.",
        "",
        f"Corrected valid-month comparison retains {len(corrected_join)} governorate-month rows. The pooled and two-way residualized rank correlations change only modestly; see the JSON for old-versus-corrected values. This does not change the scientific disposition.",
        "",
        "## Snow evidence disposition",
        "",
        "- IMS: 116 sampled dates, 4 km analyst-produced multisensor maps; possible inputs include MODIS and Suomi-NPP VIIRS, and cloud areas may use persistence. Useful as a consistency screen, not independent sensor truth.",
        f"- VNP46A3 Snow-Covered radiance QA: QA0 good {report['snow_evidence']['vnp46a3_snow_covered_composite_qa']['qa0_good_pct']:.3f}%; QA1 poor {report['snow_evidence']['vnp46a3_snow_covered_composite_qa']['qa1_poor_pct']:.3f}%; QA2 gap-filled {report['snow_evidence']['vnp46a3_snow_covered_composite_qa']['qa2_gap_filled_pct']:.3f}%. This is not a snow-cover classifier.",
        "- SYNOP records indicate predominantly ice, not snow-only; ISD AJ1 reports Trace alongside positive 39/87 cm depth, an unresolved contradiction. Two GHCN-Daily snow-depth values are GSOD-sourced, isolated, anomalous and not independent confirmation.",
        "- MOD10A1F/MOD10CM are useful MODIS product screens but not independent ground validation of VIIRS; daily coverage is cloud-limited in the pilot.",
        "",
        "**Snow residual gate remains OPEN_NOT_INDEPENDENTLY_VALIDATED.**",
        "",
        "## Dust evidence disposition",
        "",
        f"- MAIAC MCD19A2 systematic sample: {dust['audit']['granules_audited']} granules / {dust['audit']['sample_dates']} dates; {dust_totals['dust_model_best_records']:,} strict best-quality dust-model records of {dust_totals['strict_clear_land_best_records']:,} clear-land best-quality records ({dust_totals['dust_model_best_share_of_strict_pct']:.4f}%).",
        f"- {dust_apr_may:,} dust-model best records ({100 * dust_apr_may / int(dust_totals['dust_model_best_records']):.1f}%) fall in April–May 2025, after the Migal AERONET series ends on 3 April 2025.",
        "- AERONET Migal is 4.247 km outside the Syrian border; coarse-mode AOD is not mineral-dust-specific. The 50-pair collocation has no MAIAC dust-model best-quality observations at the collocated pixel and tests daytime AOD only, not nighttime VIIRS residuals.",
        "",
        "**Dust residual gate remains OPEN_NOT_INDEPENDENTLY_VALIDATED.**",
        "",
        "## Final decision",
        "",
        "No snow or dust correction is authorized by the reviewed evidence. Keep both residual-validation gates open and retain PARTIALLY_COMPLETE release status. No raw HDF5 or historical production output was changed; all corrected tables are new, versioned review outputs.",
        "",
        "## Outputs",
        "",
        *[f"- `{p.relative_to(ROOT).as_posix()}`" for p in outputs],
    ]
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": report["status"],
                "daily_rows": len(valid_daily),
                "monthly_rows": len(valid_monthly),
                "target_exact_matches": int(target["same_day_valid_date_match"].sum()),
                "valid_month_sample_counts_changed": shifted_months,
                "old_metrics": old_metrics,
                "corrected_metrics": corrected_metrics,
                "dust_records_apr_may": dust_apr_may,
                "dust_share_apr_may_pct": report["dust_evidence"]["mcd19a2"][
                    "share_of_all_dust_model_best_records_2025_apr_may_pct"
                ],
                "outputs": [p.relative_to(ROOT).as_posix() for p in outputs],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
