from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
from pathlib import Path

import h5py
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/new_study_2026"
RAW = ROOT / "data/raw/new_study_2026/public_cldmsk_l2_oct17_20"
GEOMETRY = OUT / "A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.csv"
ARCHIVE_LISTS = (
    OUT / "A1_CLDMSK_PUBLIC_ARCHIVE_QUERY_OCT17_20_V2.json",
    OUT / "A1_CLDMSK_PUBLIC_ARCHIVE_QUERY_OCT18_20_V1.json",
)
SIZE_AUDIT = OUT / "A1_CLDMSK_PUBLIC_ARCHIVE_SIZE_AUDIT_OCT17_20_V1.json"
MANIFEST = RAW / "PUBLIC_CLDMSK_ACQUISITION_MANIFEST_OCT17_20_V1.json"
FLOOR_BYTES = 1_500_000_000
HDF5_SIGNATURE = bytes.fromhex("894844460d0a1a0a")
PRODUCT_BY_L1B = {
    "VJ102DNB": "CLDMSK_L2_VIIRS_NOAA20",
    "VNP02DNB": "CLDMSK_L2_VIIRS_SNPP",
}
SLOT_RE = re.compile(r"\.A2026(\d{3})\.(\d{4})\.")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_token() -> str:
    env_file = ROOT / ".env"
    if not env_file.is_file():
        raise RuntimeError(".env not found")
    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        if line.strip().startswith("EARTHDATA_TOKEN="):
            token = line.split("=", 1)[1].strip().strip('"').strip("'")
            if token:
                return token
    raise RuntimeError("EARTHDATA_TOKEN missing")


def atomic_manifest(payload: dict) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    temp = MANIFEST.with_name(MANIFEST.name + ".tmp")
    temp.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    temp.replace(MANIFEST)


def inspect_hdf5(path: Path) -> list[str]:
    with path.open("rb") as stream:
        if stream.read(8) != HDF5_SIGNATURE:
            raise RuntimeError("HDF5 signature mismatch: " + path.name)
    with h5py.File(path, "r") as handle:
        objects = list(handle.keys())
        if not objects:
            raise RuntimeError("HDF5 file has no root objects: " + path.name)
    return objects


def build_selection() -> list[dict]:
    source_counts: dict[str, int] = {}
    with GEOMETRY.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            name = row["l1b_file"]
            source_counts[name] = source_counts.get(name, 0) + 1

    archive_by_slot: dict[tuple[str, str, str], str] = {}
    for path in ARCHIVE_LISTS:
        payload = json.loads(path.read_text(encoding="utf-8"))
        for result in payload.get("results", []):
            if result.get("http") != 200:
                continue
            product = result["product"]
            for filename in result.get("files", []):
                match = SLOT_RE.search(filename)
                if match:
                    archive_by_slot[(product, match.group(1), match.group(2))] = (
                        filename
                    )

    sizes = {}
    size_payload = json.loads(SIZE_AUDIT.read_text(encoding="utf-8"))
    for result in size_payload["results"]:
        for item in result.get("files", []):
            sizes[item["name"]] = int(item["size_label"])

    selected = []
    for l1b_file, residual_rows in sorted(source_counts.items()):
        match = re.match(r"^(VJ102DNB|VNP02DNB)\.A2026(\d{3})\.(\d{4})\.", l1b_file)
        if not match:
            raise RuntimeError("Unexpected L1B source filename: " + l1b_file)
        l1b_product, doy, hhmm = match.groups()
        product = PRODUCT_BY_L1B[l1b_product]
        filename = archive_by_slot.get((product, doy, hhmm))
        if not filename:
            raise RuntimeError("No public CLDMSK same-slot file for " + l1b_file)
        if filename not in sizes:
            raise RuntimeError("No archive size metadata for " + filename)
        selected.append(
            {
                "l1b_file": l1b_file,
                "residual_sample_rows": residual_rows,
                "product": product,
                "year": "2026",
                "doy": doy,
                "hhmm_utc": hhmm,
                "file": filename,
                "bytes_expected": sizes[filename],
                "url": (
                    "https://ladsweb.modaps.eosdis.nasa.gov/api/v2/content/archives/"
                    f"allData/5200/{product}/2026/{doy}/{filename}"
                ),
            }
        )
    if len(selected) != 13 or sum(x["residual_sample_rows"] for x in selected) != 452:
        raise RuntimeError(
            "Selection did not reconcile to 13 swaths / 452 residual rows"
        )
    return selected


