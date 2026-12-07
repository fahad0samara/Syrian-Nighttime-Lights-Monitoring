"""Fail-closed helpers for audit scripts that write fixed output paths."""

from __future__ import annotations

from pathlib import Path
from collections.abc import Iterable


def ensure_outputs_absent(paths: Iterable[Path]) -> None:
    """Refuse to start an audit if any declared output already exists.

    This check must run before expensive reads/calculations. It does not create
    directories or files; callers must declare every output they will write.
    """
    normalized = [Path(path) for path in paths]
    duplicates = sorted(
        {str(path) for path in normalized if normalized.count(path) > 1}
    )
    if duplicates:
        raise ValueError(f"Duplicate audit output paths declared: {duplicates}")
    existing = [str(path) for path in normalized if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing audit evidence. Choose a new versioned "
            f"output directory or preserve the existing files first: {existing}"
        )
