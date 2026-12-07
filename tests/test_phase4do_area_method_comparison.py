import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/readiness/project_closure_2026_11"


def test_utm37n_area_method_comparison_is_bounded_and_explicit():
    summary = json.loads(
        (BASE / "phase4do_area_method_comparison_2026_12_03.json").read_text(
            encoding="utf-8"
        )
    )
    rows = pd.read_csv(BASE / "phase4do_area_method_comparison_2026_12_03.csv")
    assert summary["feature_count"] == 14
    assert len(rows) == 14
    assert rows["adm1_pcode"].is_unique
    assert (
        summary["existing_method"]
        == "EPSG:32637 UTM zone 37N projected planar geometry area"
    )
    assert summary["governorate_relative_difference_pct_min"] > -0.08
    assert summary["governorate_relative_difference_pct_max"] < 0.15
    assert abs(summary["national_aggregate_relative_difference_pct"]) < 0.03
    assert "No project-approved area-error tolerance" in summary["interpretation"]
