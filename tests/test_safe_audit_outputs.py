from pathlib import Path

import pytest

from scripts.safe_audit_outputs import ensure_outputs_absent


def test_allows_absent_output_paths_without_creating_them(tmp_path: Path) -> None:
    first = tmp_path / "audit.csv"
    second = tmp_path / "audit.json"

    ensure_outputs_absent([first, second])

    assert not first.exists()
    assert not second.exists()


def test_refuses_to_overwrite_existing_output_before_any_write(tmp_path: Path) -> None:
    existing = tmp_path / "audit.csv"
    existing.write_text("preserve-me", encoding="utf-8")
    missing = tmp_path / "audit.json"

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        ensure_outputs_absent([existing, missing])

    assert existing.read_text(encoding="utf-8") == "preserve-me"
    assert not missing.exists()


def test_rejects_duplicate_output_declarations(tmp_path: Path) -> None:
    output = tmp_path / "audit.csv"

    with pytest.raises(ValueError, match="Duplicate audit output paths"):
        ensure_outputs_absent([output, output])
