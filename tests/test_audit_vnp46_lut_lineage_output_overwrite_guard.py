from pathlib import Path

import pytest

from scripts import audit_vnp46_lut_lineage_2024 as audit


@pytest.mark.parametrize("suffix", ["json", "csv"])
def test_existing_lut_lineage_output_blocks_before_hdf5_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, suffix: str
) -> None:
    output_dir = tmp_path / "closure"
    output_dir.mkdir()
    json_path = output_dir / "vnp46_l1b_lut_lineage_sample_audit_2026_12_05.json"
    csv_path = output_dir / "vnp46_l1b_lut_lineage_sample_audit_2026_12_05.csv"
    target = json_path if suffix == "json" else csv_path
    sentinel = b"preserve prior LUT lineage evidence\x00\xff"
    target.write_bytes(sentinel)
    monkeypatch.setattr(audit, "OUT_DIR", output_dir)

    def fail_if_called(*args, **kwargs):
        pytest.fail("HDF5 source must not be read when an output already exists")

    monkeypatch.setattr(audit, "read_hdf5_attrs", fail_if_called)
    with pytest.raises(
        FileExistsError, match="Refusing to overwrite existing LUT lineage evidence"
    ):
        audit.main()

    assert target.read_bytes() == sentinel
