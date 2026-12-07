import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from closure_status_io import write_json_with_exclusive_backup  # noqa: E402


def test_status_update_creates_exact_exclusive_backup_and_atomically_writes_json(
    tmp_path,
):
    status = tmp_path / "closure_status.json"
    backup = tmp_path / "closure_status.pre_update.bak"
    original = b'{"release_status":"PARTIALLY_COMPLETE"}\\n'
    status.write_bytes(original)

    write_json_with_exclusive_backup(
        status, {"release_status": "PARTIALLY_COMPLETE", "validation": {}}, backup
    )

    assert backup.read_bytes() == original
    assert json.loads(status.read_text(encoding="utf-8")) == {
        "release_status": "PARTIALLY_COMPLETE",
        "validation": {},
    }
    assert not list(tmp_path.glob("closure_status.json.*.tmp"))


def test_existing_backup_blocks_update_without_changing_either_file(tmp_path):
    status = tmp_path / "closure_status.json"
    backup = tmp_path / "closure_status.pre_update.bak"
    status.write_bytes(b"original-status")
    backup.write_bytes(b"pre-existing-backup")

    with pytest.raises(FileExistsError):
        write_json_with_exclusive_backup(status, {"new": True}, backup)

    assert status.read_bytes() == b"original-status"
    assert backup.read_bytes() == b"pre-existing-backup"


def test_failed_atomic_promotion_preserves_original_status_and_backup(
    tmp_path, monkeypatch
):
    import closure_status_io

    status = tmp_path / "closure_status.json"
    backup = tmp_path / "closure_status.pre_update.bak"
    original = b'{"release_status":"PARTIALLY_COMPLETE"}'
    status.write_bytes(original)

    def fail_replace(source, destination):
        raise OSError("simulated promotion failure")

    monkeypatch.setattr(closure_status_io.os, "replace", fail_replace)
    with pytest.raises(OSError, match="simulated promotion failure"):
        write_json_with_exclusive_backup(status, {"new": True}, backup)

    assert status.read_bytes() == original
    assert backup.read_bytes() == original
    assert not list(tmp_path.glob("closure_status.json.*.tmp"))


def test_serialization_failure_does_not_create_backup_or_touch_status(tmp_path):
    status = tmp_path / "closure_status.json"
    backup = tmp_path / "closure_status.pre_update.bak"
    original = b"original-status"
    status.write_bytes(original)

    with pytest.raises(TypeError):
        write_json_with_exclusive_backup(status, {"bad": object()}, backup)

    assert status.read_bytes() == original
    assert not backup.exists()
