from pathlib import Path
import json

import pytest

from scripts import staged_output_set as publisher


def test_failed_build_cleans_private_stage_without_publishing(tmp_path):
    output = tmp_path / "outputs"

    def fail(stage: Path) -> None:
        (stage / "a.csv").write_text("partial", encoding="utf-8")
        raise RuntimeError("simulated build failure")

    with pytest.raises(RuntimeError, match="simulated build failure"):
        publisher.run_staged_output_set(output, "sample", ["a.csv", "b.json"], fail)

    assert not (output / "a.csv").exists()
    assert not (output / ".sample.building").exists()
    assert not (output / ".sample.transaction.json").exists()


def test_success_publishes_only_complete_verified_set(tmp_path):
    output = tmp_path / "outputs"

    def build(stage: Path) -> None:
        (stage / "a.csv").write_text("complete-a", encoding="utf-8")
        (stage / "b.json").write_text('{"complete": true}', encoding="utf-8")

    result = publisher.run_staged_output_set(
        output, "sample", ["a.csv", "b.json"], build
    )

    assert result == "PUBLISHED"
    assert (output / "a.csv").read_text(encoding="utf-8") == "complete-a"
    assert (output / "b.json").read_text(encoding="utf-8") == '{"complete": true}'
    assert not (output / ".sample.building").exists()
    assert not (output / ".sample.transaction.json").exists()


def test_interrupted_promotion_recovers_forward_without_rebuilding(
    tmp_path, monkeypatch
):
    output = tmp_path / "outputs"

    def build(stage: Path) -> None:
        (stage / "a.csv").write_text("complete-a", encoding="utf-8")
        (stage / "b.json").write_text("complete-b", encoding="utf-8")

    real_replace = publisher.os.replace
    calls = 0

    def fail_second_promotion(source, destination):
        nonlocal calls
        calls += 1
        if calls == 3:
            raise OSError("simulated interruption during promotion")
        return real_replace(source, destination)

    monkeypatch.setattr(publisher.os, "replace", fail_second_promotion)
    with pytest.raises(OSError, match="simulated interruption"):
        publisher.run_staged_output_set(output, "sample", ["a.csv", "b.json"], build)

    assert (output / "a.csv").read_text(encoding="utf-8") == "complete-a"
    assert not (output / "b.json").exists()
    assert (output / ".sample.transaction.json").is_file()
    assert (output / ".sample.building" / "b.json").is_file()

    monkeypatch.setattr(publisher.os, "replace", real_replace)

    def must_not_rebuild(stage: Path) -> None:
        raise AssertionError("recovery must use the committed staged files")

    result = publisher.run_staged_output_set(
        output, "sample", ["a.csv", "b.json"], must_not_rebuild
    )

    assert result == "RECOVERED"
    assert (output / "a.csv").read_text(encoding="utf-8") == "complete-a"
    assert (output / "b.json").read_text(encoding="utf-8") == "complete-b"
    assert not (output / ".sample.building").exists()
    assert not (output / ".sample.transaction.json").exists()


def test_existing_output_blocks_new_build_without_overwrite(tmp_path):
    output = tmp_path / "outputs"
    output.mkdir()
    existing = output / "a.csv"
    existing.write_text("preserve", encoding="utf-8")

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        publisher.run_staged_output_set(
            output,
            "sample",
            ["a.csv", "b.json"],
            lambda stage: None,
        )

    assert existing.read_text(encoding="utf-8") == "preserve"
    assert not (output / ".sample.building").exists()


def test_corrupt_published_file_blocks_recovery(tmp_path, monkeypatch):
    output = tmp_path / "outputs"

    def build(stage: Path) -> None:
        (stage / "a.csv").write_text("complete-a", encoding="utf-8")
        (stage / "b.json").write_text("complete-b", encoding="utf-8")

    real_replace = publisher.os.replace
    calls = 0

    def interrupt(source, destination):
        nonlocal calls
        calls += 1
        if calls == 3:
            raise OSError("simulated interruption")
        return real_replace(source, destination)

    monkeypatch.setattr(publisher.os, "replace", interrupt)
    with pytest.raises(OSError):
        publisher.run_staged_output_set(output, "sample", ["a.csv", "b.json"], build)
    monkeypatch.setattr(publisher.os, "replace", real_replace)

    (output / "a.csv").write_text("corrupted", encoding="utf-8")
    with pytest.raises(RuntimeError, match="does not match journal"):
        publisher.run_staged_output_set(
            output, "sample", ["a.csv", "b.json"], lambda stage: None
        )

    assert (output / ".sample.transaction.json").is_file()
    assert (output / ".sample.building" / "b.json").is_file()


