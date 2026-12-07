import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "acquire_noaa20_vj146a3_2025_05_pilot.py"


def load_module():
    spec = importlib.util.spec_from_file_location("noaa20_pilot_guard_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_noaa20_preflight_allows_only_empty_output_directory(tmp_path):
    module = load_module()
    output = tmp_path / "out"
    output.mkdir()
    manifest = tmp_path / "manifest.json"

    module.preflight_outputs(output, manifest, ["tile_a.h5", "tile_b.h5"])


def test_noaa20_preflight_rejects_any_existing_output_entry(tmp_path):
    module = load_module()
    output = tmp_path / "out"
    output.mkdir()
    evidence = output / "old_execution.log"
    evidence.write_text("preserve me", encoding="utf-8")

    with pytest.raises(RuntimeError, match="non-empty"):
        module.preflight_outputs(output, tmp_path / "manifest.json", ["tile_a.h5"])

    assert evidence.read_text(encoding="utf-8") == "preserve me"


def test_noaa20_preflight_rejects_existing_manifest_before_output_creation(tmp_path):
    module = load_module()
    output = tmp_path / "out"
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"existing": true}', encoding="utf-8")

    with pytest.raises(RuntimeError, match="manifest"):
        module.preflight_outputs(output, manifest, ["tile_a.h5"])

    assert not output.exists()
    assert manifest.read_text(encoding="utf-8") == '{"existing": true}'


def test_noaa20_preflight_rejects_partial_or_named_output_files(tmp_path):
    module = load_module()
    output = tmp_path / "out"
    output.mkdir()
    partial = output / "tile_a.h5.part"
    partial.write_bytes(b"partial evidence")

    with pytest.raises(RuntimeError, match="non-empty"):
        module.preflight_outputs(output, tmp_path / "manifest.json", ["tile_a.h5"])

    assert partial.read_bytes() == b"partial evidence"


def test_noaa20_promotion_refuses_existing_final_destination(tmp_path):
    module = load_module()
    part = tmp_path / "tile.h5.part"
    dest = tmp_path / "tile.h5"
    part.write_bytes(b"complete staged tile")
    dest.write_bytes(b"preserve existing final")

    with pytest.raises(RuntimeError, match="overwrite"):
        module.promote_no_overwrite(part, dest)

    assert part.read_bytes() == b"complete staged tile"
    assert dest.read_bytes() == b"preserve existing final"


def test_noaa20_promotion_creates_final_name_without_replacing(tmp_path):
    module = load_module()
    part = tmp_path / "tile.h5.part"
    dest = tmp_path / "tile.h5"
    part.write_bytes(b"complete staged tile")

    module.promote_no_overwrite(part, dest)

    assert dest.read_bytes() == b"complete staged tile"
    assert not part.exists()


def test_noaa20_manifest_writer_refuses_existing_manifest(tmp_path):
    module = load_module()
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"existing": true}', encoding="utf-8")

    with pytest.raises(RuntimeError, match="overwrite"):
        module.write_manifest_exclusive(manifest, {"new": True})

    assert manifest.read_text(encoding="utf-8") == '{"existing": true}'


def test_noaa20_manifest_writer_creates_new_manifest_exclusively(tmp_path):
    module = load_module()
    manifest = tmp_path / "manifest.json"
    payload = {"product": "VJ146A3", "files": [{"filename": "tile.h5"}]}

    module.write_manifest_exclusive(manifest, payload)

    assert json.loads(manifest.read_text(encoding="utf-8")) == payload
