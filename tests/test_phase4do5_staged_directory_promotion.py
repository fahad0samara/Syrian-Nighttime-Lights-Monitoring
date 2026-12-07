from pathlib import Path

import pytest

from scripts import build_2025_04_4do5_errata as builder


def test_phase4do5_publishes_only_complete_staged_directory(tmp_path, monkeypatch):
    final = tmp_path / "phase_4do_5"
    monkeypatch.setattr(builder, "OUTPUT_DIR", str(final))

    def build(stage_dir):
        stage = Path(stage_dir)
        (stage / "report.md").write_text("complete", encoding="utf-8")
        (stage / "manifest.json").write_text('{"complete": true}', encoding="utf-8")

    monkeypatch.setattr(builder, "_build_into", build)
    builder.main()

    assert (final / "report.md").read_text(encoding="utf-8") == "complete"
    assert (final / "manifest.json").read_text(encoding="utf-8") == '{"complete": true}'
    assert not Path(str(final) + ".building").exists()


def test_phase4do5_failure_removes_staging_and_keeps_final_absent(
    tmp_path, monkeypatch
):
    final = tmp_path / "phase_4do_5"
    staging = Path(str(final) + ".building")
    monkeypatch.setattr(builder, "OUTPUT_DIR", str(final))

    def fail(stage_dir):
        (Path(stage_dir) / "partial.csv").write_text("partial", encoding="utf-8")
        raise RuntimeError("simulated upstream validation failure")

    monkeypatch.setattr(builder, "_build_into", fail)
    with pytest.raises(RuntimeError, match="simulated upstream validation failure"):
        builder.main()

    assert not final.exists()
    assert not staging.exists()


def test_phase4do5_existing_final_or_staging_directory_blocks_without_mutation(
    tmp_path, monkeypatch
):
    final = tmp_path / "phase_4do_5"
    final.mkdir()
    (final / "existing.txt").write_text("preserve", encoding="utf-8")
    monkeypatch.setattr(builder, "OUTPUT_DIR", str(final))

    with pytest.raises(FileExistsError, match="existing Phase4DO.5 outputs"):
        builder.main()

    assert (final / "existing.txt").read_text(encoding="utf-8") == "preserve"

    final.rename(tmp_path / "saved")
    staging = Path(str(final) + ".building")
    staging.mkdir()
    (staging / "partial.txt").write_text("inspect", encoding="utf-8")
    with pytest.raises(FileExistsError, match="existing Phase4DO.5 staging"):
        builder.main()
    assert (staging / "partial.txt").read_text(encoding="utf-8") == "inspect"
