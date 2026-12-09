"""Acquire public VCM and moderate-resolution geolocation inputs referenced by A1.

The acquisition is limited to the 17 DNB source swaths used by Syria cells
during 2026-10-17 through 2026-10-20. Files are atomically downloaded and
verified before publication. No existing file is overwritten.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import h5py
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/new_study_2026"
A1_ROOT = RAW / "upstream_a1_daily"
SELECTION = (
    ROOT
    / "outputs/new_study_2026/A1_UPSTREAM_DNB_GEOLOCATION_SWATHS_USED_IN_SYRIA_OCT17_20.json"
)
BASE = RAW / "upstream_cloudmask_inputs"
MANIFEST = BASE / "A1_CLOUDMASK_MOD_GEO_ACQUISITION_MANIFEST_OCT17_20.json"
SAFETY_FLOOR = 1_500_000_000
SIGNATURE = bytes.fromhex("894844460d0a1a0a")
LOCK = threading.Lock()
DAYS = ("290", "291", "292", "293")


def decode_list(value: object, separator: str) -> list[str]:
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    return [
        item.rsplit("/", 1)[-1].strip()
        for item in str(value).split(separator)
        if item.strip()
    ]


def acquisition_key(name: str) -> tuple[str, str]:
    match = re.search(r"\.A(\d{7})\.(?:h\d{2}v\d{2}\.)?(\d{4})\.", name)
    if not match:
        raise ValueError(f"cannot parse acquisition key: {name}")
    return match.groups()


def load_token() -> str:
    env_path = ROOT / ".env"
    if not env_path.is_file():
        raise RuntimeError(".env not found")
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        if line.strip().startswith("EARTHDATA_TOKEN="):
            token = line.split("=", 1)[1].strip().strip('"').strip("'")
            if token:
                return token
    raise RuntimeError("EARTHDATA_TOKEN missing")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_file(row: dict, target: Path) -> dict:
    if target.stat().st_size != int(row["bytes"]):
        raise RuntimeError(f"existing file size mismatch: {row['file']}")
    with target.open("rb") as stream:
        if stream.read(8) != SIGNATURE:
            raise RuntimeError(f"existing HDF5 signature mismatch: {row['file']}")
    with h5py.File(target, "r") as h5:
        objects = list(h5.keys())
        if not objects:
            raise RuntimeError(f"empty HDF5 object tree: {row['file']}")
    return {
        **row,
        "sha256": sha256(target),
        "hdf5_open_ok": True,
        "root_objects": objects,
        "status": "VERIFIED",
    }


def discover_mappings() -> tuple[list[dict], list[dict]]:
    selected_data = json.loads(SELECTION.read_text(encoding="utf-8"))
    selected_names = {
        row.get("geolocation_swath", row.get("file")) for row in selected_data["swaths"]
    }
    a1_files = sorted(
        path
        for path in A1_ROOT.rglob("*.h5")
        if any(f"A2026{doy}" in path.name for doy in DAYS)
    )
    mappings: dict[str, dict] = {}
    uses = []
    for a1_path in a1_files:
        with h5py.File(a1_path, "r") as a1:
            geo = decode_list(a1.attrs.get("InputPointer_DNB", b""), ":")
            l2g = decode_list(a1.attrs.get("InputPointer_L2G_DNB", b""), ":")
            ptdn = decode_list(a1.attrs.get("InputPointer_L2G_PNTR", b""), ":")
            angles = decode_list(a1.attrs.get("InputPointer_L2G_Ang", b""), ":")
            cloud = decode_list(a1.attrs.get("InputPointer_CM", b""), ":")
            upstream = decode_list(a1.attrs.get("InputPointer", b""), ",")
            use_cm = str(a1.attrs.get("useCM", "")).strip()
            if isinstance(a1.attrs.get("useCM", ""), bytes):
                use_cm = a1.attrs["useCM"].decode(errors="replace").strip()
            cm_fill = a1.attrs.get("CMfill", "")
            if isinstance(cm_fill, bytes):
                cm_fill = cm_fill.decode(errors="replace").strip()
            else:
                cm_fill = str(cm_fill).strip()
            if use_cm != "Yes" or cm_fill != "No":
                raise RuntimeError(
                    f"unexpected cloud-mask processing flags in {a1_path.name}: "
                    f"useCM={use_cm}, CMfill={cm_fill}"
                )
            if not (len(geo) == len(l2g) == len(ptdn) == len(angles) == len(cloud)):
                raise RuntimeError(f"input-pointer lengths differ in {a1_path.name}")
            upstream_vcm = [
                name for name in upstream if name.startswith(("VNP35_L2.", "VJ135_L2."))
            ]
            upstream_modgeo = [
                name for name in upstream if name.startswith(("VNP03MOD.", "VJ103MOD."))
            ]
            for index, geo_name in enumerate(geo):
                keys = [
                    acquisition_key(geo_name),
                    acquisition_key(l2g[index]),
                    acquisition_key(ptdn[index]),
                    acquisition_key(angles[index]),
                    acquisition_key(cloud[index]),
                ]
                if len(set(keys)) != 1:
                    raise RuntimeError(
                        f"index/time mismatch in {a1_path.name} pointer {index}: {keys}"
                    )
                if geo_name not in selected_names:
                    continue
                platform = "VNP" if geo_name.startswith("VNP03DNB.") else "VJ"
                vcm_product = "VNP35_L2" if platform == "VNP" else "VJ135_L2"
                modgeo_product = "VNP03MOD" if platform == "VNP" else "VJ103MOD"
                key = acquisition_key(geo_name)
                vcm_hits = [
                    name
                    for name in upstream_vcm
                    if name.startswith(vcm_product + ".")
                    and acquisition_key(name) == key
                ]
                modgeo_hits = [
                    name
                    for name in upstream_modgeo
                    if name.startswith(modgeo_product + ".")
                    and acquisition_key(name) == key
                ]
                if len(vcm_hits) != 1 or len(modgeo_hits) != 1:
                    raise RuntimeError(
                        f"{geo_name}: expected one matching VCM and MOD geolocation; "
                        f"got {vcm_hits} and {modgeo_hits}"
                    )
                vcm_name = vcm_hits[0]
                modgeo_name = modgeo_hits[0]
                mapping = {
                    "dnb_geolocation": geo_name,
                    "vcm_file": vcm_name,
                    "mod_geolocation_file": modgeo_name,
                    "a1_uses": [],
                }
                existing = mappings.get(geo_name)
                if existing and any(
                    existing[field] != mapping[field]
                    for field in ("vcm_file", "mod_geolocation_file")
                ):
                    raise RuntimeError(
                        f"inconsistent public-source mapping for {geo_name}"
                    )
                mappings.setdefault(geo_name, mapping)["a1_uses"].append(
                    {
                        "a1_file": a1_path.name,
                        "granule_index": index,
                        "l2g_dnb_input": l2g[index],
                        "l2g_cloud_mask_intermediate": cloud[index],
                        "l2g_angles_intermediate": angles[index],
                        "l2g_pointer_intermediate": ptdn[index],
                    }
                )
                uses.append(
                    {
                        "a1_file": a1_path.name,
                        "granule_index": index,
                        "geo_file": geo_name,
                        "l2g_file": l2g[index],
                        "cm_file": cloud[index],
                        "angles_file": angles[index],
                        "ptdn_file": ptdn[index],
                        "vcm_file": vcm_name,
                        "modgeo_file": modgeo_name,
                    }
                )
    if len(mappings) != 17 or set(mappings) != selected_names:
        raise RuntimeError(
            f"selected DNB swath reconciliation failed: {len(mappings)} != 17"
        )

    files = []
    for mapping in mappings.values():
        for product_key, file_key, archive_set in (
            ("vcm", "vcm_file", 5200),
            (
                "mod_geolocation",
                "mod_geolocation_file",
                5200
                if mapping["mod_geolocation_file"].startswith("VNP03MOD.")
                else 5201,
            ),
        ):
            filename = mapping[file_key]
            product = filename.split(".", 1)[0]
            doy_match = re.search(r"\.A(\d{7})\.", filename)
            if not doy_match:
                raise RuntimeError(f"cannot parse year/day from {filename}")
            year_doy = doy_match.group(1)
            files.append(
                {
                    "role": product_key,
                    "product": product,
                    "archive_set": archive_set,
                    "year": year_doy[:4],
                    "doy": year_doy[4:],
                    "file": filename,
                    "url": (
                        "https://ladsweb.modaps.eosdis.nasa.gov/archive/allData/"
                        f"{archive_set}/{product}/{year_doy[:4]}/{year_doy[4:]}/{filename}"
                    ),
                }
            )
    by_name = {row["file"]: row for row in files}
    if len(by_name) != 34 or len(files) != 34:
        raise RuntimeError(f"expected 34 unique ancillary files, got {len(by_name)}")
    return list(mappings.values()), list(by_name.values())


def preflight(row: dict, headers: dict) -> dict:
    response = requests.head(
        row["url"],
        headers=headers,
        allow_redirects=True,
        timeout=(30, 60),
    )
    try:
        if response.status_code != 200:
            raise RuntimeError(f"HTTP_{response.status_code}_{row['file']}")
        if (
            "ladsweb.modaps.eosdis.nasa.gov" not in response.url
            or "oauth/authorize" in response.url
        ):
            raise RuntimeError(f"AUTH_REDIRECT_{row['file']}")
        length = response.headers.get("Content-Length")
        if not length or int(length) <= 0:
            raise RuntimeError(f"MISSING_CONTENT_LENGTH_{row['file']}")
        return {**row, "bytes": int(length), "head_status": response.status_code}
    finally:
        response.close()


def download(row: dict, headers: dict, target_root: Path) -> dict:
    target = target_root / row["product"] / row["year"] / row["doy"] / row["file"]
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        return verify_file(row, target)
    part = target.with_name(target.name + ".part")
    expected = int(row["bytes"])
    offset = part.stat().st_size if part.exists() else 0
    if offset > expected:
        raise RuntimeError(f"partial file larger than expected: {row['file']}")
    request_headers = headers.copy()
    if offset:
        request_headers["Range"] = f"bytes={offset}-"
    last_error = None
    for attempt in range(3):
        response = None
        try:
            response = requests.get(
                row["url"],
                headers=request_headers,
                stream=True,
                allow_redirects=True,
                timeout=(30, 180),
            )
            expected_status = 206 if offset else 200
            if response.status_code != expected_status:
                raise RuntimeError(f"HTTP_{response.status_code}_{row['file']}")
            if (
                "ladsweb.modaps.eosdis.nasa.gov" not in response.url
                or "oauth/authorize" in response.url
            ):
                raise RuntimeError(f"AUTH_REDIRECT_{row['file']}")
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) != expected - offset:
                raise RuntimeError(f"CONTENT_LENGTH_MISMATCH_{row['file']}")
            count = offset
            with part.open("ab" if offset else "wb") as stream:
                for chunk in response.iter_content(1024 * 1024):
                    if chunk:
                        stream.write(chunk)
                        count += len(chunk)
            response.close()
            if count != expected:
                raise RuntimeError(f"SIZE_MISMATCH_{row['file']}_{count}_{expected}")
            with part.open("rb") as stream:
                if stream.read(8) != SIGNATURE:
                    raise RuntimeError(f"HDF5_SIGNATURE_FAIL_{row['file']}")
            with h5py.File(part, "r") as h5:
                objects = list(h5.keys())
                if not objects:
                    raise RuntimeError(f"HDF5_EMPTY_{row['file']}")
            result = {
                **row,
                "bytes": count,
                "sha256": sha256(part),
                "hdf5_open_ok": True,
                "root_objects": objects,
                "status": "VERIFIED",
            }
            if target.exists():
                raise RuntimeError(f"REFUSE_OVERWRITE_{row['file']}")
            part.replace(target)
            return result
        except Exception as exc:
            last_error = str(exc)
            if response is not None:
                response.close()
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(last_error or f"download failed: {row['file']}")


def main() -> None:
    mappings, rows = discover_mappings()
    token = load_token()
    headers = {
        "Authorization": "Bearer " + token,
        "X-Requested-With": "XMLHttpRequest",
    }
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {executor.submit(preflight, row, headers): row for row in rows}
        preflight_rows = []
        errors = []
        for future in as_completed(futures):
            try:
                preflight_rows.append(future.result())
            except Exception as exc:
                errors.append({"file": futures[future]["file"], "error": str(exc)})
    if errors:
        raise RuntimeError("preflight failed: " + json.dumps(errors))
    preflight_rows.sort(key=lambda row: (row["product"], row["file"]))
    done = {}
    pending = []
    for row in preflight_rows:
        target = BASE / row["product"] / row["year"] / row["doy"] / row["file"]
        if target.exists():
            done[row["file"]] = verify_file(row, target)
        else:
            pending.append(row)
    remaining = sum(
        int(row["bytes"])
        - (
            (BASE / row["product"] / row["year"] / row["doy"] / (row["file"] + ".part"))
            .stat()
            .st_size
            if (
                BASE
                / row["product"]
                / row["year"]
                / row["doy"]
                / (row["file"] + ".part")
            ).exists()
            else 0
        )
        for row in pending
    )
    free = shutil.disk_usage(ROOT).free
    projected = free - remaining
    print(
        json.dumps(
            {
                "selected_dnb_swaths": len(mappings),
                "ancillary_files": len(preflight_rows),
                "verified_existing": len(done),
                "pending": len(pending),
                "download_bytes": remaining,
                "free_bytes": free,
                "projected_free_bytes": projected,
                "safety_floor_bytes": SAFETY_FLOOR,
                "safe_to_download": projected >= SAFETY_FLOOR,
            },
            indent=2,
        ),
        flush=True,
    )
    if projected < SAFETY_FLOOR:
        raise RuntimeError("DISK_SAFETY_FLOOR_BLOCKED")
    BASE.mkdir(parents=True, exist_ok=True)
    manifest = {
        "period": "2026-10-17_to_2026-10-20",
        "status": "IN_PROGRESS",
        "selected_dnb_swaths": len(mappings),
        "pointer_uses": sum(len(row["a1_uses"]) for row in mappings),
        "safety_floor_bytes": SAFETY_FLOOR,
        "source_swath_mappings": mappings,
        "files": [
            done.get(
                row["file"],
                {**row, "status": "PENDING"},
            )
            for row in preflight_rows
        ],
        "errors": [],
    }

    def save(status: str, failures: list | None = None) -> None:
        manifest["status"] = status
        manifest["files"] = [
            done.get(row["file"], {**row, "status": "PENDING"})
            for row in preflight_rows
        ]
        manifest["verified_files"] = len(done)
        manifest["verified_bytes"] = sum(int(item["bytes"]) for item in done.values())
        manifest["free_bytes_now"] = shutil.disk_usage(ROOT).free
        manifest["partial_files"] = [
            path.relative_to(ROOT).as_posix() for path in BASE.rglob("*.part")
        ]
        manifest["errors"] = failures or []
        temp = MANIFEST.with_name(MANIFEST.name + ".tmp")
        temp.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temp.replace(MANIFEST)

    save("IN_PROGRESS")
    failures = []
    with ThreadPoolExecutor(max_workers=1) as executor:
        futures = {
            executor.submit(download, row, headers, BASE): row for row in pending
        }
        for future in as_completed(futures):
            row = futures[future]
            try:
                result = future.result()
                with LOCK:
                    done[row["file"]] = result
                    save("IN_PROGRESS", failures)
                print(
                    "VERIFIED",
                    len(done),
                    "/",
                    len(preflight_rows),
                    row["product"],
                    row["file"],
                    result["bytes"],
                    "free_GiB",
                    round(shutil.disk_usage(ROOT).free / 1024**3, 3),
                    flush=True,
                )
            except Exception as exc:
                failures.append({"file": row["file"], "error": str(exc)})
                with LOCK:
                    save("PARTIALLY_COMPLETE", failures)
                print("FAILED", row["file"], str(exc), flush=True)
    status = (
        "COMPLETE_VERIFIED"
        if len(done) == len(preflight_rows) and not failures
        else "PARTIALLY_COMPLETE"
    )
    save(status, failures)
    print(
        json.dumps(
            {
                "status": status,
                "expected_files": len(preflight_rows),
                "verified_files": len(done),
                "verified_bytes": sum(int(item["bytes"]) for item in done.values()),
                "free_bytes_now": shutil.disk_usage(ROOT).free,
                "partial_files": manifest["partial_files"],
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
