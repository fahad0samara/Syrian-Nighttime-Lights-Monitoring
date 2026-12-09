"""Download only the public VNP03MOD geolocation inputs for the Oct 17-20 A1 audit.

Cloud-mask products are deliberately excluded because LAADS currently returns
HTTP 401 and redirects them to the product-license acceptance route.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import h5py
import requests

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/raw/new_study_2026/upstream_cloudmask_inputs"
MANIFEST = BASE / "A1_CLOUDMASK_MOD_GEO_ACQUISITION_MANIFEST_OCT17_20.json"
SAFETY_FLOOR = 1_500_000_000
SIGNATURE = bytes.fromhex("894844460d0a1a0a")


def load_token() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        if line.strip().startswith("EARTHDATA_TOKEN="):
            token = line.split("=", 1)[1].strip().strip('"').strip("'")
            if token:
                return token
    raise RuntimeError("EARTHDATA_TOKEN missing")


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_save(data: dict) -> None:
    temp = MANIFEST.with_name(MANIFEST.name + ".tmp")
    temp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temp.replace(MANIFEST)


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = manifest["files"]
    selected = [row for row in rows if row["product"] == "VNP03MOD"]
    if len(selected) != 9:
        raise RuntimeError(f"Expected 9 VNP03MOD rows, found {len(selected)}")

    headers = {
        "Authorization": "Bearer " + load_token(),
        "X-Requested-With": "XMLHttpRequest",
    }

    # Validate that all selected URLs are still directly accessible and sizes agree.
    for row in selected:
        response = requests.head(
            row["url"], headers=headers, allow_redirects=True, timeout=(30, 60)
        )
        try:
            if response.status_code != 200 or "oauth/authorize" in response.url:
                raise RuntimeError(
                    f"VNP03MOD preflight failed: {row['file']} HTTP {response.status_code}"
                )
            length = response.headers.get("Content-Length")
            if not length or int(length) != int(row["bytes"]):
                raise RuntimeError(f"VNP03MOD size changed: {row['file']}")
        finally:
            response.close()

    total = sum(
        int(row["bytes"]) for row in selected if row.get("status") != "VERIFIED"
    )
    free = shutil.disk_usage(ROOT).free
    if free - total < SAFETY_FLOOR:
        raise RuntimeError(
            f"Disk safety floor: free={free}, download={total}, floor={SAFETY_FLOOR}"
        )

    for row in selected:
        target = BASE / row["product"] / row["year"] / row["doy"] / row["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if target.stat().st_size != int(row["bytes"]):
                raise RuntimeError(
                    f"Refusing to overwrite size-mismatched file: {target.name}"
                )
            with target.open("rb") as stream:
                if stream.read(8) != SIGNATURE:
                    raise RuntimeError(
                        f"Existing HDF5 signature mismatch: {target.name}"
                    )
            with h5py.File(target, "r") as h5:
                objects = list(h5.keys())
                if not objects:
                    raise RuntimeError(f"Existing HDF5 file is empty: {target.name}")
            row.update(
                {
                    "sha256": digest(target),
                    "hdf5_open_ok": True,
                    "root_objects": objects,
                    "status": "VERIFIED",
                }
            )
            atomic_save(manifest)
            continue

        part = target.with_name(target.name + ".part")
        if part.exists():
            raise RuntimeError(f"Unexpected partial file requires review: {part.name}")
        response = requests.get(
            row["url"],
            headers=headers,
            stream=True,
            allow_redirects=True,
            timeout=(30, 180),
        )
        try:
            if response.status_code != 200 or "oauth/authorize" in response.url:
                raise RuntimeError(
                    f"Download failed: {row['file']} HTTP {response.status_code}"
                )
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) != int(row["bytes"]):
                raise RuntimeError(f"Content-Length mismatch: {row['file']}")
            count = 0
            with part.open("xb") as stream:
                for chunk in response.iter_content(1024 * 1024):
                    if chunk:
                        stream.write(chunk)
                        count += len(chunk)
        except Exception:
            if part.exists():
                part.unlink()
            raise
        finally:
            response.close()

        if count != int(row["bytes"]):
            part.unlink(missing_ok=True)
            raise RuntimeError(
                f"Byte-count mismatch: {row['file']} {count}/{row['bytes']}"
            )
        with part.open("rb") as stream:
            if stream.read(8) != SIGNATURE:
                part.unlink(missing_ok=True)
                raise RuntimeError(f"HDF5 signature mismatch: {row['file']}")
        with h5py.File(part, "r") as h5:
            objects = list(h5.keys())
            if not objects:
                part.unlink(missing_ok=True)
                raise RuntimeError(f"Empty HDF5 file: {row['file']}")

        row.update(
            {
                "sha256": digest(part),
                "hdf5_open_ok": True,
                "root_objects": objects,
                "status": "VERIFIED",
            }
        )
        if target.exists():
            raise RuntimeError(f"Refusing to overwrite existing file: {target.name}")
        part.replace(target)
        atomic_save(manifest)
        print(
            "VERIFIED",
            row["file"],
            count,
            "bytes",
            "sha256",
            row["sha256"],
            "free_GiB",
            round(shutil.disk_usage(ROOT).free / 1024**3, 3),
            flush=True,
        )

    # Keep cloud-mask products explicitly blocked rather than mislabeling them as data failures.
    for row in rows:
        if (
            row["product"] in {"VJ135_L2", "VNP35_L2"}
            and row.get("status") != "VERIFIED"
        ):
            row["status"] = "LICENSE_REQUIRED"
    manifest["verified_files"] = sum(row.get("status") == "VERIFIED" for row in rows)
    manifest["verified_bytes"] = sum(
        int(row["bytes"]) for row in rows if row.get("status") == "VERIFIED"
    )
    manifest["pending_files"] = sum(row.get("status") != "VERIFIED" for row in rows)
    manifest["pending_bytes"] = sum(
        int(row["bytes"]) for row in rows if row.get("status") != "VERIFIED"
    )
    manifest["free_bytes_now"] = shutil.disk_usage(ROOT).free
    manifest["partial_files"] = [
        p.relative_to(ROOT).as_posix() for p in BASE.rglob("*.part")
    ]
    manifest["status"] = (
        "PARTIALLY_COMPLETE_LICENSE_REQUIRED"
        if any(row.get("status") == "LICENSE_REQUIRED" for row in rows)
        else "COMPLETE_VERIFIED"
    )
    manifest["license_required_files"] = [
        row["file"] for row in rows if row.get("status") == "LICENSE_REQUIRED"
    ]
    atomic_save(manifest)
    print(
        json.dumps(
            {
                "status": manifest["status"],
                "verified_files": manifest["verified_files"],
                "pending_files": manifest["pending_files"],
                "verified_bytes": manifest["verified_bytes"],
                "pending_bytes": manifest["pending_bytes"],
                "free_bytes_now": manifest["free_bytes_now"],
                "partial_files": manifest["partial_files"],
                "license_required_files": len(manifest["license_required_files"]),
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
