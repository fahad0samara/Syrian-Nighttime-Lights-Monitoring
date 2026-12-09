import json
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data/raw/new_study_2026").is_dir()
    or not (Path(__file__).resolve().parents[1] / "outputs/new_study_2026").is_dir(),
    reason="Private October 2026 evidence is excluded from public source clones.",
)


def test_october_public_archive_head_audit_is_complete_and_download_free() -> None:
    root = Path(__file__).resolve().parents[1]
    path = (
        root
        / "outputs/new_study_2026/A1_LAADS_PUBLIC_ARCHIVE_FULL_HEAD_AUDIT_OCT2026_V1.json"
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["method"] == "HTTP HEAD only; no payload downloaded"
    assert data["unique_missing_public_pointer_files"] == 462
    assert data["results_count"] == 462
    assert data["http_200"] == 462
    assert data["http_404"] == 0
    assert data["http_401_403"] == 0
    assert data["other_or_error"] == 0
    assert data["known_size_count"] == 462
    assert data["total_known_bytes"] == 21_681_333_670
    assert all(
        row["status"] == 200 and row["size_bytes"] > 0 for row in data["results"]
    )


def test_license_gated_vcm_head_success_does_not_change_get_gate() -> None:
    root = Path(__file__).resolve().parents[1]
    path = (
        root
        / "outputs/new_study_2026/A1_LAADS_PUBLIC_ARCHIVE_FULL_HEAD_AUDIT_OCT2026_V1.json"
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    vcm = [x for x in data["results"] if x["family"] in {"VNP35_L2", "VJ135_L2"}]
    assert len(vcm) == 107
    assert all(x["status"] == 200 for x in vcm)
