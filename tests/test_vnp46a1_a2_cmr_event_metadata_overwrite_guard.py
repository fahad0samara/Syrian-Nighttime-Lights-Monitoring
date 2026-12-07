from pathlib import Path

import pytest

from scripts import audit_vnp46a1_a2_cmr_event_metadata_v3 as audit


def test_existing_report_blocks_before_input_or_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "existing.json"
    sentinel = b"preserve prior CMR evidence\x00\xff"
    output.write_bytes(sentinel)
    monkeypatch.setattr(audit, "OUT", output)
    monkeypatch.setattr(audit, "INPUTS", tmp_path / "missing_inputpointer.csv")

    def fail_if_called(*args, **kwargs):
        pytest.fail("CMR network query must not start when output exists")

    monkeypatch.setattr(audit, "query_umm", fail_if_called)
    with pytest.raises(SystemExit, match="Refusing to overwrite existing evidence"):
        audit.main()

    assert output.read_bytes() == sentinel
