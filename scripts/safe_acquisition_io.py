from __future__ import annotations

from pathlib import Path
import os
import re
import tempfile
from decimal import Decimal, InvalidOperation


def parse_optional_content_length(value):
    """Parse a real HTTP Content-Length header without inventing a fallback.

    Missing headers remain None so downstream evidence cannot mistake the
    received byte count for a value supplied by the remote server.
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if re.fullmatch(r"[0-9]+", text) is None:
        raise ValueError("HTTP Content-Length must contain ASCII decimal digits.")
    parsed = int(text)
    if parsed <= 0:
        raise ValueError("HTTP Content-Length must be a positive integer.")
    return parsed


def cmr_size_to_decimal_bytes(size_mb):
    """Convert a CMR MiB-size string to exact decimal bytes without float drift."""
    try:
        value = Decimal(str(size_mb).strip())
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("CMR size must be a positive decimal MB value.") from exc
    if not value.is_finite() or value <= 0:
        raise ValueError("CMR size must be a positive finite decimal MB value.")
    return value * Decimal(1024**2)


def promote_file_no_overwrite(part_path: Path, destination: Path) -> None:
    """Promote a same-directory staging file without replacing an existing target.

    A hard-link creation is atomic and fails if the destination name already exists.
    The staging name is removed only after the destination link is established.
    Unsupported hard-link filesystems fail closed and retain the staging file.
    """
    part_path = Path(part_path)
    destination = Path(destination)
    if part_path.parent.resolve() != destination.parent.resolve():
        raise ValueError("Staging file and destination must share a directory.")
    if not part_path.is_file():
        raise FileNotFoundError(part_path)
    try:
        destination.hardlink_to(part_path)
    except FileExistsError:
        raise FileExistsError(
            f"Refusing to replace existing destination: {destination}"
        ) from None
    except OSError as exc:
        raise OSError(
            f"No-overwrite promotion failed; staging file retained: {part_path}"
        ) from exc
    try:
        part_path.unlink()
    except OSError:
        # The destination link is already committed. Keep a same-inode staging
        # name for deterministic recovery on the next run rather than treating
        # the established destination as a failed or replaceable payload.
        if not (
            part_path.is_file()
            and destination.is_file()
            and not part_path.is_symlink()
            and not destination.is_symlink()
            and os.path.samefile(part_path, destination)
        ):
            raise


def recover_interrupted_promotion(part_path: Path, destination: Path) -> bool:
    """Remove only a staging name proven to be the same file as its destination.

    This recovers the crash window after atomic hard-link creation but before
    staging-name removal. Any different file, symlink, or missing destination
    is left untouched for explicit investigation.
    """
    part_path = Path(part_path)
    destination = Path(destination)
    if part_path.parent.resolve() != destination.parent.resolve():
        raise ValueError("Staging file and destination must share a directory.")
    if not part_path.exists() or not destination.exists():
        return False
    if part_path.is_symlink() or destination.is_symlink():
        return False
    if not part_path.is_file() or not destination.is_file():
        return False
    try:
        same_file = os.path.samefile(part_path, destination)
    except OSError:
        return False
    if not same_file:
        return False
    part_path.unlink()
    return True

def all_targets_verified(target_tiles, manifest_rows, success_statuses) -> bool:
    """Return true only when every expected tile has exactly one verified row."""
    expected = tuple(target_tiles)
    if not expected or len(set(expected)) != len(expected):
        return False
    rows_by_tile = {}
    for row in manifest_rows:
        tile = row.get("tile")
        rows_by_tile.setdefault(tile, []).append(row)
    if set(rows_by_tile) != set(expected):
        return False
    for tile in expected:
        rows = rows_by_tile[tile]
        if len(rows) != 1 or rows[0].get("acquisition_status") not in success_statuses:
            return False
    return True


def validate_hdf5_metadata_rows(rows, target_tiles, required_datasets):
    """Require one VALID metadata record for every expected tile/dataset pair."""
    target_tiles = tuple(target_tiles)
    required_datasets = tuple(required_datasets)
    expected = {(tile, dataset) for tile in target_tiles for dataset in required_datasets}
    if not expected or len(expected) != len(target_tiles) * len(required_datasets):
        return False
    seen = set()
    for row in rows:
        key = (row.get("tile"), row.get("dataset_name"))
        if key not in expected or key in seen:
            return False
        if row.get("status") != "VALID" or row.get("shape") != "[2400, 2400]":
            return False
        seen.add(key)
    return seen == expected


def validate_integrity_rows(rows, expected_count):
    """Require complete integrity evidence with only explicit passing statuses."""
    passing_statuses = {"PASS", "PASS_FORENSICALLY_VERIFIED", "PASS_NEWLY_ACQUIRED"}
    if expected_count <= 0 or len(rows) != expected_count:
        return False
    return all(row.get("status") in passing_statuses for row in rows)


def atomic_write_bytes(destination: Path, payload: bytes) -> None:
    """Atomically replace a deliverable after a fully flushed same-dir stage."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".part", dir=str(destination.parent)
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, destination)
    except BaseException:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def atomic_write_text(destination: Path, content: str, encoding: str = "utf-8") -> None:
    """Atomically publish text without exposing a partially written final file."""
    atomic_write_bytes(Path(destination), content.encode(encoding))

