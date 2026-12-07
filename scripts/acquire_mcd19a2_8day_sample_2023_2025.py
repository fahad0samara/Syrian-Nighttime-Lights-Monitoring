from __future__ import annotations

import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

try:
    from .safe_acquisition_io import promote_file_no_overwrite
except ImportError:
    from safe_acquisition_io import promote_file_no_overwrite

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
INVENTORY = ROOT / "data" / "readiness" / "project_closure_2026_11" / "mcd19a2_8day_sample_cmr_inventory_2023_2025.json"
OUT_DIR = ROOT / "data" / "raw" / "aerosol" / "mcd19a2_8day_sample_2023_2025"
REPORT = OUT_DIR / "acquisition_report.json"
MAX_WORKERS = 4
RETRIES = 3
CHUNK = 1024 * 1024


def load_token() -> str:
    if not ENV_FILE.is_file():
        raise SystemExit("Project .env file is missing; no token was read.")
    values = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    token = values.get("EARTHDATA_TOKEN", "")
    if not token:
        raise SystemExit("EARTHDATA_TOKEN is not configured.")
    return token


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_inventory():
    if not INVENTORY.is_file():
        raise SystemExit(f"CMR inventory is missing: {INVENTORY}")
    data = json.loads(INVENTORY.read_text(encoding="utf-8"))
    if data.get("product") != "MCD19A2 C6.1":
        raise SystemExit("Unexpected product in CMR inventory.")
    if data.get("missing") or data.get("duplicates"):
        raise SystemExit("CMR inventory has missing or duplicate granules; refusing bulk acquisition.")
    granules = data.get("granules", [])
    expected = int(data.get("expected_granules", 0))
    if len(granules) != expected or expected != 232:
        raise SystemExit(f"Expected 232 selected granules, found {len(granules)}.")
    for item in granules:
        if item.get("tile") not in ("h20v05", "h21v05"):
            raise SystemExit(f"Unexpected tile in inventory: {item.get('tile')}")
        if len(item.get("links", [])) != 1:
            raise SystemExit(f"Expected one protected data link for {item.get('title')}")
    return data


