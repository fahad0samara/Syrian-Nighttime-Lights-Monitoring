from __future__ import annotations
import json
import hashlib
import requests
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/laads_v2_a2_archive_gap_confirmation_2026_12_07"
)
BASE = "https://ladsweb.modaps.eosdis.nasa.gov/api/v2/content/details/allData/5200/{product}/2025/{doy:03d}"


def main():
    if OUT.exists():
        raise FileExistsError("Refusing to overwrite versioned evidence directory")
    OUT.mkdir(parents=True)
    s = requests.Session()
    s.headers["User-Agent"] = "SyrianNighttimeLightsMonitoring/1.0 metadata-only audit"
    results = []
    for product in ("VJ146A2", "VJ246A2"):
        for doy in (260, 261, 262):
            r = s.get(BASE.format(product=product, doy=doy), timeout=90)
            r.raise_for_status()
            j = r.json()
            if not isinstance(j, dict) or not isinstance(j.get("content"), list):
                raise RuntimeError("Unexpected LAADS JSON schema")
            raw = OUT / f"{product}_2025_DOY{doy}_content_details.json"
            raw.write_bytes(r.content)
            names = [x.get("name", "") for x in j["content"] if isinstance(x, dict)]
            results.append(
                {
                    "product": product,
                    "doy": doy,
                    "http_status": r.status_code,
                    "file_count": j.get("file_count"),
                    "H21V05": [n for n in names if ".h21v05." in n.lower()],
                    "H22V05": [n for n in names if ".h22v05." in n.lower()],
                    "raw_file": raw.name,
                    "sha256": hashlib.sha256(raw.read_bytes()).hexdigest(),
                }
            )
    (OUT / "summary.json").write_text(
        json.dumps(
            {"records": results, "note": "Metadata only; no payloads."}, indent=2
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
