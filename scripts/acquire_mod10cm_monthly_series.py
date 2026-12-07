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
PILOT_DIR = ROOT / "data" / "raw" / "snow" / "mod10cm_pilot"
OUT_DIR = ROOT / "data" / "raw" / "snow" / "mod10cm_monthly_2023_2025"
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"
SERIES_MANIFEST = OUT_DIR / "series_manifest.json"
REPORT = BASE / "mod10cm_monthly_series_acquisition.json"
CMR_URL = "https://cmr.earthdata.nasa.gov/search/granules.json"
PRODUCT = "MOD10CM"
VERSION = "061"
DOI = "10.5067/MODIS/MOD10CM.061"
LICENSE_URL = "https://www.usa.gov/government-works"
START_MONTH = (2023, 1)
END_MONTH = (2025, 5)


def expected_months() -> list[str]:
    return [
        f"{year:04d}-{month:02d}"
        for year in range(START_MONTH[0], END_MONTH[0] + 1)
        for month in range(1, 13)
        if (year, month) >= START_MONTH and (year, month) <= END_MONTH
    ]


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


def data_link(entry: dict) -> str:
    links = [
        link.get("href")
        for link in entry.get("links", [])
        if link.get("href")
        and link.get("rel", "").endswith("/data#")
        and link.get("href", "").startswith(
            "https://data.nsidc.earthdatacloud.nasa.gov/nsidc-cumulus-prod-protected/"
        )
    ]
    if len(links) != 1:
        raise RuntimeError(
            f"Expected one NSIDC data link for {entry.get('title')}; found {len(links)}."
        )
    return links[0]


def verify_existing(path: Path, metadata_path: Path, entry: dict) -> dict:
    if not path.is_file() or not metadata_path.is_file():
        raise RuntimeError(f"Incomplete pre-existing granule pair: {path.name}")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    digest = sha256_file(path)
    if digest != metadata.get("sha256") or path.stat().st_size != metadata.get(
        "downloaded_size_bytes"
    ):
        raise RuntimeError(
            f"Existing granule failed hash/size verification: {path.name}"
        )
    if metadata.get("cmr_granule_title") != entry.get("title"):
        raise RuntimeError(f"Existing metadata granule title mismatch: {path.name}")
    return {
        "month": entry["time_start"][:7],
        "granule_title": entry["title"],
        "file": str(path.relative_to(ROOT)),
        "metadata": str(metadata_path.relative_to(ROOT)),
        "size_bytes": path.stat().st_size,
        "sha256": digest,
        "reused_existing": True,
    }