def test_recovery_finishes_cleanup_if_journal_remains_after_stage_cleanup(tmp_path):
    import hashlib
    import json

    output = tmp_path / "outputs"
    output.mkdir()
    payload = b"already-published"
    (output / "a.csv").write_bytes(payload)
    record = {
        "transaction": "sample",
        "outputs": [
            {
                "name": "a.csv",
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        ],
    }
    (output / ".sample.transaction.json").write_text(
        json.dumps(record), encoding="utf-8"
    )

    result = publisher.run_staged_output_set(
        output, "sample", ["a.csv"], lambda stage: None
    )

    assert result == "RECOVERED"
    assert (output / "a.csv").read_bytes() == payload
    assert not (output / ".sample.transaction.json").exists()


def test_recovery_promotes_flushed_temporary_journal(tmp_path):
    import hashlib
    import json

    output = tmp_path / "outputs"
    stage = output / ".sample.building"
    stage.mkdir(parents=True)
    payload = b"staged-complete"
    (stage / "a.csv").write_bytes(payload)
    record = {
        "transaction": "sample",
        "outputs": [
            {
                "name": "a.csv",
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        ],
    }
    (output / ".sample.transaction.json.tmp").write_text(
        json.dumps(record), encoding="utf-8"
    )

    result = publisher.run_staged_output_set(
        output, "sample", ["a.csv"], lambda path: None
    )

    assert result == "RECOVERED"
    assert (output / "a.csv").read_bytes() == payload
    assert not (output / ".sample.transaction.json.tmp").exists()
    assert not (output / ".sample.transaction.json").exists()
    assert not stage.exists()


def test_unexpected_nested_directory_blocks_publication_and_cleans_stage(tmp_path):
    output = tmp_path / "outputs"

    def build(stage: Path) -> None:
        (stage / "a.csv").write_text("complete", encoding="utf-8")
        nested = stage / "unexpected"
        nested.mkdir()
        (nested / "untracked.txt").write_text(
            "not in output contract", encoding="utf-8"
        )

    with pytest.raises(RuntimeError, match=r"unexpected_entries=\['unexpected'\]"):
        publisher.run_staged_output_set(output, "sample", ["a.csv"], build)

    assert not (output / "a.csv").exists()
    assert not (output / ".sample.building").exists()
    assert not (output / ".sample.transaction.json").exists()


def test_unsafe_transaction_name_is_rejected_before_output_directory_creation(tmp_path):
    output = tmp_path / "outputs"

    with pytest.raises(ValueError, match="safe single path component"):
        publisher.run_staged_output_set(
            output, "../escape", ["a.csv"], lambda stage: None
        )

    assert not output.exists()


def test_orphaned_stage_without_journal_fails_closed_and_preserves_files(tmp_path):
    output = tmp_path / "out"
    stage = output / ".sample.building"
    stage.mkdir(parents=True)
    marker = stage / "a.csv"
    marker.write_text("uncommitted", encoding="utf-8")

    with pytest.raises(FileExistsError, match="without a transaction journal"):
        publisher.run_staged_output_set(output, "sample", ["a.csv"], lambda stage: None)

    assert marker.read_text(encoding="utf-8") == "uncommitted"
    assert not (output / "a.csv").exists()


def test_malformed_temporary_journal_fails_closed_and_preserves_stage(tmp_path):
    output = tmp_path / "out"
    output.mkdir()
    stage = output / ".sample.building"
    stage.mkdir()
    marker = stage / "a.csv"
    marker.write_text("staged", encoding="utf-8")
    temp_journal = output / ".sample.transaction.json.tmp"
    temp_journal.write_text("{truncated", encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        publisher.run_staged_output_set(output, "sample", ["a.csv"], lambda stage: None)

    assert marker.read_text(encoding="utf-8") == "staged"
    assert temp_journal.exists()
    assert not (output / "a.csv").exists()
