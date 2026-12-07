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
OUT_DIR = ROOT / "data" / "raw" / "aerosol" / "merra2_pilot"
CMR_URL = "https://cmr.earthdata.nasa.gov/search/granules.json"
PRODUCT = "M2TMNXAER"
VERSION = "5.12.4"
MONTH = "202408"
EXPECTED_TITLE = f"{PRODUCT}.{VERSION}:MERRA2_400.tavgM_2d_aer_Nx.{MONTH}.nc4"
DATASET_DOI = "10.5067/FH9A0MLJPC7N"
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
        "version": VERSION,
        "temporal": "2024-08-01T00:00:00Z,2024-09-01T00:00:00Z",
        "bounding_box": "35,32,43,38",
        "page_size": 20,
    }
    catalog = requests.get(CMR_URL, params=params, timeout=45)
    catalog.raise_for_status()
    entries = catalog.json().get("feed", {}).get("entry", [])
    matches = [entry for entry in entries if entry.get("title") == EXPECTED_TITLE]
    if len(matches) != 1:
        raise SystemExit(
            f"Expected exactly one {EXPECTED_TITLE}; found {len(matches)}."
        )
    entry = matches[0]

    data_links = [
        link.get("href")
        for link in entry.get("links", [])
        if link.get("href")
        and link.get("rel", "").endswith("/data#")
        and link.get("href", "").startswith("https://data.gesdisc.earthdata.nasa.gov/")
    ]
    if len(data_links) != 1:
        raise SystemExit(f"Expected one GES DISC data link; found {len(data_links)}.")
    source_url = data_links[0]
    filename = source_url.rsplit("/", 1)[-1]
    target = OUT_DIR / filename
    metadata_path = OUT_DIR / f"{filename}.metadata.json"
    part_path = target.with_suffix(target.suffix + ".part")
    if target.exists() or metadata_path.exists() or part_path.exists():
        raise SystemExit(
            "Refusing to overwrite an existing MERRA-2 pilot file or evidence output."
        )

    head = requests.head(source_url, headers=headers, allow_redirects=True, timeout=60)
    if head.status_code != 200:
        raise SystemExit(
            f"Preflight HTTP {head.status_code}; no license or terms were accepted."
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
            "Preflight did not resolve to a binary object; possible login/terms gate. No download attempted."
        )

    response = requests.get(
        source_url, headers=headers, allow_redirects=True, stream=True, timeout=180
    )
    if response.status_code == 403:
        try:
            error = response.json().get("error_description", "")
        except ValueError:
            error = ""
        if "EULA Acceptance Failure" in error:
            raise SystemExit(
                "GES DISC requires EULA acceptance for this collection. "
                "Stopped without following the acceptance link or downloading data."
            )
    if response.status_code != 200:
        raise SystemExit(
            f"Download HTTP {response.status_code}; no license or terms were accepted."
        )
    final_host = urlparse(response.url).hostname or ""
    response_type = response.headers.get("Content-Type", "").lower()
    if "cloudfront.net" not in final_host or "text/html" in response_type:
        raise SystemExit(
            "Download response was not a binary object; no terms were accepted."
        )

    try:
        with part_path.open("xb") as stream:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    stream.write(chunk)
        size = part_path.stat().st_size
        with part_path.open("rb") as stream:
            signature = stream.read(8)
        if size != content_length:
            raise ValueError(
                f"Downloaded size {size} does not match Content-Length {content_length}."
            )
        if signature != bytes.fromhex("894844460d0a1a0a"):
            raise ValueError(f"Unexpected NetCDF4/HDF5 signature: {signature.hex()}.")
        digest = sha256_file(part_path)
        promote_file_no_overwrite(part_path, target)
    except Exception:
        if part_path.exists():
            part_path.unlink()
        raise

    metadata = {
        "product": PRODUCT,
        "collection": VERSION,
        "dataset_doi": DATASET_DOI,
        "license_url": LICENSE_URL,
        "month": "2024-08",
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
        "netcdf4_hdf5_signature": signature.hex(),
        "downloaded_utc": datetime.now(timezone.utc).isoformat(),
        "existing_earthdata_token_used": True,
        "new_account_created": False,
        "license_or_terms_accepted_by_assistant": False,
        "license_acceptance_gate_encountered": False,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
        "note": "Single-month reanalysis aerosol pilot only; not a satellite observation or validated dust correction.",
        "file": str(target.relative_to(ROOT)),
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "downloaded": True,
                "file": str(target.relative_to(ROOT)),
                "size_bytes": size,
                "sha256": digest,
                "signature": signature.hex(),
                "license_gate_encountered": False,
                "terms_accepted": False,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
