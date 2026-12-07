import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/readiness/project_closure_2026_11"


def test_january_qa_snow_landwater_partitions_reconcile():
    summary = json.loads(
        (OUT / "jan2024_qa_snow_landwater_intersections.json").read_text(
            encoding="utf-8"
        )
    )
    assert all(summary["checks"].values())
    assert summary["rows"] == 14


def test_january_coastal_governorates_qa1_landwater_intersection():
    with (OUT / "jan2024_qa_snow_landwater_intersections.csv").open(
        newline="", encoding="utf-8-sig"
    ) as stream:
        rows = {r["adm1_pcode"]: r for r in csv.DictReader(stream)}
    expected = {
        "SY05": (688, 674, 12),
        "SY06": (1023, 1014, 8),
        "SY10": (922, 904, 12),
    }
    for code, (qa1, land_no_desert, coastal) in expected.items():
        row = rows[code]
        assert int(row["snow_free_qa1_valid"]) == qa1
        assert int(row["qa1_valid_land_no_desert"]) == land_no_desert
        assert int(row["qa1_valid_coastal"]) == coastal


def test_snow_covered_layer_is_separate_not_paired_with_snow_free_qa1():
    with (OUT / "jan2024_qa_snow_landwater_intersections.csv").open(
        newline="", encoding="utf-8-sig"
    ) as stream:
        rows = {r["adm1_pcode"]: r for r in csv.DictReader(stream)}
    assert int(rows["SY05"]["snow_covered_qa2_valid"]) == 50314
    assert int(rows["SY06"]["snow_covered_qa2_valid"]) == 13538
    assert int(rows["SY10"]["snow_covered_qa2_valid"]) == 10522
