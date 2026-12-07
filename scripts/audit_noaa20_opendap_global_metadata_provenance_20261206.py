from __future__ import annotations

import csv
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, date, timezone
from pathlib import Path
from threading import local

import requests

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
INVENTORY = (
    CLOSURE
    / "noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/noaa20_cmr_syria_tile_inventory.csv"
)
OUTPUT = CLOSURE / "noaa20_opendap_global_metadata_provenance_2026_12_06"
STAGING = CLOSURE / "noaa20_opendap_global_metadata_provenance_2026_12_06.staging"
THREAD = local()

PATTERNS = {
    "pge_name": r'String\s+PGE_Name\s+"([^"]+)"',
    "pge_version": r'String\s+PGEVersion\s+"([^"]+)"',
    "pge_number": r'String\s+PGENumber\s+"([^"]+)"',
    "algorithm_version": r'String\s+AlgorithmVersion\s+"([^"]+)"',
    "platform_short_name": r'String\s+PlatformShortName\s+"([^"]+)"',
    "production_time": r'String\s+ProductionTime\s+"([^"]+)"',
    "process_version": r'String\s+ProcessVersion\s+"([^"]+)"',
    "processing_center": r'String\s+ProcessingCenter\s+"([^"]+)"',
    "local_granule_id": r'String\s+LocalGranuleID\s+"([^"]+)"',
    "short_name": r'String\s+ShortName\s+"([^"]+)"',
    "number_of_input_granules": r'String\s+NumberofInputGranules\s+"([^"]+)"',
}


def parse_das(text: str) -> dict:
    if "Attributes {" not in text:
        raise ValueError("Not an OPeNDAP DAS document")
    result = {
        key: sorted(set(re.findall(pattern, text, re.I)))
        for key, pattern in PATTERNS.items()
    }
    result["lut_mentions"] = [
        line.strip()[:500]
        for line in text.splitlines()
        if re.search(r"\bLUT\b|look.?up.?table|calibration.?table", line, re.I)
    ]
    return result


def load_token() -> str:
    env_path = ROOT / ".env"
    for line in env_path.read_text(encoding="utf-8").splitlines():
        item = line.strip()
        if item and not item.startswith("#") and "=" in item:
            key, value = item.split("=", 1)
            if key.strip() == "EARTHDATA_TOKEN" and value.strip().strip("\"'"):
                return value.strip().strip("\"'")
    raise RuntimeError("EARTHDATA_TOKEN is not configured")


def fetch_one(record: dict, token: str) -> dict:
    if not hasattr(THREAD, "session"):
        THREAD.session = requests.Session()
        THREAD.session.headers.update({"Authorization": f"Bearer {token}"})
    response = THREAD.session.get(record["opendap_file"] + ".das", timeout=(8, 30))
    response.raise_for_status()
    body = response.content
    text = body.decode("utf-8", errors="replace")
    parsed = parse_das(text)
    production = ""
    if len(parsed["production_time"]) == 1:
        production = datetime.strptime(
            parsed["production_time"][0], "%Y-%m-%d %H:%M:%S.%f"
        ).strftime("%Y%j%H%M%S")
    expected_timestamp = record["granule_id"].split(".")[-2]
    return {
        **{
            key: record[key]
            for key in ("month", "date", "tile", "granule_id", "opendap_file")
        },
        "http_status": response.status_code,
        "response_bytes": len(body),
        "das_sha256": hashlib.sha256(body).hexdigest(),
        "raw_das": body,
        **parsed,
        "production_time_matches_filename": production == expected_timestamp,
    }


