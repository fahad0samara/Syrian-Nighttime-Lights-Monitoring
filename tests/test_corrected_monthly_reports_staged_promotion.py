from pathlib import Path

import pytest

from scripts import build_corrected_monthly_reports as builder


def test_failed_monthly_report_build_cleans_staging_and_keeps_final_absent(
    tmp_path, monkeypatch
):
    final = tmp_path / "corrected_monthly_reports"
    monkeypatch.setattr(builder, "out", final)

    def fail_after_partial_write(staging: Path) -> None:
        (staging / "partial.md").write_text("partial", encoding="utf-8")
        raise RuntimeError("simulated report build failure")

    monkeypatch.setattr(builder, "_build_into", fail_after_partial_write)
    with pytest.raises(RuntimeError, match="simulated report build failure"):
        builder.main()

    assert not final.exists()
    assert not final.with_name(final.name + ".building").exists()


def test_successful_monthly_report_build_promotes_complete_directory(
    tmp_path, monkeypatch
):
    final = tmp_path / "corrected_monthly_reports"
    monkeypatch.setattr(builder, "out", final)

    def complete_build(staging: Path) -> None:
        (staging / "manifest.json").write_text("{}", encoding="utf-8")
        (staging / "report.md").write_text("complete", encoding="utf-8")

    monkeypatch.setattr(builder, "_build_into", complete_build)
    builder.main()

    assert (final / "manifest.json").is_file()
    assert (final / "report.md").read_text(encoding="utf-8") == "complete"
    assert not final.with_name(final.name + ".building").exists()


def test_existing_monthly_report_directory_is_preserved(tmp_path, monkeypatch):
    final = tmp_path / "corrected_monthly_reports"
    final.mkdir()
    sentinel = final / "keep.md"
    sentinel.write_text("preserve", encoding="utf-8")
    monkeypatch.setattr(builder, "out", final)

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        builder.main()

    assert sentinel.read_text(encoding="utf-8") == "preserve"
    assert not final.with_name(final.name + ".building").exists()
