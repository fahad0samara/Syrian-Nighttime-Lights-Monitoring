import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate_boundaries.py"


def load_module():
    spec = importlib.util.spec_from_file_location(
        "validate_boundaries_guard_test", SCRIPT
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("existing_output", ["gpkg", "manifest"])
def test_boundary_validation_refuses_existing_outputs_before_source_reads(
    tmp_path, monkeypatch, existing_output
):
    module = load_module()
    gpkg = tmp_path / "syria_adm.gpkg"
    manifest = tmp_path / "boundary_manifest.json"
    monkeypatch.setattr(module, "OUT_GPKG", str(gpkg))
    monkeypatch.setattr(module, "MANIFEST_PATH", str(manifest))
    sentinel = b"preserve existing boundary evidence\x00"
    target = gpkg if existing_output == "gpkg" else manifest
    target.write_bytes(sentinel)

    def fail_if_called(*args, **kwargs):
        pytest.fail("boundary source reads started before output collision preflight")

    monkeypatch.setattr(module.gpd, "read_file", fail_if_called)
    with pytest.raises(
        FileExistsError, match="Refusing to overwrite existing boundary evidence"
    ):
        module.validate_boundaries()

    assert target.read_bytes() == sentinel
    assert not (manifest if existing_output == "gpkg" else gpkg).exists()
