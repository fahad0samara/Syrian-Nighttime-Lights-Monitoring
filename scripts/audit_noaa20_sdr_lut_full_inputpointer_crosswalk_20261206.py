from __future__ import annotations

import csv
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import local

import requests

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
SOURCE_DIR = CLOSURE / "noaa20_daily_input_chain_metadata_2026_12_06"
OUTPUT = CLOSURE / "noaa20_sdr_lut_full_inputpointer_crosswalk_2026_12_06"
STAGING = CLOSURE / "noaa20_sdr_lut_full_inputpointer_crosswalk_2026_12_06.staging"
THREAD = local()


def parse_string_attribute(text: str, name: str) -> str:
    match = re.search(
        r"String\s+" + re.escape(name) + r'\s+"([^"]*)"\s*;',
        text,
        re.IGNORECASE,
    )
    return match.group(1) if match else ""


def parse_lut_names(source: str) -> list[str]:
    return [
        item.strip()
        for item in source.split(",")
        if item.strip().startswith("VIIRS_J1_")
        and "_LUT_" in item.strip()
        and item.strip().endswith(".nc")
    ]


def parse_lut_filename(filename: str) -> tuple[str, str]:
    match = re.search(r"_(v\d+(?:\.\d+)+_\d{8})_vcst\.nc$", filename)
    if not match or "_LUT_" not in filename:
        raise ValueError(f"Unrecognized J1 LUT filename: {filename}")
    family = filename.split("_LUT_", 1)[0].removeprefix("VIIRS_J1_")
    return family, match.group(1)


def load_token() -> str:
    env_path = ROOT / ".env"
    if not env_path.exists():
        raise FileNotFoundError("Project .env is not available")
    for line in env_path.read_text(encoding="utf-8").splitlines():
        item = line.strip()
        if item and not item.startswith("#") and "=" in item:
            key, value = item.split("=", 1)
            if key.strip() == "EARTHDATA_TOKEN" and value.strip().strip("\"'"):
                return value.strip().strip("\"'")
    raise RuntimeError("EARTHDATA_TOKEN is not configured")


def fetch_das(url: str, token: str) -> tuple[bytes, int]:
    if not hasattr(THREAD, "session"):
        THREAD.session = requests.Session()
        THREAD.session.headers.update({"Authorization": f"Bearer {token}"})
    response = THREAD.session.get(url, timeout=(10, 45))
    response.raise_for_status()
    if b"Attributes {" not in response.content:
        raise ValueError(f"Response is not a DAS document: {url}")
    return response.content, response.status_code


def scalar(row: dict, key: str) -> str:
    try:
        values = json.loads(row.get(key, "[]"))
    except (TypeError, json.JSONDecodeError):
        return row.get(key, "")
    return values[0] if isinstance(values, list) and values else ""


