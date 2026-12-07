import json
from pathlib import Path

from scripts.audit_national_temporal_metric_consistency import run_audit


ROOT = Path(__file__).resolve().parents[1]


def test_national_temporal_metric_consistency_passes(tmp_path: Path):
    summary = run_audit(output_dir=tmp_path)
    assert summary["national_raw_months"] == 29
    assert summary["temporal_months"] == 29
    assert summary["governorate_temporal_rows_matched"] == 406
    assert summary["checks"] == 2464
    assert summary["passed"] == 2464
    assert summary["failed"] == 0


def test_national_table_coverage_is_not_misrepresented_as_29_months():
    path = (
        ROOT
        / "data/readiness/project_closure_2026_11/national_temporal_metric_consistency_audit.json"
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["coverage"]["national_raw_summary_29_months.csv"]["rows"] == 29
    assert data["coverage"]["national_metrics_harmonized.csv"]["rows"] == 17
    assert data["coverage"]["national_quality_harmonized.csv"]["rows"] == 12
    assert data["coverage"]["national_land_water_harmonized.csv"]["rows"] == 12


def test_temporal_consistency_writer_publishes_csv_json_pair(tmp_path: Path):
    import pandas as pd

    from scripts.audit_national_temporal_metric_consistency import write_outputs

    result = pd.DataFrame([{"scope": "2024_01", "status": "PASS"}])
    summary = {"checks": 1, "passed": 1, "failed": 0}
    assert write_outputs(result, summary, tmp_path) == "PUBLISHED"
    assert (tmp_path / "national_temporal_metric_consistency_audit.csv").is_file()
    assert (tmp_path / "national_temporal_metric_consistency_audit.json").is_file()


def test_temporal_consistency_writer_rolls_back_on_json_failure(
    tmp_path: Path, monkeypatch
):
    import pandas as pd
    import pytest
    from scripts.audit_national_temporal_metric_consistency import write_outputs

    result = pd.DataFrame([{"scope": "2024_01", "status": "PASS"}])
    summary = {"checks": 1, "passed": 1, "failed": 0}
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if (
            path.name == "national_temporal_metric_consistency_audit.json"
            and path.parent.name.endswith(".building")
        ):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        write_outputs(result, summary, tmp_path)
    assert not list(tmp_path.glob("national_temporal_metric_consistency_audit.*"))
