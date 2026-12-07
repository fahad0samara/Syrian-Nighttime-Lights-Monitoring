from pathlib import Path

import pytest

from scripts import query_nasa_catalog as catalog


def test_main_blocks_before_cmr_request_when_inventory_exists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    json_path = tmp_path / "data" / "processed" / "acquisition_inventory_2023.json"
    csv_path = tmp_path / "data" / "processed" / "acquisition_inventory_2023.csv"
    json_path.parent.mkdir(parents=True)
    json_bytes = b"existing inventory json\x00"
    csv_bytes = b"existing inventory csv\xff"
    json_path.write_bytes(json_bytes)
    csv_path.write_bytes(csv_bytes)

    def fail_if_called():
        pytest.fail("CMR request must not start when fixed outputs already exist")

    monkeypatch.setattr(catalog, "query_catalog", fail_if_called)
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        catalog.main()
    assert json_path.read_bytes() == json_bytes
    assert csv_path.read_bytes() == csv_bytes


def test_save_inventory_preflights_both_outputs_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    json_path = tmp_path / "data" / "processed" / "acquisition_inventory_2023.json"
    csv_path = tmp_path / "data" / "processed" / "acquisition_inventory_2023.csv"
    json_path.parent.mkdir(parents=True)
    sentinel = b"preserve existing json inventory\x00"
    json_path.write_bytes(sentinel)

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        catalog.save_inventory([])

    assert json_path.read_bytes() == sentinel
    assert not csv_path.exists()
