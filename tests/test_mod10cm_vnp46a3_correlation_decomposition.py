import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "mod10cm_vnp46a3_correlation_decomposition_2026_12_03.json"
)


def test_mod10cm_vnp46a3_correlation_decomposition():
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert audit["joined_rows"] == 406
    stats = audit["statistical_decomposition"]
    assert abs(stats["pooled_spearman"] - 0.27825905151040603) < 1e-12
    assert (
        abs(
            stats["rank_correlation_after_removing_month_effect"]
            - (-0.0035063134909186656)
        )
        < 1e-10
    )
    assert (
        abs(
            stats["rank_correlation_after_removing_both_governorate_and_month_effects"]
            - (-0.15539769802392484)
        )
        < 1e-10
    )
    assert (
        audit["signal_and_zero_rates"]["share_rows_with_qa2_gapfill_over_90pct"] > 0.90
    )
    assert audit["signal_and_zero_rates"]["mod10cm_zero_share"] > 0.50
    assert audit["safeguards"]["production_outputs_modified"] is False
