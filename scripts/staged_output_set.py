from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from pathlib import Path
from typing import Callable


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _journal_path(output_dir: Path, transaction: str) -> Path:
    return output_dir / f".{transaction}.transaction.json"


def _stage_path(output_dir: Path, transaction: str) -> Path:
    return output_dir / f".{transaction}.building"


def _recover(
    output_dir: Path,
    transaction: str,
    journal: Path,
    stage: Path,
    output_names: list[str],
) -> None:
    record = json.loads(journal.read_text(encoding="utf-8"))
    if record.get("transaction") != transaction:
        raise RuntimeError(f"Unexpected staged-output transaction in {journal}")
    outputs = record.get("outputs")
    if not isinstance(outputs, list) or not outputs:
        raise RuntimeError(f"Invalid staged-output journal: {journal}")
    if [item.get("name") for item in outputs] != output_names:
        raise RuntimeError(
            f"Journal output list does not match builder contract: {journal}"
        )
    for item in outputs:
        name = item.get("name")
        expected = item.get("sha256")
        if not isinstance(name, str) or Path(name).name != name:
            raise RuntimeError(f"Unsafe output name in {journal}: {name!r}")
        final = output_dir / name
        staged = stage / name
        if final.exists():
            if not final.is_file() or _sha256(final) != expected:
                raise RuntimeError(f"Published output does not match journal: {final}")
        else:
            if not staged.is_file() or _sha256(staged) != expected:
                raise RuntimeError(f"Staged output missing or corrupt: {staged}")
            os.replace(staged, final)
    for item in outputs:
        final = output_dir / item["name"]
        if not final.is_file() or _sha256(final) != item["sha256"]:
            raise RuntimeError(f"Output-set verification failed: {final}")
    if stage.exists():
        shutil.rmtree(stage)
    journal.unlink()


def run_staged_output_set(
    output_dir: Path,
    transaction: str,
    output_names: list[str],
    build: Callable[[Path], None],
) -> str:
    """Build a flat output set privately, then publish/recover it as one journaled set."""
    if not isinstance(transaction, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_.-]*", transaction
    ):
        raise ValueError("Transaction name must be a safe single path component")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    if not output_names or len(set(output_names)) != len(output_names):
        raise ValueError("Output names must be a non-empty unique list")
    if any(Path(name).name != name for name in output_names):
        raise ValueError("Output names must be flat file names")
    journal = _journal_path(output_dir, transaction)
    stage = _stage_path(output_dir, transaction)
    journal_temp = journal.with_name(journal.name + ".tmp")

    if journal.exists():
        _recover(output_dir, transaction, journal, stage, output_names)
        return "RECOVERED"

    # A process may stop after the journal temp is fully flushed but before
    # its atomic promotion. Validate it and finish the commit rather than strand
    # a complete staged build behind a stale temp file.
    if journal_temp.exists():
        record = json.loads(journal_temp.read_text(encoding="utf-8"))
        if (
            record.get("transaction") != transaction
            or [item.get("name") for item in record.get("outputs", [])] != output_names
        ):
            raise RuntimeError(
                f"Staged-output temp journal contract mismatch: {journal_temp}"
            )
        for item in record["outputs"]:
            staged = stage / item["name"]
            if not staged.is_file() or _sha256(staged) != item.get("sha256"):
                raise RuntimeError(f"Staged output missing or corrupt: {staged}")
        os.replace(journal_temp, journal)
        _recover(output_dir, transaction, journal, stage, output_names)
        return "RECOVERED"

    if stage.exists():
        raise FileExistsError(
            f"Uncommitted staging directory exists without a transaction journal: {stage}"
        )
    existing = [
        output_dir / name for name in output_names if (output_dir / name).exists()
    ]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing staged output set: "
            + ", ".join(str(path) for path in existing)
        )

    stage.mkdir(exist_ok=False)
    try:
        build(stage)
        expected = set(output_names)
        staged_entries = list(stage.iterdir())
        unexpected_entries = sorted(
            path.name
            for path in staged_entries
            if not path.is_file() or path.is_symlink()
        )
        actual = {
            path.name
            for path in staged_entries
            if path.is_file() and not path.is_symlink()
        }
        if actual != expected or unexpected_entries:
            raise RuntimeError(
                f"Staged output set differs; missing={sorted(expected - actual)}, "
                f"unexpected={sorted(actual - expected)}, "
                f"unexpected_entries={unexpected_entries}"
            )
        outputs = [
            {"name": name, "sha256": _sha256(stage / name)} for name in output_names
        ]
        record = {"transaction": transaction, "outputs": outputs}
        temp = journal.with_name(journal.name + ".tmp")
        if temp.exists():
            raise FileExistsError(f"Refusing to reuse journal temporary file: {temp}")
        try:
            with temp.open("x", encoding="utf-8", newline="\n") as handle:
                json.dump(record, handle, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp, journal)
        finally:
            if temp.exists():
                temp.unlink()
    except BaseException:
        if not journal.exists():
            shutil.rmtree(stage, ignore_errors=True)
        raise

    # A failure during promotion deliberately leaves the journal and remaining
    # staged files intact. The next invocation verifies and rolls the set forward.
    _recover(output_dir, transaction, journal, stage, output_names)
    return "PUBLISHED"
