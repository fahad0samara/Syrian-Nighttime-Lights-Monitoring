import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/readiness/project_closure_2026_11"


def test_january_2024_qa1_spatial_audit_reconciles():
    summary = json.loads(
        (OUT / "jan2024_qa1_spatial_summary.json").read_text(encoding="utf-8")
    )
    assert all(summary["checks"].values())
    records = summary["records"]
    target = {row["adm1_pcode"]: row for row in records if row["tile"] == "h21v05"}
    assert set(target) == {"SY05", "SY06", "SY10"}
    assert target["SY05"]["qa1_valid_pixels"] == 688
    assert target["SY06"]["qa1_valid_pixels"] == 1023
    assert target["SY10"]["qa1_valid_pixels"] == 922
    assert target["SY05"]["qa1_8_connected_components"] == 55
    assert target["SY06"]["qa1_8_connected_components"] == 38
    assert target["SY10"]["qa1_8_connected_components"] == 45


def test_january_2024_qa1_spatial_grid_bins_reconcile():
    import csv

    with (OUT / "jan2024_qa1_spatial_governorate_tile.csv").open(
        newline="", encoding="utf-8-sig"
    ) as stream:
        records = list(csv.DictReader(stream))
    with (OUT / "jan2024_qa1_spatial_grid_bins.csv").open(
        newline="", encoding="utf-8-sig"
    ) as stream:
        bins = list(csv.DictReader(stream))
    for row in records:
        total = sum(
            int(item["qa1_valid_pixel_count"])
            for item in bins
            if item["tile"] == row["tile"] and item["adm1_pcode"] == row["adm1_pcode"]
        )
        assert total == int(row["qa1_valid_pixels"])
