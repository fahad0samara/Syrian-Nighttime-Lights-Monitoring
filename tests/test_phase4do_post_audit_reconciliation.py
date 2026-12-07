import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "2025_04"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_phase4do5_manifest_sources_resolve_to_recheck_evidence():
    manifest = json.loads(
        (BASE / "phase_4do_5" / "manifest.json").read_text(encoding="utf-8-sig")
    )
    for key in (
        "phase4do4/tracking_pixel_reconciliation.csv",
        "phase4do4/phase_4do_4_audit_report.md",
    ):
        name = key.split("/", 1)[1]
        entry = manifest["sources"][key]
        path = BASE / "phase_4do_4_recheck" / name
        assert path.is_file()
        assert path.stat().st_size == entry["bytes"]
        assert sha(path) == entry["sha256"]


def test_phase4do6_script_hash_is_historical_not_current():
    manifest = json.loads(
        (BASE / "phase_4do_6_consumer_audit" / "manifest.json").read_text(
            encoding="utf-8-sig"
        )
    )
    old = manifest["sources"][r"scripts\spatial_pilot_2025_04.py"]["sha256"]
    current = ROOT / "scripts" / "spatial_pilot_2025_04.py"
    assert sha(current) != old
    content = current.read_text(encoding="utf-8-sig")
    assert "Industrial Site" not in content
    assert "Refinery Flare Site" not in content
    assert "High Quality" not in content


def test_phase4do7_corrected_report_bundle_is_hash_verified():
    folder = BASE / "phase_4do_7_corrected_reports"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8-sig"))
    for item in manifest["source_files"]:
        path = ROOT / item["path"]
        assert (
            path.is_file()
            and path.stat().st_size == item["bytes"]
            and sha(path) == item["sha256"]
        )
    for item in manifest["output_files"]:
        path = folder / item["path"]
        assert (
            path.is_file()
            and path.stat().st_size == item["bytes"]
            and sha(path) == item["sha256"]
        )
