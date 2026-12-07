from __future__ import annotations

import csv
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from threading import local

import requests

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
MONTHLY_SNAPSHOTS = (
    CLOSURE / "noaa20_opendap_global_metadata_provenance_2026_12_06/das_snapshots"
)
OUTPUT = CLOSURE / "noaa20_daily_input_chain_metadata_2026_12_06"
STAGING = CLOSURE / "noaa20_daily_input_chain_metadata_2026_12_06.staging"
THREAD = local()
SAMPLES = {
    "VJ146A1": [
        "2024-08-13",
        "2024-08-31",
        "2024-09-15",
        "2024-09-18",
        "2024-09-19",
        "2024-09-20",
        "2024-09-28",
        "2024-10-11",
    ],
    "VJ146A2": [
        "2024-08-13",
        "2024-08-31",
        "2024-09-15",
        "2024-09-18",
        "2024-09-19",
        "2024-09-20",
        "2024-09-28",
        "2024-10-05",
        "2024-10-11",
    ],
}
MONTHLY_FILES = [
    "VJ146A3.A2024214.h21v05.*.h5.das",
    "VJ146A3.A2024245.h21v05.*.h5.das",
    "VJ146A3.A2024275.h21v05.*.h5.das",
]


def parse_attrs(text: str) -> dict:
    if "Attributes {" not in text:
        raise ValueError("Not an OPeNDAP DAS document")
    fields = {
        "PGE_Name": "pge_name",
        "PGEVersion": "pge_version",
        "PGENumber": "pge_number",
        "AlgorithmVersion": "algorithm_version",
        "PlatformShortName": "platform_short_name",
        "ProductionTime": "production_time",
        "ProcessingCenter": "processing_center",
        "LocalGranuleID": "local_granule_id",
        "history": "history",
        "source": "source",
    }
    attrs = {
        output_key: sorted(
            set(
                re.findall(
                    r"String\s+" + re.escape(input_key) + r'\s+"([^"]+)"',
                    text,
                    re.I,
                )
            )
        )
        for input_key, output_key in fields.items()
    }
    attrs["input_pointer_refs"] = sorted(
        set(re.findall(r"VJ10[23][A-Z0-9_]+\.A\d{7}\.\d{4}\.\d{3}\.\d{13}\.nc", text))
    )
    attrs["lut_mentions"] = [
        item.strip()
        for source_value in attrs["source"]
        for item in source_value.split(",")
        if "_LUT_" in item
        or re.search(r"look.?up.?table|calibration.?table", item, re.I)
    ]
    block = re.search(r"/Data%20Fields/Sensor_Zenith\s*\{([^}]*)\}", text, re.I)
    attrs["sensor_zenith_valid_min_raw"] = (
        re.search(r"Int32\s+valid_min\s+(-?\d+)", block.group(1)).group(1)
        if block and re.search(r"Int32\s+valid_min\s+(-?\d+)", block.group(1))
        else None
    )
    attrs["sensor_zenith_valid_max_raw"] = (
        re.search(r"Int32\s+valid_max\s+(-?\d+)", block.group(1)).group(1)
        if block and re.search(r"Int32\s+valid_max\s+(-?\d+)", block.group(1))
        else None
    )
    return attrs


def load_token() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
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
    response = THREAD.session.get(url, timeout=(8, 30))
    response.raise_for_status()
    if b"Attributes {" not in response.content:
        raise ValueError(f"Invalid DAS response: {url}")
    return response.content, response.status_code


def build_daily_inventory() -> dict[tuple[str, str], dict]:
    found = {}
    for pattern in MONTHLY_FILES:
        matches = list(MONTHLY_SNAPSHOTS.glob(pattern))
        if len(matches) != 1:
            raise FileNotFoundError(
                f"Expected one monthly snapshot for {pattern}; found {len(matches)}"
            )
        text = matches[0].read_text(encoding="utf-8", errors="replace")
        names = sorted(
            set(re.findall(r"VJ146A[12]\.A\d{7}\.h21v05\.002\.\d{13}\.h5", text))
        )
        for name in names:
            match = re.search(r"(VJ146A[12])\.A(\d{4})(\d{3})\.", name)
            day = (
                datetime.strptime(match.group(2) + match.group(3), "%Y%j")
                .date()
                .isoformat()
            )
            found[(match.group(1), day)] = {
                "product": match.group(1),
                "date": day,
                "granule_id": name,
                "collection": "5200",
            }
    return found


