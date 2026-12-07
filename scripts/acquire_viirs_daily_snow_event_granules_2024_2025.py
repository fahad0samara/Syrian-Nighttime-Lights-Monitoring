from __future__ import annotations

import hashlib
import json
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
OUT = ROOT / "data/raw/viirs_snow_event_daily_2024_2025"
REPORT = OUT / "acquisition_report.json"
CMR = "https://cmr.earthdata.nasa.gov/search/granules.json"
EVENTS = {"2024-02-09": "2024040", "2025-02-08": "2025039"}
PRODUCTS = ("VJ146A1", "VNP46A1", "VJ146A2", "VNP46A2")
TILES = ("h21v05", "h22v05")
CHUNK = 1024 * 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_token() -> str:
    values = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        item = line.strip()
        if item and not item.startswith("#") and "=" in item:
            key, value = item.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    token = values.get("EARTHDATA_TOKEN", "")
    if not token:
        raise RuntimeError("EARTHDATA_TOKEN is not configured")
    return token


def discover() -> list[dict]:
    found = []
    for event_date, doy in EVENTS.items():
        params = {
            "temporal": f"{event_date}T00:00:00Z,{event_date}T23:59:59Z",
            "bounding_box": "35,32,43,38",
            "page_size": 200,
        }
        for product in PRODUCTS:
            response = requests.get(
                CMR, params={"short_name": product, **params}, timeout=60
            )
            response.raise_for_status()
            entries = response.json()["feed"]["entry"]
            for tile in TILES:
                matches = [
                    entry
                    for entry in entries
                    if f".A{doy}." in entry.get("producer_granule_id", "")
                    and f".{tile}." in entry.get("producer_granule_id", "")
                ]
                if len(matches) != 1:
                    raise RuntimeError(
                        f"Expected one CMR granule: {event_date} {product} {tile}; "
                        f"found {len(matches)}"
                    )
                entry = matches[0]
                links = [
                    link["href"]
                    for link in entry.get("links", [])
                    if link.get("rel", "").endswith("/data#")
                    and not link.get("inherited")
                    and link.get("type") == "application/x-hdf5"
                ]
                if len(links) != 1:
                    raise RuntimeError(f"Expected one HDF5 link: {entry['title']}")
                found.append(
                    {
                        "event_valid_date": event_date,
                        "viirs_product_date_doy": doy,
                        "product": product,
                        "tile": tile,
                        "producer_granule_id": entry["producer_granule_id"],
                        "cmr_granule_id": entry["id"],
                        "cmr_collection_id": entry["collection_concept_id"],
                        "cmr_time_start": entry.get("time_start"),
                        "cmr_time_end": entry.get("time_end"),
                        "url": links[0],
                    }
                )
    if len(found) != 16:
        raise RuntimeError(f"Expected 16 event granules, found {len(found)}")
    return found


def download(item: dict, token: str) -> dict:
    name = item["producer_granule_id"]
    target = OUT / name
    sidecar = OUT / f"{name}.metadata.json"
    part = target.with_suffix(target.suffix + ".part")
    side_part = sidecar.with_suffix(sidecar.suffix + ".part")
    if any(path.exists() for path in (target, sidecar, part, side_part)):
        return {"status": "conflict_existing", "file": name}
    headers = {"Authorization": f"Bearer {token}"}
    try:
        head = requests.head(
            item["url"], headers=headers, allow_redirects=True, timeout=60
        )
        head.raise_for_status()
        length = int(head.headers.get("Content-Length", "0") or 0)
        if length <= 0 or "cloudfront.net" not in (urlparse(head.url).hostname or ""):
            raise RuntimeError("HEAD did not resolve to a sized CloudFront object")
        response = requests.get(
            item["url"], headers=headers, allow_redirects=True, stream=True, timeout=180
        )
        response.raise_for_status()
        host = urlparse(response.url).hostname or ""
        if "cloudfront.net" not in host:
            raise RuntimeError("GET did not resolve to CloudFront")
        with part.open("xb") as stream:
            for chunk in response.iter_content(chunk_size=CHUNK):
                if chunk:
                    stream.write(chunk)
        size = part.stat().st_size
        with part.open("rb") as stream:
            signature = stream.read(8)
        if size != length or signature != bytes.fromhex("894844460d0a1a0a"):
            raise RuntimeError(
                f"Integrity precheck failed: size={size}/{length}, "
                f"signature={signature.hex()}"
            )
        digest = sha256_file(part)
        metadata = {
            **item,
            "size_bytes": size,
            "sha256": digest,
            "hdf5_signature": signature.hex(),
            "http_status": response.status_code,
            "final_host": host,
            "downloaded_utc": datetime.now(timezone.utc).isoformat(),
            "existing_earthdata_token_used": True,
            "terms_or_eula_accepted": False,
            "raw_existing_inputs_modified": False,
            "production_outputs_modified": False,
        }
        side_part.write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        promote_file_no_overwrite(part, target)
        promote_file_no_overwrite(side_part, sidecar)
        return {
            "status": "downloaded",
            "file": name,
            "size_bytes": size,
            "sha256": digest,
        }
    except Exception as exc:
        for path in (part, side_part):
            if path.exists():
                path.unlink()
        return {
            "status": "failed",
            "file": name,
            "error": f"{type(exc).__name__}: {exc}",
        }


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing existing evidence directory: {OUT}")
    OUT.mkdir(parents=True, exist_ok=False)
    token = load_token()
    items = discover()
    results = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(download, item, token) for item in items]
        for future in as_completed(futures):
            results.append(future.result())
    results.sort(key=lambda row: row["file"])
    report = {
        "scope": "Daily VIIRS A1/A2 granules for Sentinel-2/IMS snow events",
        "event_dates": list(EVENTS),
        "products": list(PRODUCTS),
        "tiles": list(TILES),
        "expected": len(items),
        "downloaded": sum(row["status"] == "downloaded" for row in results),
        "failed": sum(row["status"] == "failed" for row in results),
        "conflicts": sum(row["status"] == "conflict_existing" for row in results),
        "results": results,
        "existing_earthdata_token_used": True,
        "terms_or_eula_accepted": False,
        "raw_existing_inputs_modified": False,
        "production_outputs_modified": False,
    }
    REPORT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {key: value for key, value in report.items() if key != "results"}, indent=2
        )
    )
    for row in results:
        print(json.dumps(row, ensure_ascii=False), flush=True)
    if report["failed"] or report["conflicts"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
