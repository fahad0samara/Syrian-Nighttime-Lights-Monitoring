import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = (
    ROOT
    / "data/readiness/project_closure_2026_11/platform_comparability_access_refresh_2026_12_05"
    / "platform_comparability_access_refresh_2026_12_05.json"
)


def test_current_storage_estimate_is_above_floor_without_downloading():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    storage = data["current_storage"]
    assert storage["storage_gate_pass_for_full_download"] is True
    assert (
        storage["estimated_free_after_full_download_gb_decimal"]
        > storage["safety_floor_gb_decimal"]
    )
    assert data["no_downloads"] is True


def test_laads_authorization_remains_the_access_blocker():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    access = data["authorization"]
    assert access["access_granted"] is False
    assert access["laads_app_approval_required"] is True
    assert access["approval_performed"] is False


def test_local_platform_series_has_no_noaa20_or_noaa21_overlap():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    local = data["local_snpp_series"]
    assert local["monthly_granules"] == 58
    assert local["footprint_pixels"] == local["dnb_platform_class_0_snpp"] == 31038816
    assert local["noaa20_pixels"] == local["noaa21_pixels"] == 0
    assert local["local_noaa20_pilot_granules"] == 0


def test_platform_gate_stays_open_and_no_production_change():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert data["disposition"] == "METADATA_AVAILABLE_LAADS_AUTHORIZATION_REQUIRED"
    assert data["no_network_access"] is True
    assert data["raw_or_production_files_modified"] is False
    assert data["release_status"] == "PARTIALLY_COMPLETE"
