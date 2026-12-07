import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/readiness/project_closure_2026_11"


def test_january_qa_num_lwm_audit_scope_and_metadata():
    s = json.loads(
        (OUT / "jan2024_qa_num_lwm_governorate.json").read_text(encoding="utf-8")
    )
    assert s["rows"] == 88 and s["governorate_tile_footprints"] == 17
    assert s["all_governorate_tile_footprints_nonempty"] is True
    assert s["qa_known_code_partition_pixels"] == s["lwm_known_code_partition_pixels"]
    assert s["num_semantics"].startswith("Number of observations")
    assert s["raw_hdf5_modified"] is False and s["production_outputs_modified"] is False


def test_january_qa_fill_and_num_fill_are_not_assumed_equivalent():
    s = json.loads(
        (OUT / "jan2024_qa_num_lwm_governorate.json").read_text(encoding="utf-8")
    )
    assert s["qa_fill_num_fill_equal"] is None
    assert s["qa_fill_num_disagreement_pixels"] == 48
    assert "not required to coincide" in s["qa_fill_num_fill_note"]


def test_january_qa_num_cross_tab_reconciles_counts():
    with (OUT / "jan2024_qa_num_lwm_governorate.csv").open(
        newline="", encoding="utf-8-sig"
    ) as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 88
    for r in rows:
        assert int(r["valid_num_count"]) + int(r["num_fill_count"]) == int(
            r["pixel_count"]
        )
        assert int(r["num_le3_count"]) + int(r["num_gt3_count"]) == int(
            r["valid_num_count"]
        )
        assert int(r["valid_radiance_count"]) <= int(r["pixel_count"])
