import json
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/readiness/project_closure_2026_11"


def test_all_17_overlapping_months_have_14_governorates():
    d = pd.read_csv(OUT / "national_governorate_aggregation_comparability.csv")
    assert len(d) == 17
    assert d["governorates"].eq(14).all()
    assert d["all_14_valid"].all()
    assert d["month"].iloc[0] == "2024-01"
    assert d["month"].iloc[-1] == "2025-05"


def test_national_mean_reconciles_to_pooled_governorate_sums():
    d = pd.read_csv(OUT / "national_governorate_aggregation_comparability.csv")
    assert d["mean_reconciliation_abs_diff"].max() <= 0.000051


def test_unweighted_governorate_means_are_not_substitutes_for_pooled_mean():
    d = pd.read_csv(OUT / "national_governorate_aggregation_comparability.csv")
    assert d["weighted_minus_unweighted"].abs().max() > 0.1
    s = json.loads(
        (OUT / "national_governorate_aggregation_comparability.json").read_text(
            encoding="utf-8"
        )
    )
    assert "cannot be reconstructed by averaging" in s["quantile_rule"]


def test_audit_scope_and_limitations_are_explicit():
    s = json.loads(
        (OUT / "national_governorate_aggregation_comparability.json").read_text(
            encoding="utf-8"
        )
    )
    assert s["months_compared"] == 17
    assert len(s["limitations"]) >= 4


def _load_aggregation_module():
    import importlib

    return importlib.import_module(
        "scripts.audit_national_governorate_aggregation_comparability"
    )


def test_aggregation_audit_staged_writer_publishes_csv_json_pair(tmp_path):
    module = _load_aggregation_module()
    frame = pd.DataFrame([{"month": "2024-01", "governorates": 14}])
    summary = {"months_compared": 1, "limitations": ["arithmetic only"]}
    assert module.write_outputs(frame, summary, tmp_path) == "PUBLISHED"
    assert (tmp_path / "national_governorate_aggregation_comparability.csv").is_file()
    assert (tmp_path / "national_governorate_aggregation_comparability.json").is_file()


def test_aggregation_audit_staged_writer_rolls_back_on_json_failure(
    tmp_path, monkeypatch
):
    import pytest

    module = _load_aggregation_module()
    frame = pd.DataFrame([{"month": "2024-01", "governorates": 14}])
    summary = {"months_compared": 1, "limitations": ["arithmetic only"]}
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if (
            path.name == "national_governorate_aggregation_comparability.json"
            and path.parent.name.endswith(".building")
        ):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        module.write_outputs(frame, summary, tmp_path)
    assert not list(tmp_path.glob("national_governorate_aggregation_comparability.*"))
