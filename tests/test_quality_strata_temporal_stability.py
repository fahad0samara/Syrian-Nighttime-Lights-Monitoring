import json
from pathlib import Path

import pandas as pd

from scripts.audit_quality_strata_temporal_stability import audit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/readiness/project_closure_2026_11"


def test_quality_strata_audit_partitions_and_reports_29_months(tmp_path: Path):
    result = audit(output_dir=tmp_path)
    assert result["rows"] == 406
    assert result["months"] == 29
    assert result["governorates"] == 14
    assert result["structural_checks"] == 3654
    assert result["structural_failures"] == 0


def test_snow_free_qa0_is_dominant_but_snow_covered_qa0_is_sparse():
    result = json.loads(
        (OUT / "quality_strata_temporal_stability.json").read_text(encoding="utf-8")
    )
    lo, median, hi = result["snow_free_national_qa0_share_min_median_max_pct"]
    assert lo > 99.5 and median > 99.9 and hi <= 100
    assert result["snow_covered_national_qa0_months_below_1pct"] == 26
    national = pd.read_csv(OUT / "quality_strata_national_monthly.csv")
    assert len(national) == 58
    assert national[national.layer == "snow_free"].qa0_share_pct.min() > 99.5
