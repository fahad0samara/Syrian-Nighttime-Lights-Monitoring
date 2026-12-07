import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = (
    ROOT
    / "data/readiness/project_closure_2026_11/osdi_metar_awos_context_2023_12_09"
    / "osdi_metar_awos_context_2023_12_09.json"
)


def test_target_metar_matches_synop_temperature_but_not_snow_depth():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    target = data["target_0600Z"]
    assert target["temperature_C"] == target["comparison_SYNOPTMP_C"] == 12
    assert target["visibility_m"] == 9999
    assert target["present_weather_code"] == "none reported"
    assert target["comparison_AJ1"] == "0087,3,1,008700,9,9"
    assert "does not measure snow depth" in target["interpretation"]


def test_awos_context_is_not_promoted_to_snow_ground_truth():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert data["station"]["observation_system"].startswith(
        "Automated Weather Observing System"
    )
    assert data["daily_context"]["hourly_METAR_reports"] == 22
    assert data["daily_context"]["reports_with_explicit_snow_or_ice_weather"] == 0
    assert "cannot validate ground cover" in data["decision"]
    assert data["preservation"]["production_outputs_modified"] is False


def test_release_gate_remains_open():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert data["release_status"] == "PARTIALLY_COMPLETE"
    assert "not ground truth" in data["decision"]
