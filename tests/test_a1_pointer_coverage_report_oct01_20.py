import json
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data/raw/new_study_2026").is_dir()
    or not (Path(__file__).resolve().parents[1] / "outputs/new_study_2026").is_dir(),
    reason="Private October 2026 evidence is excluded from public source clones.",
)


ROOT = Path(__file__).resolve().parents[1]
REPORT = (
    ROOT
    / "outputs/new_study_2026/A1_POINTER_COVERAGE_BY_DAY_AND_FAMILY_OCT01_20_V1.json"
)


def test_a1_pointer_coverage_report_has_expected_scope_and_rows():
    payload = json.loads(REPORT.read_text(encoding="utf-8"))
    assert payload["a1_granules"] == 48
    assert payload["reference_rows"] == 1417
    assert len(payload["daily_family_rows"]) == 168
    assert len(payload["global_family_summary"]) == 14


def test_a1_pointer_coverage_report_preserves_partial_local_coverage():
    payload = json.loads(REPORT.read_text(encoding="utf-8"))
    summary = {
        (row["attribute"], row["family"]): row
        for row in payload["global_family_summary"]
    }
    assert summary[("InputPointer", "VNP02DNB")]["unique_local_present"] == 22
    assert summary[("InputPointer", "VJ102DNB")]["unique_local_present"] == 17
    assert summary[("InputPointer", "VNP03DNB")]["unique_local_present"] == 9
    assert summary[("InputPointer", "VJ103DNB")]["unique_local_present"] == 8
    assert summary[("InputPointer", "VNP35_L2")]["unique_local_present"] == 0
    assert summary[("InputPointer", "VJ135_L2")]["unique_local_present"] == 0