def main() -> None:
    selected = build_selection()
    expected_bytes = sum(item["bytes_expected"] for item in selected)
    RAW.mkdir(parents=True, exist_ok=True)

    verified: dict[str, dict] = {}
    if MANIFEST.exists():
        old = json.loads(MANIFEST.read_text(encoding="utf-8"))
        if old.get("selected_files") != [x["file"] for x in selected]:
            raise RuntimeError("Existing manifest selection differs; refusing reuse")
        verified = {
            item["file"]: item
            for item in old.get("files", [])
            if item.get("status") == "VERIFIED"
        }

    pending_bytes = 0
    for item in selected:
        target = RAW / item["product"] / item["year"] / item["doy"] / item["file"]
        part = target.with_name(target.name + ".part")
        if item["file"] in verified:
            if not target.is_file() or target.stat().st_size != item["bytes_expected"]:
                raise RuntimeError(
                    "Manifest says verified but target is absent/wrong size: "
                    + item["file"]
                )
            inspect_hdf5(target)
            continue
        if target.exists():
            if target.stat().st_size != item["bytes_expected"]:
                raise RuntimeError("Existing target size mismatch: " + item["file"])
            objects = inspect_hdf5(target)
            verified[item["file"]] = {
                **item,
                "bytes": target.stat().st_size,
                "sha256": sha256(target),
                "hdf5_open_ok": True,
                "root_objects": objects,
                "status": "VERIFIED",
            }
        else:
            pending_bytes += item["bytes_expected"] - (
                part.stat().st_size if part.exists() else 0
            )

    free = shutil.disk_usage(ROOT).free
    print(
        json.dumps(
            {
                "selected_files": len(selected),
                "sample_rows_covered": sum(x["residual_sample_rows"] for x in selected),
                "already_verified": len(verified),
                "pending_bytes": pending_bytes,
                "pending_GiB": round(pending_bytes / 1024**3, 3),
                "free_bytes": free,
                "free_GiB": round(free / 1024**3, 3),
                "projected_free_GiB": round((free - pending_bytes) / 1024**3, 3),
                "safety_floor_GiB": round(FLOOR_BYTES / 1024**3, 3),
            },
            indent=2,
        ),
        flush=True,
    )
    if free - pending_bytes < FLOOR_BYTES:
        raise RuntimeError("DISK_SAFETY_FLOOR_BLOCKED")

    token = load_token()
    headers = {
        "Authorization": "Bearer " + token,
        "X-Requested-With": "XMLHttpRequest",
    }
    session = requests.Session()
    session.headers.update(headers)

    def save(status: str, error: str | None = None) -> None:
        payload = {
            "study": "new_study_2026",
            "period": "2026-10-17_to_2026-10-20",
            "input_family": "public CLDMSK Collection 2",
            "purpose": "Independent cloud-mask comparison for the 452-row A1/L1B source-geometry residual sample; not asserted equivalent to A1 VNP35_L2/VJ135_L2.",
            "status": status,
            "expected_files": len(selected),
            "verified_files": len(verified),
            "expected_sample_rows": 452,
            "verified_sample_rows": sum(
                x["residual_sample_rows"] for x in verified.values()
            ),
            "expected_bytes": expected_bytes,
            "verified_bytes": sum(x["bytes"] for x in verified.values()),
            "free_bytes_now": shutil.disk_usage(ROOT).free,
            "safety_floor_bytes": FLOOR_BYTES,
            "error": error,
            "selected_files": [x["file"] for x in selected],
            "files": [
                verified.get(item["file"], {**item, "status": "PENDING"})
                for item in selected
            ],
            "partial_files": [str(p.relative_to(ROOT)) for p in RAW.rglob("*.part")],
        }
        atomic_manifest(payload)

    save("IN_PROGRESS")
    for index, item in enumerate(selected, 1):
        if item["file"] in verified:
            continue
        folder = RAW / item["product"] / item["year"] / item["doy"]
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / item["file"]
        part = target.with_name(target.name + ".part")
        offset = part.stat().st_size if part.exists() else 0
        if offset > item["bytes_expected"]:
            raise RuntimeError("Partial file exceeds expected size: " + item["file"])
        remaining = sum(
            x["bytes_expected"]
            - (
                (RAW / x["product"] / x["year"] / x["doy"] / (x["file"] + ".part"))
                .stat()
                .st_size
                if (
                    RAW / x["product"] / x["year"] / x["doy"] / (x["file"] + ".part")
                ).exists()
                else 0
            )
            for x in selected
            if x["file"] not in verified
        )
        if shutil.disk_usage(ROOT).free - remaining < FLOOR_BYTES:
            save("PARTIALLY_COMPLETE", "DISK_SAFETY_FLOOR_BEFORE_" + item["file"])
            raise RuntimeError("Disk safety floor reached before " + item["file"])
        request_headers = headers.copy()
        if offset:
            request_headers["Range"] = f"bytes={offset}-"
        response = session.get(
            item["url"],
            headers=request_headers,
            stream=True,
            allow_redirects=True,
            timeout=(30, 180),
        )
        expected_status = 206 if offset else 200
        if response.status_code != expected_status:
            status = response.status_code
            response.close()
            save("PARTIALLY_COMPLETE", f"HTTP_{status}_{item['file']}")
            raise RuntimeError(f"HTTP_{status}_{item['file']}")
        if (
            "ladsweb.modaps.eosdis.nasa.gov" not in response.url
            or "oauth/authorize" in response.url
        ):
            response.close()
            save("PARTIALLY_COMPLETE", "AUTH_REDIRECT_" + item["file"])
            raise RuntimeError("AUTH_REDIRECT_" + item["file"])
        content_length = response.headers.get("Content-Length")
        if content_length and int(content_length) != item["bytes_expected"] - offset:
            response.close()
            save("PARTIALLY_COMPLETE", "CONTENT_LENGTH_MISMATCH_" + item["file"])
            raise RuntimeError("CONTENT_LENGTH_MISMATCH_" + item["file"])
        count = offset
        mode = "ab" if offset else "xb"
        try:
            with part.open(mode) as stream:
                for chunk in response.iter_content(1024 * 1024):
                    if chunk:
                        stream.write(chunk)
                        count += len(chunk)
            response.close()
            if count != item["bytes_expected"]:
                raise RuntimeError(
                    f"SIZE_MISMATCH_{item['file']}_{count}_{item['bytes_expected']}"
                )
            root_objects = inspect_hdf5(part)
            checksum = sha256(part)
            if target.exists():
                raise RuntimeError("REFUSE_TARGET_OVERWRITE_" + item["file"])
            part.replace(target)
            verified[item["file"]] = {
                **item,
                "bytes": count,
                "sha256": checksum,
                "hdf5_open_ok": True,
                "root_objects": root_objects,
                "status": "VERIFIED",
            }
            save("IN_PROGRESS")
            print(
                "CLDMSK_VERIFIED",
                index,
                "/",
                len(selected),
                item["product"],
                item["file"],
                count,
                "sample_rows",
                item["residual_sample_rows"],
                "free_GiB",
                round(shutil.disk_usage(ROOT).free / 1024**3, 3),
                flush=True,
            )
        except Exception as exc:
            response.close()
            save("PARTIALLY_COMPLETE", str(exc))
            raise

    status = (
        "COMPLETE_VERIFIED" if len(verified) == len(selected) else "PARTIALLY_COMPLETE"
    )
    save(status)
    print(
        json.dumps(
            {
                "status": status,
                "verified_files": len(verified),
                "verified_sample_rows": sum(
                    x["residual_sample_rows"] for x in verified.values()
                ),
                "verified_bytes": sum(x["bytes"] for x in verified.values()),
                "free_GiB": round(shutil.disk_usage(ROOT).free / 1024**3, 3),
                "manifest": str(MANIFEST),
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