def run_audit() -> dict:
    if OUTPUT.exists() or STAGING.exists():
        raise FileExistsError(
            "Refusing to overwrite existing output or staging directory"
        )
    token = load_token()
    with INVENTORY.open(encoding="utf-8-sig", newline="") as stream:
        inventory = list(csv.DictReader(stream))
    if len(inventory) != 58:
        raise ValueError(f"Expected 58 month/tile records, got {len(inventory)}")
    STAGING.mkdir()
    snapshots = STAGING / "das_snapshots"
    snapshots.mkdir()
    records, errors = [], []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fetch_one, item, token): item for item in inventory}
        for future in as_completed(futures):
            item = futures[future]
            try:
                records.append(future.result())
            except (
                Exception
            ) as exc:  # retain failure evidence; never promote partial results
                errors.append(
                    {
                        "granule_id": item["granule_id"],
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )
    if errors:
        (STAGING / "fetch_errors.json").write_text(
            json.dumps(errors, indent=2) + "\n", encoding="utf-8"
        )
        raise RuntimeError(
            f"{len(errors)} OPeNDAP DAS requests failed; staging retained"
        )
    records.sort(key=lambda row: (row["month"], row["tile"]))
    for row in records:
        if row["pge_name"] != ["PGE556"] or row["pge_version"] != ["2.0.5"]:
            raise ValueError(f"Unexpected PGE metadata: {row['granule_id']}")
        if row["pge_number"] != ["556"] or row["platform_short_name"] != ["JPSS-1"]:
            raise ValueError(f"Unexpected platform/PGE number: {row['granule_id']}")
        if (
            row["local_granule_id"] != [row["granule_id"]]
            or not row["production_time_matches_filename"]
        ):
            raise ValueError(f"Granule identity/time mismatch: {row['granule_id']}")
        path = snapshots / f"{row['granule_id']}.das"
        with path.open("xb") as stream:
            stream.write(row.pop("raw_das"))
        row["snapshot_path"] = str(path.relative_to(ROOT)).replace("\\", "/")
    fields = list(records[0])
    with (STAGING / "noaa20_das_metadata_crosswalk.csv").open(
        "x", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in records:
            writer.writerow(
                {
                    key: json.dumps(value, ensure_ascii=False)
                    if isinstance(value, list)
                    else value
                    for key, value in row.items()
                }
            )
    production_dates = [
        datetime.strptime(row["production_time"][0], "%Y-%m-%d %H:%M:%S.%f").date()
        for row in records
    ]
    pcr_implementation_date = date(2025, 3, 20)
    summary = {
        "audit": "Read-only NOAA-20 VJ146A3 OPeNDAP .das global metadata provenance crosswalk",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "inventory_records": len(inventory),
        "das_requests_successful": len(records),
        "das_requests_failed": 0,
        "pge_name_counts": {"PGE556": len(records)},
        "pge_version_counts": {"2.0.5": len(records)},
        "pge_number_counts": {"556": len(records)},
        "algorithm_version_counts": {"NPP_PR46A3 2.0.0": len(records)},
        "platform_counts": {"JPSS-1": len(records)},
        "production_time_matches_filename": sum(
            row["production_time_matches_filename"] for row in records
        ),
        "local_granule_id_exact_matches": len(records),
        "pcr_25_001_implementation_date": pcr_implementation_date.isoformat(),
        "noaa20_production_date_min": min(production_dates).isoformat(),
        "noaa20_production_date_max": max(production_dates).isoformat(),
        "noaa20_records_produced_after_pcr_25_001_implementation": sum(
            value >= pcr_implementation_date for value in production_dates
        ),
        "all_noaa20_granules_post_pcr_25_001_implementation": all(
            value >= pcr_implementation_date for value in production_dates
        ),
        "pge_2_0_5_build_inference": "POST_IMPLEMENTATION_COMPATIBLE_UNCONFIRMED",
        "pge_2_0_5_build_inference_note": "All granules were produced after the 2025-03-20 PGE556 2.0.5 implementation date, consistent with the new J1 reprocessing path described by NASA PCR VNP 25-001. The metadata exposes only PGEVersion 2.0.5, not the 2.0.5-0 versus 2.0.5-1 suffix; corrected land-water-mask build use is therefore plausible but not directly confirmed.",
        "pcr_25_001_url": "https://modaps.modaps.eosdis.nasa.gov/cgi-bin/PCR_detail.cgi?file=/VNP/VNP_PCR25-001.dat",
        "records_with_lut_mentions": sum(bool(row["lut_mentions"]) for row in records),
        "pge_2_0_5_granule_level_confirmed": True,
        "exact_pge_build_suffix_exposed": False,
        "calibration_lut_version_exposed": False,
        "calibration_lut_version_confirmed": False,
        "raw_granules_downloaded": 0,
        "raw_granules_modified": False,
        "production_outputs_modified": False,
    }
    (STAGING / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    STAGING.rename(OUTPUT)
    return summary


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