def download_one(entry: dict, token: str) -> dict:
    title = entry["title"]
    filename = title
    target = OUT_DIR / filename
    metadata_path = OUT_DIR / f"{filename}.metadata.json"
    part_path = target.with_suffix(target.suffix + ".part")
    if target.exists() or metadata_path.exists() or part_path.exists():
        if target.is_file() and metadata_path.is_file() and not part_path.exists():
            return verify_existing(target, metadata_path, entry)
        raise RuntimeError(
            f"Refusing to overwrite or reuse incomplete output: {filename}"
        )

    source_url = data_link(entry)
    headers = {"Authorization": f"Bearer {token}"}
    head = requests.head(source_url, headers=headers, allow_redirects=True, timeout=60)
    if head.status_code != 200:
        raise RuntimeError(
            f"{title}: preflight HTTP {head.status_code}; no terms were accepted."
        )
    head_host = urlparse(head.url).hostname or ""
    content_type = head.headers.get("Content-Type", "").lower()
    content_length = int(head.headers.get("Content-Length", "0") or 0)
    if (
        "cloudfront.net" not in head_host
        or "text/html" in content_type
        or content_length <= 0
    ):
        raise RuntimeError(
            f"{title}: preflight did not resolve to a binary data object."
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
            raise RuntimeError(
                f"{title}: explicit EULA Acceptance Failure; stopped without following the acceptance link."
            )
    if response.status_code != 200:
        raise RuntimeError(
            f"{title}: download HTTP {response.status_code}; no terms were accepted."
        )
    final_host = urlparse(response.url).hostname or ""
    response_type = response.headers.get("Content-Type", "").lower()
    if "cloudfront.net" not in final_host or "text/html" in response_type:
        raise RuntimeError(f"{title}: download response is not a binary object.")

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
                f"{title}: size {size} != Content-Length {content_length}."
            )
        if signature != bytes.fromhex("0e031301"):
            raise ValueError(f"{title}: unexpected HDF4 signature {signature.hex()}.")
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
        "month": entry["time_start"][:7],
        "cmr_granule_title": title,
        "cmr_granule_ur": entry.get("granule_ur"),
        "cmr_time_start": entry.get("time_start"),
        "source_url_without_signed_redirect": source_url,
        "cmr_http_status": 200,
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
        "file": str(target.relative_to(ROOT)),
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return {
        "month": entry["time_start"][:7],
        "granule_title": title,
        "file": str(target.relative_to(ROOT)),
        "metadata": str(metadata_path.relative_to(ROOT)),
        "size_bytes": size,
        "sha256": digest,
        "reused_existing": False,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    BASE.mkdir(parents=True, exist_ok=True)
    if SERIES_MANIFEST.exists() or REPORT.exists():
        raise SystemExit(
            "Refusing to overwrite existing MOD10CM series manifest/report."
        )

    token = load_token()
    months = expected_months()
    params = {
        "short_name": PRODUCT,
        "temporal": f"{months[0]}-01T00:00:00Z,{END_MONTH[0]:04d}-{END_MONTH[1]:02d}-31T23:59:59Z",
        "page_size": 100,
    }
    catalog = requests.get(CMR_URL, params=params, timeout=60)
    catalog.raise_for_status()
    entries = [
        entry
        for entry in catalog.json().get("feed", {}).get("entry", [])
        if f".{VERSION}." in entry.get("title", "")
        and entry.get("time_start", "")[:7] in months
    ]
    by_month = {}
    for entry in entries:
        month = entry["time_start"][:7]
        by_month.setdefault(month, []).append(entry)
    missing = [month for month in months if month not in by_month]
    multiple = {
        month: len(items) for month, items in by_month.items() if len(items) != 1
    }
    if missing or multiple:
        raise SystemExit(
            f"CMR month coverage mismatch: missing={missing}, multiple={multiple}"
        )

    records = []
    for month in months:
        entry = by_month[month][0]
        if month == "2024-02":
            pilot = PILOT_DIR / entry["title"]
            pilot_meta = PILOT_DIR / f"{entry['title']}.metadata.json"
            if pilot.exists() and pilot_meta.exists():
                records.append(verify_existing(pilot, pilot_meta, entry))
                continue
            if pilot.exists() or pilot_meta.exists():
                raise RuntimeError(
                    "February 2024 pilot file/metadata pair is incomplete."
                )
        records.append(download_one(entry, token))

    if [record["month"] for record in records] != months:
        raise RuntimeError("Final MOD10CM series month ordering/coverage check failed.")
    total_bytes = sum(record["size_bytes"] for record in records)
    manifest = {
        "product": PRODUCT,
        "collection": VERSION,
        "dataset_doi": DOI,
        "month_start": months[0],
        "month_end": months[-1],
        "expected_month_count": len(months),
        "present_month_count": len(records),
        "missing_months": [],
        "cmr_catalog_http_status": catalog.status_code,
        "cmr_collection_entries_in_requested_months": len(entries),
        "downloaded_new_count": sum(not r["reused_existing"] for r in records),
        "reused_pilot_count": sum(r["reused_existing"] for r in records),
        "total_bytes": total_bytes,
        "granules": records,
        "license_or_terms_accepted_by_assistant": False,
        "new_account_created": False,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
    }
    SERIES_MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    REPORT.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "months": len(records),
                "downloaded_new": manifest["downloaded_new_count"],
                "reused_pilot": manifest["reused_pilot_count"],
                "missing": manifest["missing_months"],
                "total_bytes": total_bytes,
                "manifest": str(SERIES_MANIFEST.relative_to(ROOT)),
                "report": str(REPORT.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
