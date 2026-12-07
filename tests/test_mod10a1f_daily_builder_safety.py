import pytest

from scripts import build_mod10a1f_daily_governorate_summaries as core
from scripts import build_mod10a1f_daily_governorate_summaries_safe as safe


def test_safe_builder_refuses_existing_output_before_core_build(tmp_path, monkeypatch):
    output = tmp_path / "mod10a1f_outputs"
    output.mkdir()
    existing = output / safe.OUTPUT_NAMES[0]
    existing.write_text("preserve-existing", encoding="utf-8")
    monkeypatch.setattr(safe, "OUT", output)

    def forbidden_build():
        raise AssertionError("core builder must not run when outputs already exist")

    monkeypatch.setattr(core, "build", forbidden_build)
    with pytest.raises(
        FileExistsError, match="Refusing to overwrite existing staged output set"
    ):
        safe.build()

    assert existing.read_text(encoding="utf-8") == "preserve-existing"
    assert not (output / f".{safe.TRANSACTION}.building").exists()
    assert not (output / f".{safe.TRANSACTION}.transaction.json").exists()


def test_safe_builder_publishes_complete_output_set_transactionally(
    tmp_path, monkeypatch
):
    output = tmp_path / "mod10a1f_outputs"
    monkeypatch.setattr(safe, "OUT", output)

    def fake_build():
        for name in safe.OUTPUT_NAMES:
            (core.OUT / name).write_text(f"complete:{name}", encoding="utf-8")

    monkeypatch.setattr(core, "build", fake_build)
    result = safe.build()

    assert result == "PUBLISHED"
    for name in safe.OUTPUT_NAMES:
        assert (output / name).read_text(encoding="utf-8") == f"complete:{name}"
    assert not (output / f".{safe.TRANSACTION}.building").exists()
    assert not (output / f".{safe.TRANSACTION}.transaction.json").exists()
