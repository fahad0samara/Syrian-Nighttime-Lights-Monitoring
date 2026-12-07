import importlib.util
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts/build_corrected_ims_targeted_crosswalk_2026_12_06.py"
)
SPEC = importlib.util.spec_from_file_location(
    "corrected_ims_targeted_crosswalk", SCRIPT
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_corrected_crosswalk_uses_valid_dates_and_adm1_codes():
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        MODULE.OUTPUT = Path(directory) / "not_created_by_build"
        summary, rows = MODULE.build()
    assert len(rows) == 56
    assert summary["dates"] == ["2024-01-04", "2024-02-10", "2024-05-13", "2025-05-13"]
    assert rows.groupby("ims_valid_date")["adm1_pcode"].nunique().eq(14).all()
    assert (
        rows["filename_date"]
        .map(
            lambda x: (
                MODULE.dt.date.fromisoformat(x) + MODULE.dt.timedelta(days=1)
            ).isoformat()
        )
        .eq(rows["ims_valid_date"])
        .all()
    )
    assert "province_id" not in rows.columns
    assert summary["old_crosswalk_disposition"]["status"].startswith("SUPERSEDED")


def test_corrected_snow_positive_governorates_are_not_misjoined():
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        MODULE.OUTPUT = Path(directory) / "not_created_by_build"
        summary, _ = MODULE.build()
    snow = {
        row["ims_valid_date"]: row["ims_snow_cells"]
        for row in summary["snow_by_valid_date"]
    }
    assert snow == {
        "2024-01-04": 15,
        "2024-02-10": 65,
        "2024-05-13": 0,
        "2025-05-13": 0,
    }
    positive = summary["ims_snow_positive_governorates"]
    assert {
        (x["ims_valid_date"], x["governorate"], x["ims_snow_pixels"]) for x in positive
    } == {
        ("2024-01-04", "Rural Damascus", 15),
        ("2024-02-10", "Rural Damascus", 61),
        ("2024-02-10", "Homs", 1),
        ("2024-02-10", "Quneitra", 3),
    }


def test_existing_output_directory_blocks_before_source_read(monkeypatch, tmp_path):
    monkeypatch.setattr(MODULE, "OUTPUT", tmp_path / "existing")
    MODULE.OUTPUT.mkdir()
    monkeypatch.setattr(MODULE, "SOURCE", tmp_path / "missing.csv")
    try:
        MODULE.build()
    except FileExistsError:
        pass
    else:
        raise AssertionError(
            "existing evidence directory must block before source access"
        )
