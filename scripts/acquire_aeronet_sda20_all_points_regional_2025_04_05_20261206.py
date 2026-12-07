"""Acquire one consolidated AERONET SDA Level-2.0 all-points regional request."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.acquire_aeronet_sda20_regional_reference_20261205 import (  # noqa: E402
    build_site_inventory,
    parse_aeronet_sda20_text,
)
from scripts.staged_output_set import run_staged_output_set  # noqa: E402

API_URL = "https://aeronet.gsfc.nasa.gov/cgi-bin/print_web_data_v3"
REQUEST_PARAMS = {
    "year": 2025,
    "month": 4,
    "day": 1,
    "year2": 2025,
    "month2": 5,
    "day2": 31,
    "lat1": 29.0,
    "lon1": 25.0,
    "lat2": 40.0,
    "lon2": 43.0,
    "SDA20": 1,
    "AVG": 10,
    "if_no_html": 1,
}
OUTPUT_DIR = ROOT / "data/raw/aeronet_sda20_all_points_eastern_med_2025_04_05"
BOUNDARY = ROOT / "data/processed/boundaries/syria_adm.gpkg"
TRANSACTION = "aeronet_sda20_all_points_2025_04_05"
OUTPUT_NAMES = [
    "aeronet_sda20_all_points_2025_04_05.txt",
    "aeronet_sda20_all_points_2025_04_05.csv",
    "aeronet_sda20_all_points_site_inventory_2025_04_05.csv",
    "aeronet_sda20_all_points_summary_2025_04_05.json",
    "source_manifest.json",
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def acquire(
    output_dir: Path = OUTPUT_DIR,
    boundary_path: Path = BOUNDARY,
    request_get: Callable[..., Any] = requests.get,
) -> dict[str, Any]:
    output_dir = Path(output_dir)
    if output_dir.exists():
        raise FileExistsError(
            f"Refusing to reuse existing AERONET all-points output directory: {output_dir}"
        )
    response = request_get(
        API_URL,
        params=REQUEST_PARAMS,
        timeout=180,
        headers={"User-Agent": "Syrian-Nighttime-Lights-Monitoring/1.0"},
    )
    response.raise_for_status()
    raw_bytes = response.content
    raw_text = raw_bytes.decode("utf-8-sig", errors="strict")
    observations, version_info = parse_aeronet_sda20_text(raw_text)
    # The source column is Time_(hh:mm:ss); AERONET times are GMT/UTC.
    observations = observations.rename(columns={"time_local": "time_utc"})
    observations["observation_datetime_utc"] = (
        observations["date"].astype(str) + "T" + observations["time_utc"].astype(str)
    )
    inventory, spatial_summary = build_site_inventory(observations, boundary_path)
    retrieval_utc = datetime.now(timezone.utc).isoformat()

    def _build(stage: Path) -> None:
        (stage / OUTPUT_NAMES[0]).write_bytes(raw_bytes)
        observations.to_csv(stage / OUTPUT_NAMES[1], index=False, encoding="utf-8-sig")
        inventory.to_csv(stage / OUTPUT_NAMES[2], index=False, encoding="utf-8-sig")
        sample_dates = {
            "2025-04-07",
            "2025-04-14",
            "2025-04-21",
            "2025-04-28",
            "2025-05-07",
            "2025-05-14",
            "2025-05-21",
            "2025-05-28",
        }
        summary = {
            "source": "NASA AERONET Version 3 SDA Level 2.0",
            "api_url": API_URL,
            "request_params": REQUEST_PARAMS,
            "data_format": "AVG=10 all individual measurement/retrieval points",
            "timestamp_field": "Time_(hh:mm:ss)",
            "timestamp_interpretation": "GMT/UTC",
            "retrieved_utc": retrieval_utc,
            "http_status": int(response.status_code),
            "response_content_type": response.headers.get("Content-Type"),
            "response_bytes": len(raw_bytes),
            "response_sha256": sha256(raw_bytes),
            "sda_version": version_info["sda_version"],
            "retrieval_level": version_info["retrieval_level"],
            "missing_sentinel_value": version_info["missing_sentinel_value"],
            "missing_sentinel_counts": version_info["missing_sentinel_counts"],
            "negative_value_counts_after_sentinel_mask": version_info[
                "negative_value_counts"
            ],
            "period": ["2025-04-01", "2025-05-31"],
            "bbox_lat_lon": [29.0, 25.0, 40.0, 43.0],
            "quality_filter": "Data_Quality_Level == lev20",
            "rows_after_filter": int(len(observations)),
            "site_count": int(observations["site_name"].nunique()),
            "first_observation_utc": str(
                observations["observation_datetime_utc"].min()
            ),
            "last_observation_utc": str(observations["observation_datetime_utc"].max()),
            "sample_date_rows": int(observations["date"].isin(sample_dates).sum()),
            "sample_date_sites": sorted(
                observations.loc[observations["date"].isin(sample_dates), "site_name"]
                .unique()
                .tolist()
            ),
            "spatial_summary": spatial_summary,
            "site_inventory": inventory.to_dict("records"),
            "data_use_guidance": {
                "url": "https://aeronet.gsfc.nasa.gov/data_usage.html",
                "status": "public_domain_data; consult site PIs before publication and acknowledge contributors",
                "pi_contacted": False,
                "publication_use_authorized": False,
            },
            "request_policy": "One consolidated bbox request; no more than one API request was issued in this acquisition.",
            "eula_accepted": False,
            "account_created": False,
            "limitations": [
                "All sites are regional; none are inside Syria ADM1.",
                "SDA coarse-mode AOD is not chemically specific to mineral dust; sea salt and other coarse aerosols may contribute.",
                "All-points data enable overpass-time screening but still require spatial representativeness and QA review.",
                "Daytime AERONET does not directly validate nighttime VIIRS residual radiance.",
            ],
        }
        summary_path = stage / OUTPUT_NAMES[3]
        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        hashes = {}
        for name in OUTPUT_NAMES[:4]:
            path = stage / name
            hashes[name] = {
                "size_bytes": path.stat().st_size,
                "sha256": sha256(path.read_bytes()),
            }
        manifest = {
            "source": summary["source"],
            "retrieved_utc": retrieval_utc,
            "api_url": API_URL,
            "request_params": REQUEST_PARAMS,
            "data_format": summary["data_format"],
            "period": summary["period"],
            "quality_filter": summary["quality_filter"],
            "files": hashes,
        }
        (stage / OUTPUT_NAMES[4]).write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    run_staged_output_set(output_dir, TRANSACTION, OUTPUT_NAMES, _build)
    return json.loads((output_dir / OUTPUT_NAMES[3]).read_text(encoding="utf-8"))


if __name__ == "__main__":
    print(json.dumps(acquire(), ensure_ascii=False, indent=2))
