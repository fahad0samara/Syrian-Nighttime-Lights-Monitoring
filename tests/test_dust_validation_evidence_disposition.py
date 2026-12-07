import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "dust_validation_evidence_disposition_2026_12_05_v3"
    / "dust_validation_evidence_disposition.json"
)


def load():
    return json.loads(EVIDENCE.read_text(encoding="utf-8"))


def test_aeronet_is_regional_only_and_source_hashes_are_verified():
    data = load()
    coverage = data["aeronet_spatial_coverage"]
    assert coverage["sites_inside_syria"] == 0
    assert coverage["sites_within_500km"] == 12
    assert coverage["nearest_site"] == "Migal"
    assert abs(coverage["nearest_site_distance_to_syria_boundary_km"] - 4.247) < 0.001
    assert coverage["migal_daily_records"] == 682
    assert all(x["hash_match"] for x in data["aeronet_source_integrity"].values())


def test_migal_maiac_collocation_is_aerosol_consistency_not_dust_validation():
    collocation = load()["regional_maiac_aeronet_collocation"]
    assert collocation["unique_date_pairs"] == 50
    assert collocation["maiac_model_counts"] == {"0": 96}
    assert collocation["maiac_dust_model_best_quality_observations"] == 0
    assert abs(collocation["total_aod550"]["spearman_rho"] - 0.7796186944667212) < 1e-12
    assert (
        abs(
            collocation["coarse_mode_aod500_secondary"]["spearman_rho"]
            - 0.5817605559178182
        )
        < 1e-12
    )


def test_maiac_syria_pilot_is_single_day_and_has_only_six_dust_best_records():
    data = load()
    pilot = data["maiac_single_day_syria_pilot"]
    assert pilot["date"] == "2024-08-13"
    assert len(pilot["tiles"]) == 2
    assert pilot["syria_strict_clear_land_best_records"] == 414899
    assert pilot["syria_dust_model_valid_records"] == 60
    assert pilot["syria_dust_model_best_quality_records"] == 6
    assert data["range_policy_reconciliation"]["strict_policy_difference_records"] == 0


def test_dust_validation_gate_remains_open_and_no_production_change_is_claimed():
    data = load()
    assert data["disposition"]["regional_aerosol_loading_consistency_check"] == (
        "SUPPORTED_AS_EXPLORATORY_REGIONAL_COMPARATOR"
    )
    assert data["disposition"]["mineral_dust_validation"] == "NOT_ESTABLISHED"
    assert data["dust_gate_disposition"] == "OPEN_NOT_INDEPENDENTLY_VALIDATED"
    assert data["disposition"]["nighttime_viirs_residual_validation"] == "NOT_TESTED"
    assert data["disposition"]["production_correction"] == "NOT_AUTHORIZED"
    assert data["raw_files_modified"] is False
    assert data["production_outputs_modified"] is False
    assert data["network_access_performed"] is False
    assert data["downloads"] is False
    assert data["license_or_terms_accepted"] is False
