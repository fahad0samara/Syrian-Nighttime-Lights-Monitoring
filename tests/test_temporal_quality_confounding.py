import json
from pathlib import Path

import pandas as pd

from scripts.audit_temporal_quality_confounding import audit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/readiness/project_closure_2026_11"


def test_temporal_quality_audit_uses_complete_expected_panels(tmp_path: Path):
    result = audit(output_dir=tmp_path)
    assert result["national_months"] == 29
    assert result["national_rows"] == 29
    assert result["governorate_month_rows"] == 406
    assert result["governorates"] == 14
    assert result["national_paired_change_observations"] == 28
    assert result["governorate_paired_change_observations"] == 392


def test_quality_changes_are_compared_as_percentage_points():
    national = pd.read_csv(OUT / "temporal_quality_national_comparison.csv")
    assert "qa1_share_pct_mom_delta" in national.columns
    assert "valid_coverage_pct_mom_delta" in national.columns
    assert len(national) == 29
    result = json.loads(
        (OUT / "temporal_quality_confounding.json").read_text(encoding="utf-8")
    )
    assert "not causal" in result["interpretation"]
    assert result["dust_aerosol_status"].startswith("Not tested")
    sensitivity = result["governorate_qa1_correlation_sensitivity"]
    assert sensitivity["all_governorate_month_changes"]["n"] == 392
    assert sensitivity["excluding_january_2024"]["n"] == 378
    assert sensitivity["excluding_hama_lattakia_tartous_all_months"]["n"] < 392
    assert result["highest_governorate_month_qa1_share"]["month"] == "2024_01"


def test_temporal_quality_staged_writer_discards_three_file_set_on_json_failure(
    tmp_path, monkeypatch
):
    from scripts.audit_temporal_quality_confounding import write_outputs
    import pytest

    national = pd.DataFrame([{"month": "2024_01", "mean_radiance": 1.0}])
    governorates = pd.DataFrame(
        [{"month": "2024_01", "adm1_pcode": "SY01", "mean_radiance": 1.0}]
    )
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if (
            path.name == "temporal_quality_confounding.json"
            and path.parent.name.endswith(".building")
        ):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        write_outputs(tmp_path, national, governorates, {"audit": "temporal_quality"})
    assert not (tmp_path / "temporal_quality_national_comparison.csv").exists()
    assert not (tmp_path / "temporal_quality_governorate_comparison.csv").exists()
    assert not (tmp_path / "temporal_quality_confounding.json").exists()
