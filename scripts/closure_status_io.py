from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def write_json_with_exclusive_backup(
    status_path: Path, payload: dict[str, Any], backup_path: Path
) -> None:
    """Back up the current status exclusively, then atomically promote new JSON."""
    status_path = Path(status_path)
    backup_path = Path(backup_path)
    if not status_path.is_file():
        raise FileNotFoundError(f"Closure status does not exist: {status_path}")
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    original = status_path.read_bytes()

    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(str(backup_path), flags, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(original)
        stream.flush()
        os.fsync(stream.fileno())

    temp_path: str | None = None
    try:
        fd, temp_path = tempfile.mkstemp(
            prefix=status_path.name + ".", suffix=".tmp", dir=str(status_path.parent)
        )
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(serialized)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, status_path)
        temp_path = None
    finally:
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except FileNotFoundError:
                pass
