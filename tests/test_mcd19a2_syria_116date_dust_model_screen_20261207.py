import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT / "data/readiness/project_closure_2026_11/"
    "mcd19a2_syria_116date_dust_model_screen_2023_2025_20261207"
)


def test_mcd19a2_116_period_screen_is_complete_and_reconciled():
    summary = json.loads(
        (EVIDENCE / "mcd19a2_syria_116date_dust_model_screen_summary.json").read_text(
            encoding="utf-8"
        )
    )
    with (EVIDENCE / "mcd19a2_syria_daily_dust_model_screen_116_dates.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        daily = list(csv.DictReader(stream))
    with (EVIDENCE / "mcd19a2_syria_governorate_dust_model_screen_1624_rows.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        governorates = list(csv.DictReader(stream))

    assert summary["status"] == (
        "PASS_116_PERIOD_232_GRANULE_SCREEN; DUST_CAUSALITY_NOT_ESTABLISHED"
    )
    assert summary["sampling"]["sampled_periods"] == len(daily) == 116
    assert summary["sampling"]["granules"] == 232
    assert summary["sampling"]["governorate_date_rows"] == len(governorates) == 1624
    assert len({row["date"] for row in daily}) == 116
    assert len({(row["date"], row["adm1_pcode"]) for row in governorates}) == 1624
    assert all(int(row["granules"]) == 2 for row in daily)
    assert all(
        int(row["dust_model_best_records"])
        <= int(row["strict_clear_land_best_records"])
        for row in daily
    )
    assert all(
        int(row["dust_model_valid_records"]) <= int(row["aod_qa_valid_records"])
        for row in daily
    )
    for row in daily:
        hashes = row["source_granule_sha256"].split(";")
        assert len(hashes) == 2
        assert all(re.fullmatch(r"[0-9a-f]{64}", digest) for digest in hashes)
    for key in (
        "aod_qa_valid_records",
        "aod_best_quality_records",
        "strict_clear_land_best_records",
        "dust_model_valid_records",
        "dust_model_best_records",
    ):
        assert sum(int(row[key]) for row in daily) == summary["totals"][key]
    assert summary["raw_files_modified"] is False
    assert summary["production_outputs_modified"] is False
    assert summary["correction_applied"] is False
