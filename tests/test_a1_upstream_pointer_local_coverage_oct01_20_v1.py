from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data/raw/new_study_2026").is_dir()
    or not (Path(__file__).resolve().parents[1] / "outputs/new_study_2026").is_dir(),
    reason="Private October 2026 evidence is excluded from public source clones.",
)


ROOT = Path(__file__).resolve().parents[1]


def test_pointer_coverage_outputs_are_present_and_disclose_partial_scope():
    out = ROOT / "outputs/new_study_2026"
    for name in (
        "A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.csv",
        "A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.json",
        "A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.md",
    ):
        assert (out / name).is_file()
    text = (out / "A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.md").read_text(
        encoding="utf-8"
    )
    assert "not complete coverage" in text
    assert "do not replace" in text
