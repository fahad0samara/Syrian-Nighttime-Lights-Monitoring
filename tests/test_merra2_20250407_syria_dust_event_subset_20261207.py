import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT / "data/readiness/project_closure_2026_11/"
    "merra2_20250407_syria_dust_event_subset_20261207"
)


def test_merra2_20250407_dap4_event_subset_and_syria_mask():
    summary = json.loads(
        (EVIDENCE / "merra2_20250407_syria_dust_event_subset_summary.json").read_text(
            encoding="utf-8"
        )
    )
    manifest = json.loads(
        (EVIDENCE / "artifact_manifest.json").read_text(encoding="utf-8")
    )
    with (EVIDENCE / "merra2_20250407_syria_bbox_hourly_3vars.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        subset = list(csv.DictReader(stream))
    with (EVIDENCE / "merra2_20250407_syria_hourly_area_weighted_dust.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        hourly = list(csv.DictReader(stream))

    assert summary["status"] == (
        "PASS_AUTHENTICATED_DAP4_SUBSET; MODEL_REANALYSIS_NOT_GROUND_TRUTH"
    )
    assert summary["granule"].endswith("MERRA2_400.tavg1_2d_aer_Nx.20250407.nc4")
    assert summary["dap4_http_status_by_variable"] == {
        "DUEXTTAU": 200,
        "DUCMASS": 200,
        "DUSMASS": 200,
    }
    assert summary["bbox_grid"]["syria_cell_centres"] == 59
    assert summary["time_axis"]["hourly_samples"] == len(hourly) == 24
    assert summary["time_axis"]["nearest_0645_utc_sample"] == "2025-04-07T06:30:00Z"
    assert summary["time_axis"]["nearest_0645_absolute_offset_minutes"] == 15.0
    assert (
        summary["time_axis"][
            "time_labels_derived_from_collection_hourly_mean_convention"
        ]
        is True
    )
    assert (
        summary["time_axis"]["spatial_coordinates_derived_from_global_grid_indices"]
        is True
    )
    assert len(subset) == 12168
    assert Counter(row["variable"] for row in subset) == {
        "DUEXTTAU": 4056,
        "DUCMASS": 4056,
        "DUSMASS": 4056,
    }
    assert sum(row["inside_syria_adm0"] == "True" for row in subset) == 4248
    nearest = next(row for row in hourly if row["time_utc"] == "2025-04-07T06:30:00Z")
    assert abs(float(nearest["DUEXTTAU_area_weighted_mean"]) - 0.416796) < 1e-5
    assert (
        abs(
            summary["variables"]["DUEXTTAU"]["syria_area_weighted_daily_mean"]
            - 0.399960
        )
        < 1e-5
    )
    assert (
        abs(summary["variables"]["DUEXTTAU"]["syria_daily_max_hourly_mean"] - 0.557537)
        < 1e-5
    )
    assert summary["full_granule_downloaded"] is False
    assert summary["raw_project_data_modified"] is False
    assert summary["production_outputs_modified"] is False
    assert summary["correction_applied"] is False
    assert manifest["file_count"] == 5
    assert manifest["manifest_excludes_itself"] is True
    for name, metadata in manifest["files"].items():
        path = EVIDENCE / name
        assert path.is_file()
        assert path.stat().st_size == metadata["size_bytes"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == metadata["sha256"]
    note = (EVIDENCE / "merra2_event_crosscheck_note.md").read_text(encoding="utf-8")
    assert "model reanalysis" in note.lower()
    assert "not chemical speciation" in note.lower()
