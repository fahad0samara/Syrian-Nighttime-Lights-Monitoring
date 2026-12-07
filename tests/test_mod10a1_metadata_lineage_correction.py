import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def test_mod10a1_hdf_and_sidecar_metadata_are_separately_hashed():
    audit = json.loads(
        (
            BASE / "mod10a1_daily_snow_independent_product_screen_2024_02_13_v2.json"
        ).read_text(encoding="utf-8")
    )
    assert audit["reconciliation"]["hdf_granule_hashes_verified"] == 2
    assert audit["reconciliation"]["sidecar_json_hashes_recorded"] == 2
    assert audit["reconciliation"]["sidecar_download_sha256_matches_hdf"] == 2
    for granule in audit["input_granules"]:
        assert "metadata_size_bytes" not in granule
        assert "metadata_sha256" not in granule
        hdf = ROOT / granule["file"]
        sidecar = ROOT / granule["sidecar_metadata_file"]
        assert hdf.stat().st_size == granule["granule_size_bytes"]
        assert hashlib.sha256(hdf.read_bytes()).hexdigest() == granule["granule_sha256"]
        assert sidecar.stat().st_size == granule["sidecar_metadata_size_bytes"]
        assert (
            hashlib.sha256(sidecar.read_bytes()).hexdigest()
            == granule["sidecar_metadata_sha256"]
        )
        metadata = json.loads(sidecar.read_text(encoding="utf-8-sig"))
        assert metadata["downloaded_size_bytes"] == granule["granule_size_bytes"]
        assert metadata["sha256"] == granule["granule_sha256"]
        assert granule["sidecar_download_sha256_matches_granule"] is True
    assert audit["reconciliation"]["governorate_output_isolated_rerun"].startswith(
        "PASS"
    )
