import importlib.util
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts/audit_earthcare_atl_tc_syria_coverage_2026_12_06.py"
)
SPEC = importlib.util.spec_from_file_location("earthcare_atl_tc_syria_coverage", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_stac_sample_date_coverage_against_syria_boundary():
    import json

    raw_path = (
        Path(__file__).resolve().parents[1]
        / "data/readiness/project_closure_2026_11/earthcare_atl_tc_syria_coverage_2026_12_06/earthcare_atl_tc_stac_search_2025_04_05.json"
    )
    raw = json.loads(raw_path.read_text(encoding="utf-8-sig"))
    coverage = MODULE.summarize_features(raw["features"])
    assert len(raw["features"]) == 109
    assert coverage["sample_date_item_count"] == 16
    assert coverage["sample_date_items_intersecting_syria"] == 6
    assert coverage["intersecting_sample_dates"] == [
        "2025-04-07",
        "2025-04-14",
        "2025-04-21",
        "2025-04-28",
        "2025-05-07",
        "2025-05-14",
    ]
    assert coverage["intersecting_daytime_granules"] == 5
    assert coverage["intersecting_nighttime_granules"] == 1


def test_existing_output_directory_blocks_before_stac_request(monkeypatch, tmp_path):
    output = tmp_path / "existing"
    output.mkdir()

    def fail_if_called(*args, **kwargs):
        raise AssertionError("STAC request must not run when output exists")

    try:
        MODULE.run(output_dir=output, get=fail_if_called, head=fail_if_called)
    except FileExistsError:
        pass
    else:
        raise AssertionError(
            "existing evidence directory must block before network access"
        )
