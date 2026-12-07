import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07"
)


def test_pge556_local_build_suffix_disposition():
    report = json.loads(
        (EVIDENCE / "pge556_build_suffix_local_evidence.json").read_text(
            encoding="utf-8"
        )
    )
    with (EVIDENCE / "pge556_local_file_metadata.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert report["status"] == "PASS_LOCAL_METADATA_INVENTORY_BUILD_SUFFIX_UNRESOLVED"
    assert report["local_files"] == 58 == len(rows)
    assert report["unique_acquisition_months"] == 29
    assert report["all_produced_on_or_after_pcr_effective_date"] is True
    assert report["file_metadata_exposes_build_suffix"] is False
    assert report["build_suffix_counts"] == {"2.0.5-0": None, "2.0.5-1": None}
    assert {row["pge_version"] for row in rows} == {"2.0.5"}
    assert all(row["post_pcr_effective_date"] == "True" for row in rows)
    assert report["preservation"]["production_outputs_modified"] is False
    assert report["preservation"]["correction_applied"] is False
