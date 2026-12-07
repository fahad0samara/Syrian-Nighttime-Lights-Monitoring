from pathlib import Path

import pytest

from scripts import final_read_only_audit_2023 as audit_module


def test_existing_audit_output_blocks_before_any_source_or_disk_access(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    target = tmp_path / "data" / "processed" / "final_read_only_audit_2023.json"
    target.parent.mkdir(parents=True)
    sentinel = b"preserve prior audit evidence\x00\xff"
    target.write_bytes(sentinel)

    def fail_if_called() -> float:
        pytest.fail("disk/source inspection must not start when output already exists")

    monkeypatch.setattr(audit_module, "get_disk_free_mb", fail_if_called)

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        audit_module.audit_all()

    assert target.read_bytes() == sentinel
