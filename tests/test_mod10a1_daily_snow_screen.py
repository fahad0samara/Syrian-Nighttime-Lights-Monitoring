import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def test_mod10a1_daily_screen_is_limited_and_not_overclaimed():
    audit = json.loads(
        (
            BASE / "mod10a1_daily_snow_independent_product_screen_2024_02_13.json"
        ).read_text(encoding="utf-8")
    )
    table = pd.read_csv(BASE / "mod10a1_daily_snow_governorate_2024_02_13.csv")
    assert audit["date"] == "2024-02-13"
    assert audit["governorates"] == 14
    assert len(table) == 14
    assert audit["national"]["footprint_pixels"] == 876410
    assert round(audit["national"]["valid_coverage_qa0_pct"], 2) == 3.89
    assert audit["flag_diagnostics"]["flagged_snow_pixels_qa0"] == 997
    assert (
        audit["conclusion"]
        == "ADDITIONAL_DAILY_PRODUCT_EVIDENCE_FOUND_BUT_INSUFFICIENT_FOR_INDEPENDENT_VALIDATION"
    )
    assert audit["safeguards"]["production_outputs_modified"] is False