def main() -> dict:
    if OUTPUT.exists() or STAGING.exists():
        raise FileExistsError(
            "Refusing to overwrite existing output or staging directory"
        )
    token = load_token()
    daily_inventory = build_daily_inventory()
    tasks = []
    for product, days in SAMPLES.items():
        for day in days:
            record = daily_inventory.get((product, day))
            if record is None:
                raise ValueError(
                    f"Missing daily input in monthly InputPointer: {product} {day}"
                )
            doy = datetime.strptime(day, "%Y-%m-%d").strftime("%Y%j")
            year, day_of_year = doy[:4], doy[4:]
            url = f"https://ladsweb.modaps.eosdis.nasa.gov/opendap/RemoteResources/laads/allData/5200/{product}/{year}/{day_of_year}/{record['granule_id']}.das"
            tasks.append({**record, "url": url, "kind": "daily_black_marble"})
    STAGING.mkdir()
    daily_dir = STAGING / "daily_das_snapshots"
    sdr_dir = STAGING / "sdr_das_snapshots"
    daily_dir.mkdir()
    sdr_dir.mkdir()
    records, errors = [], []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fetch_das, item["url"], token): item for item in tasks}
        for future in as_completed(futures):
            item = futures[future]
            try:
                body, status = future.result()
                attrs = parse_attrs(body.decode("utf-8", errors="replace"))
                snapshot = daily_dir / (item["granule_id"] + ".das")
                with snapshot.open("xb") as stream:
                    stream.write(body)
                records.append(
                    {
                        **item,
                        "http_status": status,
                        "response_bytes": len(body),
                        "das_sha256": hashlib.sha256(body).hexdigest(),
                        "snapshot_path": str(
                            (OUTPUT / snapshot.relative_to(STAGING)).relative_to(ROOT)
                        ).replace("\\", "/"),
                        **attrs,
                    }
                )
            except Exception as exc:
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
            f"{len(errors)} daily metadata requests failed; staging retained"
        )
    records.sort(key=lambda row: (row["product"], row["date"]))
    sdr_tasks = []
    for row in records:
        if row["product"] == "VJ146A1":
            for sdr in ("VJ102DNB", "VJ103DNB"):
                match = next(
                    (
                        name
                        for name in row["input_pointer_refs"]
                        if name.startswith(sdr + ".")
                    ),
                    None,
                )
                if match:
                    m = re.search(r"\.A(\d{4})(\d{3})\.", match)
                    year, day_of_year = m.groups()
                    url = f"https://ladsweb.modaps.eosdis.nasa.gov/opendap/RemoteResources/laads/allData/5201/{sdr}/{year}/{day_of_year}/{match}.das"
                    sdr_tasks.append(
                        {
                            "source_daily_granule": row["granule_id"],
                            "sdr_product": sdr,
                            "granule_id": match,
                            "url": url,
                            "collection": "5201",
                        }
                    )
    sdr_records = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {
            pool.submit(fetch_das, item["url"], token): item for item in sdr_tasks
        }
        for future in as_completed(futures):
            item = futures[future]
            try:
                body, status = future.result()
                attrs = parse_attrs(body.decode("utf-8", errors="replace"))
                snapshot = sdr_dir / (item["granule_id"] + ".das")
                with snapshot.open("xb") as stream:
                    stream.write(body)
                sdr_records.append(
                    {
                        **item,
                        "http_status": status,
                        "response_bytes": len(body),
                        "das_sha256": hashlib.sha256(body).hexdigest(),
                        "snapshot_path": str(
                            (OUTPUT / snapshot.relative_to(STAGING)).relative_to(ROOT)
                        ).replace("\\", "/"),
                        **attrs,
                    }
                )
            except Exception as exc:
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
            f"{len(errors)} SDR metadata requests failed; staging retained"
        )
    sdr_records.sort(key=lambda row: (row["source_daily_granule"], row["sdr_product"]))

    def write_rows(name: str, rows: list[dict]) -> None:
        fields = list(rows[0])
        with (STAGING / name).open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        key: json.dumps(value, ensure_ascii=False)
                        if isinstance(value, list)
                        else value
                        for key, value in row.items()
                    }
                )

    write_rows("daily_input_metadata.csv", records)
    write_rows("sdr_input_metadata.csv", sdr_records)
    a1 = {row["date"]: row for row in records if row["product"] == "VJ146A1"}
    a2 = [row for row in records if row["product"] == "VJ146A2"]
    summary = {
        "audit": "NOAA-20 VJ146A1/A2 daily input and selected SDR metadata provenance audit",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "daily_granules_reviewed": len(records),
        "sdr_granules_reviewed": len(sdr_records),
        "daily_pge_version_counts": {
            product: {
                version: sum(
                    row["pge_version"] == [version]
                    for row in records
                    if row["product"] == product
                )
                for version in sorted(
                    {
                        row["pge_version"][0]
                        for row in records
                        if row["product"] == product
                    }
                )
            }
            for product in SAMPLES
        },
        "a1_transition": {
            "2024-09-18": a1["2024-09-18"]["pge_version"][0],
            "2024-09-19": a1["2024-09-19"]["pge_version"][0],
            "sensor_zenith_valid_min_raw_2024_09_18": int(
                a1["2024-09-18"]["sensor_zenith_valid_min_raw"]
            ),
            "sensor_zenith_valid_min_raw_2024_09_19": int(
                a1["2024-09-19"]["sensor_zenith_valid_min_raw"]
            ),
            "sensor_zenith_scale_factor": 0.01,
        },
        "a2_sampled_versions": sorted({row["pge_version"][0] for row in a2}),
        "daily_records_with_lut_mentions": sum(
            bool(row["lut_mentions"]) for row in records
        ),
        "sdr_records_with_lut_mentions": sum(
            bool(row["lut_mentions"]) for row in sdr_records
        ),
        "sdr_pge_versions": sorted(
            {version for row in sdr_records for version in row["pge_version"]}
        ),
        "sdr_history_samples": [
            {"granule_id": row["granule_id"], "history": row["history"]}
            for row in sdr_records
            if row["history"]
        ],
        "interpretation": "NASA PCR VNP 24-011 identifies the PGE554 2.0.13 change as a Sensor_Zenith valid_min metadata correction to 0, implemented for JPSS-1 starting with data from 2024-09-19. The matched daily granules show the exact 2.0.12/-9000 to 2.0.13/0 transition across 18-19 September. This is not evidence of a radiance calibration or LUT change. PGE555 2.0.4 is unchanged across the sampled A2 dates. Selected upstream SDR metadata exposes PGE502/3.0.30 and calibration executable history but no explicit LUT identifier. The calibration LUT remains unknown.",
        "official_nasa_pcr": "https://modaps.modaps.eosdis.nasa.gov/cgi-bin/PCR_detail.cgi?file=/VNP/VNP_PCR24-011.dat",
        "raw_granules_downloaded": 0,
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
    }
    (STAGING / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    md = [
        "# NOAA-20 daily input-chain metadata audit",
        "",
        f"Created UTC: {summary['created_utc']}",
        "",
        f"- Daily VJ146A1/A2 granules reviewed: **{len(records)}**.",
        f"- Upstream VJ102DNB/VJ103DNB SDR granules reviewed: **{len(sdr_records)}**.",
        "- VJ146A1 PGE transition: **2.0.12 on 2024-09-18 to 2.0.13 on 2024-09-19**.",
        "- Sensor_Zenith valid_min raw value: **-9000 to 0** (scale factor 0.01; degrees).",
        f"- VJ146A2 sampled PGE version: **{summary['a2_sampled_versions']}**.",
        "",
        "## Scientific interpretation",
        "",
        "NASA MODAPS PCR VNP 24-011 states that PGE554 2.0.13 changed the Sensor_Zenith valid-range minimum from -90 to 0 degrees, with JPSS-1 data starting 2024-09-19. The pre/post DAS metadata confirms raw valid_min -9000 and 0 respectively. This is a metadata-validity correction, not a radiance calibration/LUT correction. The sampled A2 PGE555 version remains 2.0.4. The upstream SDR metadata exposes PGE502 3.0.30 and calibration executable history, but no explicit LUT identifier; LUT provenance remains unresolved.",
        "",
        "## Limitations",
        "",
        "- The daily PGE sample is limited to the listed dates and h21v05 tile; it is not a complete daily archive audit.",
        "- Selected SDR input references are representative, not every contributing orbit/swath.",
        "- No explicit LUT version/identifier or corrected-LUT flag was exposed in the inspected DAS metadata.",
        "- This does not establish a causal explanation for the NOAA-20/SNPP radiance bias.",
        "",
        "## Preservation",
        "",
        "Metadata-only OPeNDAP requests; no full granules downloaded, no raw inputs or production outputs modified.",
        "",
        "## Official source",
        "",
        "- [NASA MODAPS PCR VNP 24-011](https://modaps.modaps.eosdis.nasa.gov/cgi-bin/PCR_detail.cgi?file=/VNP/VNP_PCR24-011.dat)",
        "",
        "## Files",
        "",
        "- `daily_input_metadata.csv` ? selected VJ146A1/A2 daily product metadata.",
        "- `sdr_input_metadata.csv` ? selected upstream SDR metadata.",
        "- `daily_das_snapshots/` and `sdr_das_snapshots/` ? raw DAS response snapshots.",
        "",
    ]
    (STAGING / "README.md").write_text("\n".join(md), encoding="utf-8")
    STAGING.rename(OUTPUT)
    return summary


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
