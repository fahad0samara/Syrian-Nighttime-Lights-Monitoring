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
OUT = ROOT / "data" / "raw" / "calibration" / "vnp02dnb_l1b_event_inputs_2024"
REPORT = OUT / "acquisition_report.json"
CHUNK = 1024 * 1024
GRANULES = [
    {
        "date": "2024-08-13",
        "orbit": "0030",
        "producer_granule_id": "VNP02DNB.A2024226.0030.002.2024327092720.nc",
        "cmr_title": "LAADS:8585717441",
        "cmr_collection": "C2105091380-LAADS",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP02DNB/VNP02DNB.A2024226.0030.002.2024327092720.nc",
        "referenced_by": "VNP46A1.A2024226.h21v05.002.2025014081441.h5 InputPointer",
    },
    {
        "date": "2024-09-28",
        "orbit": "0106",
        "producer_granule_id": "VNP02DNB.A2024272.0106.002.2024275131409.nc",
        "cmr_title": "LAADS:8492091224",
        "cmr_collection": "C2105091380-LAADS",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP02DNB/VNP02DNB.A2024272.0106.002.2024275131409.nc",
        "referenced_by": "VNP46A1.A2024272.h21v05.002.2024338152341.h5 InputPointer",
    },

    {
        "date": "2024-09-13", "orbit": "0048",
        "producer_granule_id": "VNP02DNB.A2024257.0048.002.2025006163723.nc",
        "cmr_title": "LAADS:8655150024", "cmr_collection": "C2105091380-LAADS",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP02DNB/VNP02DNB.A2024257.0048.002.2025006163723.nc",
        "referenced_by": "VNP46A1.A2024257.h21v05.002.2025015105112.h5 InputPointer",
    },
    {
        "date": "2024-10-11", "orbit": "0018",
        "producer_granule_id": "VNP02DNB.A2024285.0018.002.2024285090020.nc",
        "cmr_title": "LAADS:8520451669", "cmr_collection": "C2105091380-LAADS",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP02DNB/VNP02DNB.A2024285.0018.002.2024285090020.nc",
        "referenced_by": "VNP46A1.A2024285.h21v05.002.2024286093124.h5 InputPointer",
    },

    {
        "date": "2024-10-05", "orbit": "0030",
        "producer_granule_id": "VNP02DNB.A2024279.0030.002.2024279090709.nc",
        "cmr_title": "LAADS:8504567312", "cmr_collection": "C2105091380-LAADS",
        "url": "https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP02DNB/VNP02DNB.A2024279.0030.002.2024279090709.nc",
        "referenced_by": "VNP46A1.A2024279.h21v05.002.2024280101255.h5 InputPointer",
    },
]


def load_token():
    values = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            values[k.strip()] = v.strip().strip('"').strip("'")
    token = values.get("EARTHDATA_TOKEN", "")
    if not token:
        raise SystemExit("EARTHDATA_TOKEN is not configured")
    return token


def sha256_file(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def download(item, token):
    name = item["producer_granule_id"]
    target = OUT / name
    sidecar = OUT / f"{name}.metadata.json"
    part = target.with_suffix(target.suffix + ".part")
    side_part = sidecar.with_suffix(sidecar.suffix + ".part")
    if target.exists() and sidecar.exists() and not part.exists():
        try:
            old = json.loads(sidecar.read_text(encoding="utf-8"))
            if old.get("sha256") == sha256_file(target) and old.get("size_bytes") == target.stat().st_size:
                return {"status": "skipped_verified", "file": name}
        except Exception:
            pass
        return {"status": "conflict_existing_mismatch", "file": name}
    if target.exists() or sidecar.exists() or part.exists() or side_part.exists():
        return {"status": "conflict_existing_or_partial", "file": name}
    headers = {"Authorization": f"Bearer {token}"}
    try:
        head = requests.head(item["url"], headers=headers, allow_redirects=True, timeout=60)
        if head.status_code != 200:
            raise RuntimeError(f"HEAD HTTP {head.status_code}")
        length = int(head.headers.get("Content-Length", "0") or 0)
        if length <= 0 or "cloudfront.net" not in (urlparse(head.url).hostname or ""):
            raise RuntimeError("HEAD did not resolve to a sized CloudFront object")
        response = requests.get(item["url"], headers=headers, allow_redirects=True, stream=True, timeout=120)
        if response.status_code != 200:
            raise RuntimeError(f"GET HTTP {response.status_code}")
        host = urlparse(response.url).hostname or ""
        if "cloudfront.net" not in host:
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
            raise RuntimeError(f"Unexpected HDF5/netCDF4 signature {signature.hex()}")
        meta = {
            **item,
            "size_bytes": size,
            "sha256": sha256_file(part),
            "hdf5_signature": signature.hex(),
            "http_status": response.status_code,
            "final_host": host,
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
        return {"status": "downloaded", "file": name, "size_bytes": size, "sha256": meta["sha256"]}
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
    token = load_token()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [f.result() for f in as_completed([pool.submit(download, x, token) for x in GRANULES])]
    report = {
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
    print(json.dumps(report, ensure_ascii=False), flush=True)
    if report["failed"] or report["conflicts"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
