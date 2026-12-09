import csv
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
BASE = ROOT / "data/raw/new_study_2026/upstream_cloudmask_inputs"
OUTPUTS = ROOT / "outputs/new_study_2026"


def test_mod_geolocation_integrity_register_passes_all_17_files():
    report = json.loads(
        (OUTPUTS / "A1_UPSTREAM_GEOLOCATION_VERIFICATION_OCT17_20_V1.json").read_text(
            encoding="utf-8"
        )
    )
    summary = report["summary"]
    assert summary["status"] == "PASS"
    assert summary["expected_geolocation_files"] == 17
    assert summary["verified_geolocation_files"] == 17
    assert summary["total_bytes"] == 937_584_313
    assert summary["products"] == {"VJ103MOD": 8, "VNP03MOD": 9}
    assert set(summary["platforms"]) == {"JPSS-1", "Suomi-NPP"}
    assert summary["pge_versions"] == ["3.0.34"]
    assert summary["processing_versions"] == ["v3.0.0"]
    assert summary["partial_files"] == []
    assert summary["errors"] == []
    assert all(
        item["sha256_matches_manifest"]
        and item["size_matches_manifest"]
        and item["hdf5_open_ok"]
        and item["all_required_shapes_equal"]
        and item["dnb_mod_filename_pair_matches"]
        for item in report["files"]
    )


def test_upstream_vcm_files_are_explicitly_license_gated_not_missing():
    manifest = json.loads(
        (BASE / "A1_CLOUDMASK_MOD_GEO_ACQUISITION_MANIFEST_OCT17_20.json").read_text(
            encoding="utf-8"
        )
    )
    vcm = [row for row in manifest["files"] if row["role"] == "vcm"]
    assert len(vcm) == 17
    assert all(row["status"] == "LICENSE_REQUIRED" for row in vcm)
    assert sum(row["product"] == "VJ135_L2" for row in vcm) == 8
    assert sum(row["product"] == "VNP35_L2" for row in vcm) == 9
    assert manifest["status"] == "PARTIALLY_COMPLETE_LICENSE_REQUIRED"
    assert manifest["license_required_files"] == [row["file"] for row in vcm]
    assert manifest["partial_files"] == []
    assert manifest["pending_files"] == 17
    assert manifest["verified_files"] == 17
    assert manifest["verified_bytes"] == 937_584_313
    assert manifest["pending_bytes"] == 73_208_693


def test_a1_output_mask_screen_is_complete_but_not_upstream_vcm_proof():
    report = json.loads(
        (OUTPUTS / "A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.json").read_text(
            encoding="utf-8"
        )
    )
    assert report["status"] == "DESCRIPTIVE_A1_OUTPUT_MASK_SCREEN"
    assert report["rows_input"] == report["rows_enriched"] == 452
    assert report["valid_qf_rows"] == 452
    assert report["fill_or_missing_qf_rows"] == 0
    assert report["cloud_confidence_error_summary"]["0"]["n"] == 435
    assert report["cloud_confidence_error_summary"]["1"]["n"] == 3
    assert report["cloud_confidence_error_summary"]["3"]["n"] == 14
    assert report["cloud_quality_error_summary"]["2"]["n"] == 346
    assert report["cloud_quality_error_summary"]["3"]["n"] == 106
    assert report["snow_ice_detected_count"] == 1
    assert report["shadow_detected_count"] == 0
    assert report["cirrus_detected_count"] == 8
    assert "not the original VCM pixel mask" in report["interpretation_limit"]


def test_largest_tail_residual_occurs_in_confident_clear_a1_output_mask_cell():
    path = OUTPUTS / "A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.csv"
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    row = max(rows, key=lambda item: abs(float(item["v7_nearest_abs_error_nw"])))
    assert abs(float(row["v7_nearest_abs_error_nw"])) == 303.744527751247
    assert row["cloud_confidence"] == "0"
    assert row["cloud_mask_quality"] == "2"
    assert row["a1_qf_valid"] == "True"


def test_authoritative_manifest_pointer_and_closure_status_are_consistent():
    closure = ROOT / "data/readiness/project_closure_2026_11"
    status = json.loads((closure / "closure_status.json").read_text(encoding="utf-8"))
    pointer = status["closure_artifact_manifest"]
    validation_pointer = status["validation"]["closure_artifact_manifest"]
    manifest_path = ROOT / pointer["path"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sidecar = (
        Path(str(manifest_path) + ".sha256").read_text(encoding="ascii").split()[0]
    )
    manifest_sha256 = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    assert pointer == validation_pointer
    assert pointer["version"] == manifest["version"]
    assert pointer["entries"] == pointer["verified_count"] == manifest["entries"]
    assert manifest["entries"] == manifest["file_count"] == len(manifest["files"])
    assert pointer["sha256"] == sidecar == manifest_sha256
    paths = [item["path"] for item in manifest["files"]]
    assert len(paths) == len(set(paths))
    assert "data/readiness/project_closure_2026_11/closure_status.json" not in paths
    assert (
        "data/readiness/project_closure_2026_11/closure_integration_update_2026_12_09_v1.md"
        in paths
    )
    assert "scripts/finalize_closure_integration_v456_20261209.py" in paths
    assert all((ROOT / item["path"]).is_file() for item in manifest["files"])
    assert status["release_status"] == "PARTIALLY_COMPLETE"
