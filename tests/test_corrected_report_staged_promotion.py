from pathlib import Path

import pytest

from scripts import build_2025_04_4do7_corrected_reports as builder


def test_failed_build_never_exposes_partial_final_directory(tmp_path, monkeypatch):
    final = tmp_path / "corrected_reports"
    monkeypatch.setattr(builder, "OUT", final)

    def fail_after_partial_write(staging: Path) -> None:
        (staging / "partial.md").write_text("partial", encoding="utf-8")
        raise RuntimeError("simulated build failure")

    monkeypatch.setattr(builder, "_build_into", fail_after_partial_write)

    with pytest.raises(RuntimeError, match="simulated build failure"):
        builder.main()

    assert not final.exists()
    assert not final.with_name(final.name + ".building").exists()


def test_successful_build_promotes_complete_staging_directory(tmp_path, monkeypatch):
    final = tmp_path / "corrected_reports"
    monkeypatch.setattr(builder, "OUT", final)

    def complete_build(staging: Path) -> None:
        (staging / "report.md").write_text("complete", encoding="utf-8")
        (staging / "manifest.json").write_text("{}", encoding="utf-8")

    monkeypatch.setattr(builder, "_build_into", complete_build)
    builder.main()

    assert sorted(p.name for p in final.iterdir()) == ["manifest.json", "report.md"]
    assert (final / "report.md").read_text(encoding="utf-8") == "complete"
    assert not final.with_name(final.name + ".building").exists()


def test_existing_final_directory_is_preserved_before_staging(tmp_path, monkeypatch):
    final = tmp_path / "corrected_reports"
    final.mkdir()
    sentinel = final / "keep.txt"
    sentinel.write_text("preserve", encoding="utf-8")
    monkeypatch.setattr(builder, "OUT", final)

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        builder.main()

    assert sentinel.read_text(encoding="utf-8") == "preserve"
    assert not final.with_name(final.name + ".building").exists()
