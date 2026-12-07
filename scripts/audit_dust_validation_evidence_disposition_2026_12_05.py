from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/readiness/project_closure_2026_11"
OUT = BASE / "dust_validation_evidence_disposition_2026_12_05_v3"
FILES = {
    "local_inventory": BASE
    / "independent_dust_evidence_local_inventory_2026_12_03.json",
    "aeronet_regional": BASE / "aeronet_sda20_regional_reference_audit_2026_12_05.json",
    "aeronet_collocation": BASE
    / "aeronet_migal_maiac_collocation_2026_12_05/aeronet_migal_maiac_collocation_audit.json",
    "aeronet_sensitivity": BASE
    / "aeronet_migal_match_window_sensitivity_2026_12_05/aeronet_migal_match_window_sensitivity_2026_12_05.json",
    "maiac_pilot": BASE / "mcd19a2_pilot_2024_08_13_syria_summary_v4.json",
    "range_policy": BASE
    / "mcd19a2_range_policy_implementation_reconciliation_2026_12_04.json",
}


def read(key: str) -> dict:
    return json.loads(FILES[key].read_text(encoding="utf-8-sig"))


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing evidence: {OUT}")
    inventory = read("local_inventory")
    regional = read("aeronet_regional")
    collocation = read("aeronet_collocation")
    sensitivity = read("aeronet_sensitivity")
    pilot = read("maiac_pilot")
    range_policy = read("range_policy")

    site = next(
        x
        for x in regional["spatial_coverage"]["site_inventory"]
        if x["site_name"] == "Migal"
    )
    raw_aeronet_root = (
        ROOT / "data/raw/aerosol/aeronet_migal_sda_level2_daily_2023_2025"
    )
    source_hashes = {}
    for filename, expected in [
        (
            "aeronet_migal_sda_level2_daily_2023_01_01_to_2025_05_31.txt",
            collocation["source_integrity"]["daily_sha256"],
        ),
        (
            "aeronet_migal_sda_level2_all_points_2023_01_01_to_2025_05_31.txt",
            collocation["source_integrity"]["all_points_sha256"],
        ),
    ]:
        path = raw_aeronet_root / filename
        source_hashes[filename] = {
            "exists": path.is_file(),
            "sha256_expected": expected,
            "sha256_actual": hashlib.sha256(path.read_bytes()).hexdigest()
            if path.is_file()
            else None,
        }
        source_hashes[filename]["hash_match"] = (
            source_hashes[filename]["sha256_actual"] == expected
        )

    match = collocation["collocation"]
    pilot_result = {
        key: pilot[key]
        for key in [
            "syria_pixel_orbit_records",
            "syria_aod_best_quality_records",
            "syria_strict_clear_land_best_records",
            "syria_dust_model_valid_records",
            "syria_dust_model_best_quality_records",
            "syria_dust_model_best_records",
            "syria_background_model_best_records",
        ]
    }
    pilot_result["tiles"] = pilot["tiles"]
    pilot_result["date"] = pilot["date"]
    report = {
        "audit": "Independent dust-validation evidence disposition for Syrian nighttime-lights residual review",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Read-only reconciliation of existing MAIAC MCD19A2 pilot, AERONET SDA regional comparator, Migal/MAIAC collocation, match-window sensitivity and range-policy correction. No new data acquisition.",
        "local_aerosol_inventory": {
            "raw_aerosol_data_file_count": inventory["raw_aerosol_data_file_count"],
            "mcd19a2_granule_hash_checks_pass": inventory[
                "mcd19a2_granule_hash_checks_pass"
            ],
            "mcd19a2_granule_hash_checks_total": inventory[
                "mcd19a2_granule_hash_checks_total"
            ],
            "dust_residual_validation_status": inventory[
                "dust_residual_validation_status"
            ],
        },
        "aeronet_spatial_coverage": {
            "sites_inside_syria": regional["spatial_coverage"]["sites_inside_syria"],
            "sites_within_500km": regional["spatial_coverage"][
                "sites_within_500km_of_syria"
            ],
            "nearest_site": regional["spatial_coverage"]["nearest_site"],
            "nearest_site_distance_to_syria_boundary_km": regional["spatial_coverage"][
                "nearest_site_distance_to_syria_boundary_km"
            ],
            "migal_daily_records": site["daily_records"],
            "migal_valid_coarse_mode_aod_records": site[
                "valid_coarse_mode_aod_records"
            ],
            "migal_first_date": site["first_date"],
            "migal_last_date": site["last_date"],
        },
        "aeronet_source_integrity": source_hashes,
        "regional_maiac_aeronet_collocation": {
            "site": collocation["aeronet"]["site"],
            "inside_syria": collocation["aeronet"]["inside_syria"],
            "distance_to_syria_boundary_km": collocation["aeronet"][
                "distance_to_syria_adm0_boundary_km"
            ],
            "distance_to_sampled_maiac_pixel_center_m": collocation["aeronet"][
                "distance_to_sampled_maiac_pixel_center_m"
            ],
            "orbit_level_matches": match["orbit_level_matches"],
            "unique_date_pairs": match["unique_date_pairs"],
            "unmatched_valid_orbit_observations": match[
                "unmatched_valid_orbit_observations"
            ],
            "maximum_absolute_time_difference_minutes": match[
                "maximum_absolute_time_difference_minutes"
            ],
            "total_aod550": match["maiac_vs_aeronet_total_aod550"],
            "coarse_mode_aod500_secondary": match[
                "maiac_vs_aeronet_coarse_aod500_secondary"
            ],
            "maiac_best_clear_land_observations": collocation["maiac"][
                "best_clear_land_orbit_pixel_observations"
            ],
            "maiac_model_counts": collocation["maiac"]["model_counts"],
            "maiac_dust_model_best_quality_observations": collocation["maiac"][
                "dust_model_best_quality_observations"
            ],
        },
        "temporal_match_window_sensitivity": sensitivity["match_window_sensitivity"],
        "maiac_single_day_syria_pilot": pilot_result,
        "range_policy_reconciliation": {
            "determination": range_policy["determination"],
            "strict_records_primary_file_range": range_policy["pilot_effect"][
                "strict_records_primary_file_range"
            ],
            "strict_policy_difference_records": range_policy["pilot_effect"][
                "strict_policy_difference_records"
            ],
            "dust_model_best_primary": range_policy["pilot_effect"][
                "dust_model_best_primary"
            ],
            "dust_model_best_guide_sensitivity": range_policy["pilot_effect"][
                "dust_model_best_guide_sensitivity"
            ],
        },
        "disposition": {
            "regional_aerosol_loading_consistency_check": "SUPPORTED_AS_EXPLORATORY_REGIONAL_COMPARATOR",
            "mineral_dust_validation": "NOT_ESTABLISHED",
            "independent_syrian_dust_residual_validation": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
            "nighttime_viirs_residual_validation": "NOT_TESTED",
            "production_correction": "NOT_AUTHORIZED",
        },
        "key_limitations": [
            "No AERONET site lies inside the Syrian ADM1 polygons; Migal is approximately 4.25 km outside the Syria ADM0 boundary.",
            "AERONET SDA coarse-mode AOD is not chemically specific to mineral dust; sea salt and other coarse aerosols can contribute.",
            "The 50-date MAIAC/AERONET collocation assesses daytime aerosol retrieval consistency, not nighttime VIIRS radiance residuals.",
            "All 96 retained MAIAC best-clear-land observations at the collocated pixel use aerosol_model=0 (background); none use the dust model.",
            "The Syria MAIAC pilot covers one date and two tiles; only six dust-model best-quality records are present among 60 dust-model valid records.",
            "The 2025 AERONET stratum has only four collocated dates; the returned Migal daily record ends 2025-04-03 although the request ran through 2025-05-31.",
            "The MCD19A2 range-policy correction is implemented and had zero numerical effect on the 2024-08-13 pilot, but it does not solve independent dust validation.",
        ],
        "dust_gate_disposition": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
        "release_status": "PARTIALLY_COMPLETE",
        "raw_files_modified": False,
        "production_outputs_modified": False,
        "network_access_performed": False,
        "downloads": False,
        "license_or_terms_accepted": False,
    }
    OUT.mkdir(parents=True, exist_ok=False)
    (OUT / "dust_validation_evidence_disposition.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lines = [
        "# Dust-validation evidence disposition",
        "",
        f"Generated: {report['generated_utc']}",
        "",
        f"- AERONET sites inside Syria: {report['aeronet_spatial_coverage']['sites_inside_syria']}; within 500 km: {report['aeronet_spatial_coverage']['sites_within_500km']}.",
        f"- Nearest site: Migal, {report['aeronet_spatial_coverage']['nearest_site_distance_to_syria_boundary_km']:.3f} km outside Syria.",
        f"- Migal/MAIAC collocation: {match['unique_date_pairs']} unique dates; total-AOD550 Spearman rho={match['maiac_vs_aeronet_total_aod550']['spearman_rho']:.3f}; coarse-mode AOD500 rho={match['maiac_vs_aeronet_coarse_aod500_secondary']['spearman_rho']:.3f}.",
        f"- MAIAC model counts at the collocated pixel: {collocation['maiac']['model_counts']}; dust-model best-quality observations: {collocation['maiac']['dust_model_best_quality_observations']}.",
        f"- Syria MAIAC pilot: one date, two tiles; {pilot['syria_dust_model_valid_records']} dust-model valid records and {pilot['syria_dust_model_best_quality_records']} dust-model best-quality records.",
        "- The AERONET/MAIAC result supports regional daytime aerosol-loading consistency only. It is not mineral-dust ground truth and does not validate nighttime VIIRS residuals.",
        "",
        "Decision: retain the regional comparator as exploratory evidence; independent Syrian dust-residual validation remains OPEN_NOT_INDEPENDENTLY_VALIDATED. No production correction is authorized.",
        "",
        "No raw files, production outputs, downloads or license acceptance were involved.",
    ]
    (OUT / "dust_validation_evidence_disposition.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "aeronet_sites_inside_syria": report["aeronet_spatial_coverage"][
                    "sites_inside_syria"
                ],
                "aeronet_sites_within_500km": report["aeronet_spatial_coverage"][
                    "sites_within_500km"
                ],
                "migal_distance_km": report["aeronet_spatial_coverage"][
                    "nearest_site_distance_to_syria_boundary_km"
                ],
                "collocation_dates": match["unique_date_pairs"],
                "total_aod550_rho": match["maiac_vs_aeronet_total_aod550"][
                    "spearman_rho"
                ],
                "coarse_aod500_rho": match["maiac_vs_aeronet_coarse_aod500_secondary"][
                    "spearman_rho"
                ],
                "maiac_dust_model_collocation": collocation["maiac"][
                    "dust_model_best_quality_observations"
                ],
                "syria_dust_model_best": pilot["syria_dust_model_best_quality_records"],
                "gate": report["dust_gate_disposition"],
                "output": str(OUT.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
