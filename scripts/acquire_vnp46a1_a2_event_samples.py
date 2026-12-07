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
OUT = ROOT / "data" / "raw" / "calibration" / "vnp46a1_vnp46a2_event_samples_2024"
REPORT = OUT / "acquisition_report.json"
CHUNK = 1024 * 1024

GRANULES = [
    {
        "product": "VNP46A1",
        "date": "2024-08-13",
        "tile": "h21v05",
        "producer_granule_id": "VNP46A1.A2024226.h21v05.002.2025014081441.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A1/VNP46A1.A2024226.h21v05.002.2025014081441.h5",
        "cmr_title": "LAADS:8667974206",
        "cmr_collection": "C2980666614-LAADS",
    },
    {
        "product": "VNP46A1",
        "date": "2024-08-13",
        "tile": "h22v05",
        "producer_granule_id": "VNP46A1.A2024226.h22v05.002.2025014083140.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A1/VNP46A1.A2024226.h22v05.002.2025014083140.h5",
        "cmr_title": "LAADS:8667989832",
        "cmr_collection": "C2980666614-LAADS",
    },
    {
        "product": "VNP46A1",
        "date": "2024-09-28",
        "tile": "h21v05",
        "producer_granule_id": "VNP46A1.A2024272.h21v05.002.2024338152341.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A1/VNP46A1.A2024272.h21v05.002.2024338152341.h5",
        "cmr_title": "LAADS:8598531677",
        "cmr_collection": "C2980666614-LAADS",
    },
    {
        "product": "VNP46A1",
        "date": "2024-09-28",
        "tile": "h22v05",
        "producer_granule_id": "VNP46A1.A2024272.h22v05.002.2024338152810.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A1/VNP46A1.A2024272.h22v05.002.2024338152810.h5",
        "cmr_title": "LAADS:8598536695",
        "cmr_collection": "C2980666614-LAADS",
    },
    {
        "product": "VNP46A2",
        "date": "2024-10-05",
        "tile": "h21v05",
        "producer_granule_id": "VNP46A2.A2024279.h21v05.002.2025043050218.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A2/VNP46A2.A2024279.h21v05.002.2025043050218.h5",
        "cmr_title": "LAADS:8522231928",
        "cmr_collection": "C3365931269-LAADS",
    },
    {
        "product": "VNP46A2",
        "date": "2024-10-05",
        "tile": "h22v05",
        "producer_granule_id": "VNP46A2.A2024279.h22v05.002.2025043050201.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A2/VNP46A2.A2024279.h22v05.002.2025043050201.h5",
        "cmr_title": "LAADS:8522231930",
        "cmr_collection": "C3365931269-LAADS",
    },

    {
        "product": "VNP46A1", "date": "2024-09-13", "tile": "h21v05",
        "producer_granule_id": "VNP46A1.A2024257.h21v05.002.2025015105112.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A1/VNP46A1.A2024257.h21v05.002.2025015105112.h5",
        "cmr_title": "LAADS:8670224782", "cmr_collection": "C2980666614-LAADS",
    },
    {
        "product": "VNP46A1", "date": "2024-09-13", "tile": "h22v05",
        "producer_granule_id": "VNP46A1.A2024257.h22v05.002.2025015105102.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A1/VNP46A1.A2024257.h22v05.002.2025015105102.h5",
        "cmr_title": "LAADS:8670219219", "cmr_collection": "C2980666614-LAADS",
    },
    {
        "product": "VNP46A1", "date": "2024-10-11", "tile": "h21v05",
        "producer_granule_id": "VNP46A1.A2024285.h21v05.002.2024286093124.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A1/VNP46A1.A2024285.h21v05.002.2024286093124.h5",
        "cmr_title": "LAADS:8521689714", "cmr_collection": "C2980666614-LAADS",
    },
    {
        "product": "VNP46A1", "date": "2024-10-11", "tile": "h22v05",
        "producer_granule_id": "VNP46A1.A2024285.h22v05.002.2024286093125.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A1/VNP46A1.A2024285.h22v05.002.2024286093125.h5",
        "cmr_title": "LAADS:8521681473", "cmr_collection": "C2980666614-LAADS",
    },

    {
        "product": "VNP46A1", "date": "2024-10-05", "tile": "h21v05",
        "producer_granule_id": "VNP46A1.A2024279.h21v05.002.2024280101255.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A1/VNP46A1.A2024279.h21v05.002.2024280101255.h5",
        "cmr_title": "LAADS:8507769044", "cmr_collection": "C2980666614-LAADS",
    },
    {
        "product": "VNP46A1", "date": "2024-10-05", "tile": "h22v05",
        "producer_granule_id": "VNP46A1.A2024279.h22v05.002.2024280101253.h5",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A1/VNP46A1.A2024279.h22v05.002.2024280101253.h5",
        "cmr_title": "LAADS:8507734309", "cmr_collection": "C2980666614-LAADS",
    },
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def load_token() -> str:
    env_file = ROOT / ".env"
    values = {}
    for line in env_file.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, value = text.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    token = values.get("EARTHDATA_TOKEN", "")
    if not token:
        raise SystemExit("EARTHDATA_TOKEN is not configured")
    return token


def download(item: dict, token: str) -> dict:
    name = item["producer_granule_id"]
    target = OUT / name
    sidecar = OUT / f"{name}.metadata.json"
    part = target.with_suffix(target.suffix + ".part")
    side_part = sidecar.with_suffix(sidecar.suffix + ".part")
    if target.exists() and sidecar.exists() and not part.exists():
        try:
            meta = json.loads(sidecar.read_text(encoding="utf-8"))
            if meta.get("sha256") == sha256_file(target) and meta.get("size_bytes") == target.stat().st_size:
                return {"status": "skipped_verified", "file": name, "size_bytes": target.stat().st_size}
        except Exception:
            pass
        return {"status": "conflict_existing_mismatch", "file": name}
    if target.exists() or sidecar.exists() or part.exists() or side_part.exists():
        return {"status": "conflict_existing_or_partial", "file": name}

    try:
        headers = {"Authorization": f"Bearer {token}"}
        head = requests.head(item["url"], headers=headers, allow_redirects=True, timeout=60)
        if head.status_code != 200:
            raise RuntimeError(f"HEAD HTTP {head.status_code}")
        host = urlparse(head.url).hostname or ""
        length = int(head.headers.get("Content-Length", "0") or 0)
        if "cloudfront.net" not in host or length <= 0:
            raise RuntimeError("HEAD did not resolve to a sized CloudFront object")
        response = requests.get(item["url"], headers=headers, allow_redirects=True, stream=True, timeout=120)
        if response.status_code != 200:
            raise RuntimeError(f"GET HTTP {response.status_code}")
        final_host = urlparse(response.url).hostname or ""
        if "cloudfront.net" not in final_host:
            raise RuntimeError("GET did not resolve to CloudFront")
        with part.open("xb") as f:
            for chunk in response.iter_content(chunk_size=CHUNK):
                if chunk:
                    f.write(chunk)
        size = part.stat().st_size
        with part.open("rb") as f:
            signature = f.read(8)
        if size != length:
            raise RuntimeError(f"Size mismatch {size} != {length}")
        if signature != bytes.fromhex("894844460d0a1a0a"):
            raise RuntimeError(f"Unexpected HDF5 signature {signature.hex()}")
        digest = sha256_file(part)
        meta = {
            **item,
            "size_bytes": size,
            "sha256": digest,
            "hdf5_signature": signature.hex(),
            "http_status": response.status_code,
            "final_host": final_host,
            "downloaded_utc": datetime.now(timezone.utc).isoformat(),
            "existing_earthdata_token_used": True,
            "license_or_terms_accepted_by_assistant": False,
            "raw_vnp46a3_modified": False,
            "production_outputs_modified": False,
            "file": str(target.relative_to(ROOT)),
        }
        side_part.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        promote_file_no_overwrite(part, target)
        promote_file_no_overwrite(side_part, sidecar)
        return {"status": "downloaded", "file": name, "size_bytes": size, "sha256": digest}
    except Exception as exc:
        for p in (part, side_part):
            if p.exists():
                try:
                    p.unlink()
                except OSError:
                    pass
        return {"status": "failed", "file": name, "error": f"{type(exc).__name__}: {exc}"}


def main():
    if REPORT.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing acquisition report: {REPORT}"
        )
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    token = load_token()
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(download, x, token) for x in GRANULES]
        for future in as_completed(futures):
            results.append(future.result())
    results.sort(key=lambda x: x["file"])
    report = {
        "scope": "Six daily Black Marble granules sampled from the calibration anomaly window boundaries",
        "expected": len(GRANULES),
        "downloaded": sum(x["status"] == "downloaded" for x in results),
        "skipped_verified": sum(x["status"] == "skipped_verified" for x in results),
        "failed": sum(x["status"] == "failed" for x in results),
        "conflicts": sum(x["status"].startswith("conflict") for x in results),
        "results": results,
        "existing_earthdata_token_used": True,
        "license_or_terms_accepted_by_assistant": False,
        "raw_vnp46a3_modified": False,
        "production_outputs_modified": False,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, ensure_ascii=False), flush=True)
    for r in results:
        print(json.dumps(r, ensure_ascii=False), flush=True)
    if report["failed"] or report["conflicts"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
