import json
from pathlib import Path

import pandas as pd

from scripts.audit_radiance_tail_influence import run_audit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/readiness/project_closure_2026_11"


def test_radiance_tail_and_pip_integrity_audit_passes(tmp_path: Path):
    summary = run_audit(output_dir=tmp_path)
    assert summary["months"] == 29
    assert summary["tail_rows"] == 435
    assert summary["sensitivity_integrity_checks"] == 5827
    assert summary["sensitivity_failures"] == 0
    assert 0 <= summary["national_top_1pct_share_median_pct"] <= 100
    assert 0 <= summary["national_top_0_1pct_share_median_pct"] <= 100


def test_tail_audit_preserves_descriptive_not_classification_interpretation():
    summary = json.loads(
        (OUT / "radiance_tail_influence_audit.json").read_text(encoding="utf-8")
    )
    assert "does not classify sources" in summary["interpretation"]
    data = pd.read_csv(OUT / "radiance_tail_influence_audit.csv")
    assert len(data) == 435
    assert data[data.adm1_pcode == "SYRIA"].shape[0] == 29
    assert data[data.adm1_pcode != "SYRIA"].shape[0] == 406
    assert data.top_1pct_radiance_sum_share_pct.between(0, 100).all()


def test_radiance_tail_staged_writer_discards_csv_when_json_write_fails(
    tmp_path, monkeypatch
):
    from scripts.audit_radiance_tail_influence import write_outputs
    import pytest

    rows = [{"month": "2024_01", "adm1_pcode": "SYRIA", "valid_radiance_pixels": 10}]
    original = Path.write_text

    def fail_json(path, data, *args, **kwargs):
        if (
            path.name == "radiance_tail_influence_audit.json"
            and path.parent.name.endswith(".building")
        ):
            raise OSError("simulated JSON write failure")
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_json)
    with pytest.raises(OSError, match="simulated JSON write failure"):
        write_outputs(tmp_path, rows, {"audit": "radiance_tail"})
    assert not (tmp_path / "radiance_tail_influence_audit.csv").exists()
    assert not (tmp_path / "radiance_tail_influence_audit.json").exists()
