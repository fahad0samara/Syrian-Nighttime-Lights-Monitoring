import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "preflight_4c_4.py"


def load_module():
    spec = importlib.util.spec_from_file_location("preflight_4c_4_guard_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_preflight_refuses_existing_snapshot_before_any_preflight_work(
    tmp_path, monkeypatch
):
    module = load_module()
    monkeypatch.chdir(tmp_path)
    snapshot = tmp_path / module.SNAPSHOT_PATH
    sentinel = b"existing preflight evidence\x00must remain byte-identical"
    snapshot.write_bytes(sentinel)

    def fail_if_called(*args, **kwargs):
        pytest.fail("disk-space or other preflight work ran before overwrite guard")

    monkeypatch.setattr(module.shutil, "disk_usage", fail_if_called)
    with pytest.raises(
        FileExistsError, match="Refusing to overwrite existing preflight evidence"
    ):
        module.main()

    assert snapshot.read_bytes() == sentinel
