import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"
SOP = ROOT / "docs" / "release_candidate_2026_11" / "REPRODUCIBILITY.md"


def test_reproducibility_sop_matches_authoritative_closure_checkpoint():
    missing = [
        str(path.relative_to(ROOT))
        for path in (BASE / "closure_status.json",)
        if not path.is_file()
    ]
    if missing:
        pytest.skip("private/local evidence is not published: " + ", ".join(missing))
    status = json.loads((BASE / "closure_status.json").read_text(encoding="utf-8"))
    text = SOP.read_text(encoding="utf-8")
    current = text.split("## Current authoritative reproducibility checkpoint", 1)[
        1
    ].split("\n## 2. Environment", 1)[0]
    suite = status["validation"]["latest_full_suite"]
    manifest = Path(status["closure_artifact_manifest"]["path"]).name
    assert status["release_status"] == "PARTIALLY_COMPLETE"
    assert f"{suite['passed']} passed, 0 failed, 0 errors" in current
    assert isinstance(suite.get("duration_seconds"), (int, float))
    assert suite["duration_seconds"] > 0
    assert (
        "Runtime in seconds is recorded in closure_status.json under validation.latest_full_suite.duration_seconds"
        in current
    )
    assert manifest in current
    assert "No ministry approval or endorsement is claimed" in current
    assert "360 Python files" in current
    assert "12 installed third-party roots" in current
    assert "no unresolved third-party import root was identified" in current
    assert (
        "clean-environment installation and end-to-end processing rerun have **not** been demonstrated"
        in current
    )
    assert "OPEN_NOT_CONFIRMED" in current
    assert "OPEN_NOT_INDEPENDENTLY_VALIDATED" in current
    assert "OPEN_NO_OVERLAP_DATA" in current


def test_documented_script_paths_exist_without_executing_them():
    text = SOP.read_text(encoding="utf-8")
    commands = re.findall(r"(?m)^\s*(?:python|pytest)\s+([^\s`]+)", text)
    script_paths = [
        token.replace("\\", "/")
        for token in commands
        if token.replace("\\", "/").startswith(("scripts/", "tests/"))
    ]
    assert len(script_paths) == 43
    assert all((ROOT / token).is_file() for token in script_paths)


def test_sop_keeps_historical_commands_outside_execution_authorization():
    text = SOP.read_text(encoding="utf-8")
    assert "historical and is **not** a single executable recipe" in text
    assert "Do not execute those commands against the live workspace" in text
    assert (
        "No downloads, credential use, license acceptance, acquisition, or production processing are authorized"
        in text
    )