def build_input_inventory() -> tuple[list[dict], dict[str, dict]]:
    with (SOURCE_DIR / "daily_input_metadata.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        daily_rows = list(csv.DictReader(stream))
    a1_rows = [row for row in daily_rows if row["product"] == "VJ146A1"]
    if len(a1_rows) != 8:
        raise ValueError(f"Expected eight VJ146A1 daily granules, found {len(a1_rows)}")
    inventory = {}
    for row in a1_rows:
        refs = json.loads(row["input_pointer_refs"])
        for product in ("VJ102DNB", "VJ103DNB"):
            for granule in refs:
                if granule.startswith(product + "."):
                    item = {
                        "date": row["date"],
                        "source_daily_granule": row["granule_id"],
                        "sdr_product": product,
                        "granule_id": granule,
                        "collection": "5201",
                    }
                    if granule in inventory and inventory[granule] != item:
                        raise ValueError(
                            f"Conflicting daily InputPointer ownership: {granule}"
                        )
                    inventory[granule] = item
    return a1_rows, inventory


def main() -> None:
    if OUTPUT.exists() or STAGING.exists():
        raise FileExistsError(
            "Refusing to overwrite existing output or staging directory"
        )
    token = load_token()
    daily_rows, inventory = build_input_inventory()
    if len(inventory) != 52:
        raise ValueError(
            f"Expected 52 unique DNB SDR references; found {len(inventory)}"
        )

    with (SOURCE_DIR / "sdr_input_metadata.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        existing_rows = list(csv.DictReader(stream))
    existing = {row["granule_id"]: row for row in existing_rows}
    if len(existing) != 16:
        raise ValueError(
            f"Expected 16 previously inspected SDR snapshots; found {len(existing)}"
        )

    STAGING.mkdir()
    snapshots = STAGING / "sdr_das_snapshots"
    snapshots.mkdir()
    tasks = []
    for granule, item in sorted(inventory.items()):
        if granule in existing:
            continue
        year, doy = granule.split(".A", 1)[1][:7][:4], granule.split(".A", 1)[1][:7][4:]
        url = (
            "https://ladsweb.modaps.eosdis.nasa.gov/opendap/RemoteResources/laads/allData/"
            f"5201/{item['sdr_product']}/{year}/{doy}/{granule}.das"
        )
        tasks.append({**item, "url": url})

    downloaded, errors = {}, []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fetch_das, task["url"], token): task for task in tasks}
        for future in as_completed(futures):
            task = futures[future]
            try:
                body, status = future.result()
                path = snapshots / (task["granule_id"] + ".das")
                with path.open("xb") as stream:
                    stream.write(body)
                downloaded[task["granule_id"]] = {
                    **task,
                    "http_status": status,
                    "response_bytes": len(body),
                    "das_sha256": hashlib.sha256(body).hexdigest(),
                    "snapshot_path": str(
                        (OUTPUT / path.relative_to(STAGING)).relative_to(ROOT)
                    ).replace("\\", "/"),
                }
            except Exception as exc:
                errors.append(
                    {
                        "granule_id": task["granule_id"],
                        "url": task["url"],
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )
    if errors:
        (STAGING / "acquisition_errors.json").write_text(
            json.dumps(errors, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        raise RuntimeError(
            f"{len(errors)} DAS requests failed; partial metadata retained in {STAGING}"
        )

    records, lut_rows = [], []
    for granule, item in sorted(inventory.items()):
        if granule in existing:
            old = existing[granule]
            path = ROOT / old["snapshot_path"]
            snapshot_path = old["snapshot_path"]
            expected_hash = old["das_sha256"]
            http_status = int(old["http_status"])
            response_bytes = int(old["response_bytes"])
        else:
            new = downloaded[granule]
            path = STAGING / "sdr_das_snapshots" / (granule + ".das")
            snapshot_path = new["snapshot_path"]
            expected_hash = new["das_sha256"]
            http_status = new["http_status"]
            response_bytes = new["response_bytes"]
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != expected_hash:
            raise ValueError(f"DAS snapshot hash mismatch: {granule}")
        text = raw.decode("utf-8", errors="replace")
        source, history = (
            parse_string_attribute(text, "source"),
            parse_string_attribute(text, "history"),
        )
        names = parse_lut_names(source)
        if not source or not history or not names:
            raise ValueError(f"Missing source LUT/PCF metadata: {granule}")
        parsed = [parse_lut_filename(name) for name in names]
        record = {
            **item,
            "http_status": http_status,
            "response_bytes": response_bytes,
            "pge_name": parse_string_attribute(text, "PGE_Name"),
            "pge_version": parse_string_attribute(text, "PGEVersion"),
            "algorithm_version": parse_string_attribute(text, "AlgorithmVersion"),
            "production_time": parse_string_attribute(text, "ProductionTime"),
            "processing_center": parse_string_attribute(text, "ProcessingCenter"),
            "history_pcf": history,
            "source_lut_count": len(names),
            "source_lut_filenames": ";".join(names),
            "source_lut_families": ";".join(family for family, _ in parsed),
            "source_lut_versions": ";".join(version for _, version in parsed),
            "snapshot_path": snapshot_path,
            "snapshot_sha256": digest,
        }
        records.append(record)
        for name, (family, version) in zip(names, parsed):
            lut_rows.append(
                {
                    "date": item["date"],
                    "source_daily_granule": item["source_daily_granule"],
                    "sdr_product": item["sdr_product"],
                    "sdr_granule_id": granule,
                    "pge_name": record["pge_name"],
                    "pge_version": record["pge_version"],
                    "history_pcf": history,
                    "lut_family": family,
                    "lut_version": version,
                    "lut_filename": name,
                    "snapshot_sha256": digest,
                }
            )

    if len(records) != 52 or len({r["granule_id"] for r in records}) != 52:
        raise ValueError(
            "Full InputPointer crosswalk is not one-to-one over 52 references"
        )
    if sum(r["sdr_product"] == "VJ102DNB" for r in records) != 26:
        raise ValueError("Expected 26 VJ102DNB references")
    if sum(r["sdr_product"] == "VJ103DNB" for r in records) != 26:
        raise ValueError("Expected 26 VJ103DNB references")

    def write_csv(filename: str, rows: list[dict]) -> None:
        with (STAGING / filename).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    write_csv("sdr_lut_crosswalk.csv", records)
    write_csv("sdr_lut_files.csv", lut_rows)
    family_counts = defaultdict(Counter)
    pge_counts = defaultdict(Counter)
    date_versions = defaultdict(Counter)
    for row in records:
        pge_counts[row["sdr_product"]][row["pge_version"]] += 1
        for family, version in zip(
            row["source_lut_families"].split(";"), row["source_lut_versions"].split(";")
        ):
            family_counts[row["sdr_product"]][f"{family}|{version}"] += 1
        date_versions[row["sdr_product"]][
            row["date"] + "|" + row["source_lut_versions"]
        ] += 1
    summary = {
        "audit": "Complete direct source-LUT crosswalk for all unique VJ102DNB/VJ103DNB references in eight sampled VJ146A1 daily InputPointers",
        "date": "2026-12-06",
        "daily_A1_granules": 8,
        "unique_DNB_SDR_references": len(records),
        "VJ102DNB_references": 26,
        "VJ103DNB_references": 26,
        "previously_inspected_snapshots_reused": len(existing),
        "new_DAS_metadata_requests": len(tasks),
        "new_DAS_metadata_requests_succeeded": len(downloaded),
        "normalized_source_LUT_file_references": len(lut_rows),
        "all_52_inputpointer_ids_reconciled": True,
        "all_snapshot_SHA256_verified": True,
        "pge_version_counts": {key: dict(value) for key, value in pge_counts.items()},
        "LUT_family_version_counts": {
            key: dict(value) for key, value in family_counts.items()
        },
        "date_version_distribution": {
            key: dict(value) for key, value in date_versions.items()
        },
        "parser_correction": "The earlier daily-chain LUT detector used \bLUT\b and missed filenames containing _LUT_; the source attributes were populated. This crosswalk parses the complete source attribute.",
        "scientific_boundary": [
            "This proves the named source LUT files for every DNB SDR referenced by the eight sampled VJ146A1 daily granules; it is not the full mission or full monthly-pixel processing history.",
            "NASA LDOPE issue 871 explicitly concerns SNPP DNB; do not apply its SNPP v3.1.0.x LUT identity to the separate NOAA-20/J1 v3.1.1.x LUT family.",
            "Upstream SDR LUT provenance does not identify monthly PGE556 2.0.5-0 versus 2.0.5-1. The monthly Land/Water Mask code build remains unconfirmed.",
        ],
        "preservation": {
            "full_SDR_granules_downloaded": 0,
            "DAS_metadata_requests": len(tasks),
            "raw_SDR_payloads_modified": False,
            "monthly_production_outputs_modified": False,
            "terms_accepted": False,
            "existing_evidence_overwritten": False,
        },
        "release_status": "PARTIALLY_COMPLETE",
    }
    (STAGING / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    validation = {
        "date": "2026-12-06",
        "status": "PASS_FULL_DAILY_INPUTPOINTER_SDR_LUT_CROSSWALK",
        "inputpointer_references": 52,
        "matched_SDR_DAS_records": len(records),
        "source_LUT_rows": len(lut_rows),
        "hashes_verified": 52,
        "metadata_fetches": len(tasks),
        "metadata_fetch_failures": 0,
        "full_granule_downloads": 0,
        "PGE556_build_suffix": "UNCONFIRMED",
    }
    (STAGING / "validation_record.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    readme = (
        "# NOAA-20 full sampled daily SDR source-LUT crosswalk\n\n"
        "This read-only audit resolves every unique VJ102DNB and VJ103DNB SDR granule ID in the InputPointer attributes of eight sampled VJ146A1 daily tiles. It reuses 16 previously captured DAS snapshots and retrieves DAS metadata only for the remaining 36 references; no SDR payloads are downloaded.\n\n"
        f"Matched {len(records)}/52 SDR references and parsed {len(lut_rows)} named source-LUT files. All 52 DAS snapshot hashes were verified. See `sdr_lut_crosswalk.csv` for one row per SDR and `sdr_lut_files.csv` for one row per source LUT file.\n\n"
        "The earlier zero-LUT counter was a parser false negative: its word-boundary regex did not match `_LUT_` filenames in the DAS `source` attribute. This crosswalk parses that attribute directly.\n\n"
        "NASA LDOPE issue 871 is scoped to SNPP DNB; its v3.1.0.x LUT names are distinct from the NOAA-20/J1 v3.1.1.x family. This upstream SDR crosswalk does not prove which monthly PGE556 2.0.5-0/-1 build produced the monthly Land/Water Mask.\n\n"
        "Official references: https://landweb.modaps.eosdis.nasa.gov/displayissue?id=871 ; https://modaps.modaps.eosdis.nasa.gov/cgi-bin/PCR_detail.cgi?file=/VNP/VNP_PCR25-001.dat\n"
    )
    (STAGING / "README.md").write_text(readme, encoding="utf-8")
    # Hash all staged artifacts except this self-referential inventory.
    artifact_hashes = []
    for path in sorted(STAGING.rglob("*")):
        if path.is_file():
            artifact_hashes.append(
                {
                    "path": path.relative_to(STAGING).as_posix(),
                    "size_bytes": path.stat().st_size,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
    (STAGING / "artifact_hashes.json").write_text(
        json.dumps({"artifacts": artifact_hashes}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    # Verify the staged CSV, source hashes and sidecar-style inventory before promotion.
    with (STAGING / "sdr_lut_crosswalk.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        if len(list(csv.DictReader(stream))) != 52:
            raise ValueError("Staged crosswalk row-count validation failed")
    os.replace(STAGING, OUTPUT)
    print(f"PROMOTED {OUTPUT}")
    print(
        f"MATCHED_SDRS {len(records)}; LUT_FILE_REFERENCES {len(lut_rows)}; NEW_METADATA_FETCHES {len(tasks)}"
    )
    print("NO_FULL_GRANULE_DOWNLOADS; NO_RAW_OR_PRODUCTION_MODIFICATIONS")


if __name__ == "__main__":
    main()
