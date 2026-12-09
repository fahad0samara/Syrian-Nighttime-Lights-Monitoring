import hashlib
import json
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data/raw/new_study_2026").is_dir()
    or not (Path(__file__).resolve().parents[1] / "outputs/new_study_2026").is_dir(),
    reason="Private October 2026 evidence is excluded from public source clones.",
)


ROOT = Path(__file__).resolve().parents[1]
OUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/exact_syria_platform_bias_decomposition_2026_12_07"
)


def test_exact_syria_platform_bias_decomposition_integrity():
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    assert (
        summary["status"]
        == "PASS_EXACT_ADM1_DESCRIPTIVE_DECOMPOSITION_CAUSAL_ATTRIBUTION_OPEN"
    )
    assert summary["scope"]["months"] == 29
    assert summary["scope"]["tile_month_records"] == 58
    assert summary["scope"]["syria_pixel_month_positions"] == 31_038_816
    assert summary["scope"]["valid_pairs"] == 31_037_777
    assert summary["scope"]["strict_qa0_common_lwm_pairs"] == 30_719_216
    assert abs(summary["overall"]["strict"]["bias"] - (-0.07528546098642488)) < 1e-12
    assert summary["monthly_summary"]["strict_positive_bias_months"] == 3
    assert summary["monthly_summary"]["strict_negative_bias_months"] == 26
    assert summary["preservation"] == {
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
        "radiance_values_corrected": False,
        "pixels_removed": False,
        "mask_changed": False,
    }
    for name, info in summary["outputs"].items():
        path = OUT / name
        assert path.is_file()
        assert path.stat().st_size == info["size_bytes"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == info["sha256"]
    classes = {row["lwm_class"]: row for row in summary["class_decomposition"]}
    assert classes[5]["class_name"] == "Coastal"
    assert classes[1]["bias"] < classes[0]["bias"]