def download_one(item: dict, token: str) -> dict:
    title = item["title"]
    target = OUT_DIR / f"{title}.hdf"
    metadata_path = OUT_DIR / f"{title}.metadata.json"
    part_path = target.with_suffix(target.suffix + ".part")
    metadata_part = metadata_path.with_suffix(metadata_path.suffix + ".part")
    source_url = item["links"][0]

    if target.exists() and metadata_path.exists() and not part_path.exists():
        try:
            old = json.loads(metadata_path.read_text(encoding="utf-8"))
            if old.get("sha256") == sha256_file(target) and old.get("downloaded_size_bytes") == target.stat().st_size:
                return {"status": "skipped_verified", "title": title, "size_bytes": target.stat().st_size}
        except Exception:
            pass
        return {"status": "conflict_existing_mismatch", "title": title}
    if target.exists() or metadata_path.exists() or part_path.exists() or metadata_part.exists():
        return {"status": "conflict_existing_or_partial", "title": title}

    headers = {"Authorization": f"Bearer {token}"}
    last_error = None
    for attempt in range(1, RETRIES + 1):
        try:
            head = requests.head(source_url, headers=headers, allow_redirects=True, timeout=60)
            if head.status_code != 200:
                raise RuntimeError(f"HEAD HTTP {head.status_code}")
            head_host = urlparse(head.url).hostname or ""
            head_type = head.headers.get("Content-Type", "").lower()
            content_length = int(head.headers.get("Content-Length", "0") or 0)
            if "cloudfront.net" not in head_host or "text/html" in head_type or content_length <= 0:
                raise RuntimeError("HEAD did not resolve to a binary CloudFront object")

            response = requests.get(
                source_url, headers=headers, allow_redirects=True, stream=True, timeout=120
            )
            if response.status_code != 200:
                raise RuntimeError(f"GET HTTP {response.status_code}")
            final_host = urlparse(response.url).hostname or ""
            response_type = response.headers.get("Content-Type", "").lower()
            if "cloudfront.net" not in final_host or "text/html" in response_type:
                raise RuntimeError("GET response was not a binary CloudFront object")

            with part_path.open("xb") as stream:
                for chunk in response.iter_content(chunk_size=CHUNK):
                    if chunk:
                        stream.write(chunk)
            size = part_path.stat().st_size
            with part_path.open("rb") as stream:
                signature = stream.read(4)
            if size != content_length:
                raise RuntimeError(f"Size mismatch: {size} != {content_length}")
            if signature != bytes.fromhex("0e031301"):
                raise RuntimeError(f"Unexpected HDF4 signature {signature.hex()}")
            digest = sha256_file(part_path)

            metadata = {
                "product": "MCD19A2",
                "collection": "061",
                "dataset_doi": "10.5067/MODIS/MCD19A2.061",
                "date": item["date"],
                "tile": item["tile"],
                "cmr_granule_title": title,
                "cmr_granule_ur": item.get("granule_ur"),
                "source_url_without_signed_redirect": source_url,
                "cmr_production_date": item.get("production_date"),
                "expected_granule_size_mb_from_cmr": item.get("size_mb"),
                "head_http_status": head.status_code,
                "download_http_status": response.status_code,
                "download_final_host": final_host,
                "download_redirect_count": len(response.history),
                "content_type": response_type,
                "content_length_bytes": content_length,
                "downloaded_size_bytes": size,
                "sha256": digest,
                "hdf4_signature": signature.hex(),
                "downloaded_utc": datetime.now(timezone.utc).isoformat(),
                "existing_earthdata_token_used": True,
                "new_account_created": False,
                "license_or_terms_accepted_by_assistant": False,
                "license_acceptance_gate_encountered": False,
                "raw_vnp46a3_modified": False,
                "historical_production_outputs_modified": False,
                "note": "Systematic 4-date-per-month aerosol sampling for exploratory dust residual assessment; not independent ground truth.",
                "file": str(target.relative_to(ROOT)),
            }
            metadata_part.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
            promote_file_no_overwrite(part_path, target)
            promote_file_no_overwrite(metadata_part, metadata_path)
            return {"status": "downloaded", "title": title, "size_bytes": size, "sha256": digest}
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            for p in (part_path, metadata_part):
                if p.exists():
                    try:
                        p.unlink()
                    except OSError:
                        pass
            if attempt < RETRIES:
                time.sleep(attempt * 2)
    return {"status": "failed", "title": title, "error": last_error}


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    inventory = read_inventory()
    token = load_token()
    items = inventory["granules"]
    results = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(download_one, item, token): item for item in items}
        for index, future in enumerate(as_completed(futures), start=1):
            result = future.result()
            results.append(result)
            if index % 20 == 0:
                print(f"COMPLETED {index}/{len(items)}", flush=True)

    results.sort(key=lambda x: x["title"])
    downloaded = [r for r in results if r["status"] == "downloaded"]
    skipped = [r for r in results if r["status"] == "skipped_verified"]
    failed = [r for r in results if r["status"] == "failed"]
    conflicts = [r for r in results if r["status"].startswith("conflict")]
    report = {
        "product": "MCD19A2 C6.1",
        "period": inventory["period"],
        "sampling_rule": inventory["sampling_rule"],
        "expected_granules": len(items),
        "downloaded": len(downloaded),
        "skipped_verified": len(skipped),
        "failed": len(failed),
        "conflicts": len(conflicts),
        "bytes_downloaded_this_run": sum(r.get("size_bytes", 0) for r in downloaded),
        "bytes_total_verified": sum(r.get("size_bytes", 0) for r in downloaded + skipped),
        "results": results,
        "license_or_terms_accepted_by_assistant": False,
        "new_account_created": False,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "expected": report["expected_granules"],
        "downloaded": report["downloaded"],
        "skipped_verified": report["skipped_verified"],
        "failed": report["failed"],
        "conflicts": report["conflicts"],
        "bytes_downloaded_this_run": report["bytes_downloaded_this_run"],
        "report": str(REPORT.relative_to(ROOT)),
    }, ensure_ascii=False, indent=2), flush=True)
    if failed or conflicts:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
