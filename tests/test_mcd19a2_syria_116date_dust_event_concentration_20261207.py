import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT / "data/readiness/project_closure_2026_11/"
    "mcd19a2_syria_116date_dust_event_concentration_20261207"
)


def test_mcd19a2_dust_event_concentration_and_aeronet_crosscheck():
    summary = json.loads(
        (EVIDENCE / "mcd19a2_dust_event_concentration_summary.json").read_text(
            encoding="utf-8"
        )
    )
    concentration = summary["concentration"]
    aeronet = summary["aeronet_same_day_near_border_cross_check"]
    assert summary["status"] == (
        "PASS_EVENT_CONCENTRATION_RECONCILED; DUST_CAUSALITY_NOT_ESTABLISHED"
    )
    assert summary["total_dust_model_best_records"] == 18283
    assert concentration["top_date"] == "2025-04-07"
    assert concentration["top_date_records"] == 13212
    assert round(concentration["top_date_share_pct"], 1) == 72.3
    assert concentration["top_four_records"] == 17191
    assert round(concentration["top_four_share_pct"], 1) == 94.0
    assert concentration["top_two_governorate_records"] == 14925
    assert round(concentration["top_two_governorate_share_pct"], 1) == 81.6
    event = summary["2025_04_07_orbit"]
    assert event["positive_orbit_count"] == 1
    assert event["positive_orbit_timestamp"] == "20250970645T"
    assert event["positive_orbit_records"] == 13212
    assert event["all_event_dust_labels_in_one_orbit"] is True
    assert aeronet["site"] == "Tel-Aviv_University"
    assert aeronet["site_inside_syria"] is False
    assert round(aeronet["distance_to_syria_boundary_km"], 1) == 100.6
    assert round(aeronet["time_delta_minutes"], 2) == 7.43
    assert round(aeronet["aeronet_coarse_mode_aod500"], 4) == 0.4308
    assert aeronet["maiac_aerosol_model_code"] == 0
    assert summary["production_outputs_modified"] is False
    assert summary["correction_applied"] is False

    with (EVIDENCE / "mcd19a2_dust_model_monthly_29_months.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        months = list(csv.DictReader(stream))
    with (EVIDENCE / "mcd19a2_dust_model_governorate_totals_14.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        governorates = list(csv.DictReader(stream))
    assert len(months) == 29
    assert len(governorates) == 14
