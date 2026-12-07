import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)


def test_spatial_edge_audit_covers_full_58_tile_month_series():
    audit = json.loads(
        (EVIDENCE / "noaa20_lwm_mismatch_spatial_edge_audit.json").read_text(
            encoding="utf-8"
        )
    )
    assert audit["valid_lwm_pixel_month_pairs"] == 66_786_526
    assert audit["lwm_mismatch_pixels"] == 485_126
    assert (
        len(
            list(
                __import__("csv").DictReader(
                    (EVIDENCE / "noaa20_lwm_mismatch_spatial_edge_monthly.csv").open(
                        encoding="utf-8-sig"
                    )
                )
            )
        )
        == 58
    )


def test_valid_land_water_disagreements_are_edge_localized():
    audit = json.loads(
        (EVIDENCE / "noaa20_lwm_mismatch_spatial_edge_audit.json").read_text(
            encoding="utf-8"
        )
    )
    assert audit["mismatch_boundary_proximity_fraction"] == 1.0
    assert audit["mismatch_more_than_one_pixel_from_either_sensor_boundary"] == 0


def test_spatial_edge_audit_does_not_change_production_or_close_gate():
    audit = json.loads(
        (EVIDENCE / "noaa20_lwm_mismatch_spatial_edge_audit.json").read_text(
            encoding="utf-8"
        )
    )
    assert audit["production_outputs_modified"] is False
    assert (
        audit["platform_gate"]
        == "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION"
    )
