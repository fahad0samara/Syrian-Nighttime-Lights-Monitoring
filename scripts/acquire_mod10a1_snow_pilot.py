from __future__ import annotations

import hashlib
import json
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
OUT_DIR = ROOT / "data" / "raw" / "snow" / "mod10a1_pilot"
CMR_URL = "https://cmr.earthdata.nasa.gov/search/granules.json"
PRODUCT = "MOD10A1"
DOY = "2024044"
DATE = "2024-02-13"
VERSION = "061"
TILES = ("h20v05", "h21v05")
DOI = "10.5067/MODIS/MOD10A1.061"
LICENSE_URL = "https://www.usa.gov/government-works"


def load_token() -> str:
    if not ENV_FILE.is_file():
        raise SystemExit("Project .env file is missing; no token was read.")
    values = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    token = values.get("EARTHDATA_TOKEN", "")
    if not token:
        raise SystemExit(
            "EARTHDATA_TOKEN is not configured; no account or token was created."
        )
    return token


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    token = load_token()
    headers = {"Authorization": f"Bearer {token}"}
    params = {
        "short_name": PRODUCT,
        "temporal": f"{DATE}T00:00:00Z,{DATE}T23:59:59Z",
        "bounding_box": "35,32,43,38",
        "page_size": 100,
    }
    catalog = requests.get(CMR_URL, params=params, timeout=45)
    catalog.raise_for_status()
    entries = catalog.json().get("feed", {}).get("entry", [])
    downloaded = []
    for tile in TILES:
        prefix = f"{PRODUCT}.A{DOY}.{tile}.{VERSION}."
        matches = [
            entry for entry in entries if entry.get("title", "").startswith(prefix)
        ]
        if len(matches) != 1:
            raise SystemExit(f"Expected one {prefix} granule; found {len(matches)}.")
        entry = matches[0]
        data_links = [
            link.get("href")
            for link in entry.get("links", [])
            if link.get("href")
            and link.get("rel", "").endswith("/data#")
            and link.get("href", "").startswith(
                "https://data.nsidc.earthdatacloud.nasa.gov/nsidc-cumulus-prod-protected/"
            )
        ]
        if len(data_links) != 1:
            raise SystemExit(
                f"Expected one NSIDC DAAC data link for {tile}; found {len(data_links)}."
            )
        source_url = data_links[0]
        filename = entry["title"]
        target = OUT_DIR / filename
        metadata_path = OUT_DIR / f"{entry['title']}.metadata.json"
        part_path = target.with_suffix(target.suffix + ".part")
        if target.exists() or metadata_path.exists() or part_path.exists():
            raise SystemExit(
                f"Refusing to overwrite existing pilot evidence: {filename}"
            )

        head = requests.head(
            source_url, headers=headers, allow_redirects=True, timeout=45
        )
        if head.status_code != 200:
            raise SystemExit(
                f"{tile} preflight HTTP {head.status_code}; no license or terms were accepted."
            )
        head_host = urlparse(head.url).hostname or ""
        content_type = head.headers.get("Content-Type", "").lower()
        content_length = int(head.headers.get("Content-Length", "0") or 0)
        if (
            "cloudfront.net" not in head_host
            or "text/html" in content_type
            or content_length <= 0
        ):
            raise SystemExit(
                f"{tile} preflight did not resolve to a binary data object; possible login/terms gate. "
                "No download attempted."
            )

        response = requests.get(
            source_url, headers=headers, allow_redirects=True, stream=True, timeout=120
        )
        if response.status_code == 403:
            try:
                error = response.json().get("error_description", "")
            except ValueError:
                error = ""
            if "EULA Acceptance Failure" in error:
                raise SystemExit(
                    f"{tile} requires EULA acceptance. Stopped without following the acceptance link."
                )
        if response.status_code != 200:
            raise SystemExit(
                f"{tile} download HTTP {response.status_code}; no license or terms were accepted."
            )
        final_host = urlparse(response.url).hostname or ""
        response_type = response.headers.get("Content-Type", "").lower()
        if "cloudfront.net" not in final_host or "text/html" in response_type:
            raise SystemExit(
                f"{tile} response is not a binary object; no terms were accepted."
            )

        try:
            with part_path.open("xb") as stream:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        stream.write(chunk)
            size = part_path.stat().st_size
            with part_path.open("rb") as stream:
                signature = stream.read(4)
            if size != content_length:
                raise ValueError(
                    f"{tile} size {size} does not match Content-Length {content_length}."
                )
            if signature != bytes.fromhex("0e031301"):
                raise ValueError(f"{tile} unexpected HDF4 signature {signature.hex()}.")
            digest = sha256_file(part_path)
            promote_file_no_overwrite(part_path, target)
        except Exception:
            if part_path.exists():
                part_path.unlink()
            raise

        metadata = {
            "product": PRODUCT,
            "collection": VERSION,
            "dataset_doi": DOI,
            "license_url": LICENSE_URL,
            "observation_date": DATE,
            "tile": tile,
            "cmr_granule_title": entry.get("title"),
            "cmr_granule_ur": entry.get("granule_ur"),
            "source_url_without_signed_redirect": source_url,
            "cmr_http_status": catalog.status_code,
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
            "file": str(target.relative_to(ROOT)),
        }
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        downloaded.append(
            {
                "tile": tile,
                "file": str(target.relative_to(ROOT)),
                "size_bytes": size,
                "sha256": digest,
            }
        )

    print(
        json.dumps(
            {
                "downloaded": downloaded,
                "terms_accepted": False,
                "new_account_created": False,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
