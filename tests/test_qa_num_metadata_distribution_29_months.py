import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/readiness/project_closure_2026_11"


def test_metadata_is_stable_across_58_granules():
    s = json.loads(
        (OUT / "qa_num_metadata_and_distribution_29_months.json").read_text(
            encoding="utf-8"
        )
    )
    assert s["granules_checked"] == 58 and s["months"] == 29
    assert (
        s["qa_metadata_signature_count"] == 1 and s["num_metadata_signature_count"] == 1
    )
    assert s["qa_metadata_identical_all_granules"] is True
    assert s["num_metadata_identical_all_granules"] is True
    assert s["qa_metadata_reference"]["_FillValue"] == [255]
    assert s["num_metadata_reference"]["_FillValue"] == [65535]
    assert (
        s["num_valid_value_min_global"] == 0 and s["num_valid_value_max_global"] == 31
    )


def test_qa_num_fill_partitions_reconcile_without_forcing_masks_equal():
    s = json.loads(
        (OUT / "qa_num_metadata_and_distribution_29_months.json").read_text(
            encoding="utf-8"
        )
    )
    assert s["all_rows_reconcile"] is True
    assert s["qa_classes_partition_all_syria_footprints"] is True
    assert s["num_valid_fill_partition_all_syria_footprints"] is True
    assert s["qa_fill_num_valid_pixels_syria_total"] == 681
    assert s["qa_nonfill_num_fill_pixels_syria_total"] == 0
    assert s["fill_disagreement_pixels_syria_total"] == 681


def test_january_disagreement_counts_reconcile_by_tile():
    with (OUT / "qa_num_metadata_and_distribution_29_months.csv").open(
        newline="", encoding="utf-8-sig"
    ) as f:
        rows = [r for r in csv.DictReader(f) if r["month"] == "2024-01"]
    assert len(rows) == 2
    assert sum(int(r["qa_fill_num_valid"]) for r in rows) == 48
    assert sum(int(r["qa_nonfill_num_fill"]) for r in rows) == 0
    assert {r["tile"]: int(r["qa_fill_num_valid"]) for r in rows} == {
        "h21v05": 47,
        "h22v05": 1,
    }
