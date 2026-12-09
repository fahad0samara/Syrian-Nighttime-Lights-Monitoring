from __future__ import annotations

import importlib.util
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data/raw/new_study_2026").is_dir()
    or not (Path(__file__).resolve().parents[1] / "outputs/new_study_2026").is_dir(),
    reason="Private October 2026 evidence is excluded from public source clones.",
)


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "audit_a1_upstream_pointer_references_oct01_20_v2.py"
)
SPEC = importlib.util.spec_from_file_location("a1_pointer_inventory", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_input_pointer_uses_comma_delimiter_and_strips_archive_paths() -> None:
    value = b"/archive/a.nc,/archive/b.nc"
    assert MODULE.split_pointer_names("InputPointer", value) == ["a.nc", "b.nc"]


def test_intermediate_pointer_attributes_use_colon_delimiter() -> None:
    value = b"NPP_PTDN.a.hdf:NPP_PTDN.b.hdf"
    assert MODULE.split_pointer_names("InputPointer_L2G_PNTR", value) == [
        "NPP_PTDN.a.hdf",
        "NPP_PTDN.b.hdf",
    ]


def test_empty_pointer_value_returns_no_names() -> None:
    assert MODULE.split_pointer_names("InputPointer", b"") == []
