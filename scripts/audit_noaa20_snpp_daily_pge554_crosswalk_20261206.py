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
OUTPUT = CLOSURE / "noaa20_snpp_daily_pge554_crosswalk_2026_12_06"
STAGING = CLOSURE / "noaa20_snpp_daily_pge554_crosswalk_2026_12_06.staging"
CMR = "https://cmr.earthdata.nasa.gov/search/granules.json"
PCR_URL = "https://modaps.modaps.eosdis.nasa.gov/cgi-bin/PCR_detail.cgi?file=/VNP/VNP_PCR24-016.dat"
THREAD = local()


def parse_das(text: str) -> dict:
    if "Attributes {" not in text:
        raise ValueError("Not a DAS document")

    def one(pattern: str) -> str | None:
        values = sorted(set(re.findall(pattern, text, re.I)))
        return values[0] if len(values) == 1 else None

    result = {
        "pge_name": one(r'String\s+PGE_Name\s+"([^"]+)"'),
        "pge_version": one(r'String\s+PGEVersion\s+"([^"]+)"'),
        "algorithm_version": one(r'String\s+AlgorithmVersion\s+"([^"]+)"'),
        "production_time": one(r'String\s+ProductionTime\s+"([^"]+)"'),
    }
    for dataset, field in (
        ("DNB_At_Sensor_Radiance", "scale_factor"),
        ("Sensor_Zenith", "valid_min"),
        ("Moon_Phase_Angle", "valid_min"),
    ):
        block = re.search(r"/Data%20Fields/" + dataset + r"\s*\{([^}]*)\}", text, re.I)
        value = (
            re.search(
                r"(?:Float32|Float64|Int32|Int16)\s+" + field + r"\s+([^;]+);",
                block.group(1),
                re.I,
            )
            if block
            else None
        )
        result[f"{dataset}_{field}"] = value.group(1).strip() if value else None
    return result


def session() -> requests.Session:
    if not hasattr(THREAD, "session"):
        THREAD.session = requests.Session()
        token = None
        for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
            item = line.strip()
            if item and not item.startswith("#") and "=" in item:
                key, value = item.split("=", 1)
                if key.strip() == "EARTHDATA_TOKEN":
                    token = value.strip().strip("\"'")
        if not token:
            raise RuntimeError("EARTHDATA_TOKEN not configured")
        THREAD.session.headers.update({"Authorization": f"Bearer {token}"})
    return THREAD.session


def fetch_one(product: str, day: str, doy: str, staging: Path) -> dict:
    params = {
        "short_name": product,
        "temporal": f"{day}T00:00:00Z,{day}T23:59:59Z",
        "bounding_box": "35,32,43,38",
        "page_size": 200,
    }
    cmr = requests.get(CMR, params=params, timeout=45)
    cmr.raise_for_status()
    entries = cmr.json().get("feed", {}).get("entry", [])
    expected = f"{product}.A{doy}.h21v05."
    matches = [
        entry
        for entry in entries
        if entry.get("producer_granule_id", "").startswith(expected)
    ]
    if len(matches) != 1:
        raise ValueError(
            f"Expected one h21v05 granule for {product} {day}; found {len(matches)}"
        )
    entry = matches[0]
    opendap = next(
        (
            link.get("href")
            for link in entry.get("links", [])
            if "opendap" in link.get("href", "").lower()
            and link.get("href", "").endswith(".html")
        ),
        None,
    )
    if not opendap:
        raise ValueError(f"No OPeNDAP link for {entry.get('producer_granule_id')}")
    url = opendap[:-5] + ".das"
    response = session().get(url, timeout=(8, 30))
    response.raise_for_status()
    body = response.content
    parsed = parse_das(body.decode("utf-8", errors="replace"))
    name = entry["producer_granule_id"]
    snapshot = staging / "das_snapshots" / (name + ".das")
    with snapshot.open("xb") as stream:
        stream.write(body)
    return {
        "date": day,
        "product": product,
        "platform": "NOAA-20" if product == "VJ146A1" else "Suomi-NPP",
        "granule_id": name,
        "cmr_updated": entry.get("updated"),
        "opendap_url": url,
        "http_status": response.status_code,
        "response_bytes": len(body),
        "das_sha256": hashlib.sha256(body).hexdigest(),
        "snapshot_path": str(
            (OUTPUT / snapshot.relative_to(staging)).relative_to(ROOT)
        ).replace("\\", "/"),
        **parsed,
    }


def main() -> dict:
    if OUTPUT.exists() or STAGING.exists():
        raise FileExistsError(
            "Refusing to overwrite existing output or staging directory"
        )
    STAGING.mkdir()
    (STAGING / "das_snapshots").mkdir()
    tasks = [
        (product, day, datetime.strptime(day, "%Y-%m-%d").strftime("%Y%j"))
        for product in ("VJ146A1", "VNP46A1")
        for day in ("2024-11-18", "2024-11-19")
    ]
    rows, errors = [], []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {
            pool.submit(fetch_one, product, day, doy, STAGING): (product, day)
            for product, day, doy in tasks
        }
        for future in as_completed(futures):
            try:
                rows.append(future.result())
            except Exception as exc:
                errors.append(
                    {"task": futures[future], "error": f"{type(exc).__name__}: {exc}"}
                )
    if errors:
        (STAGING / "fetch_errors.json").write_text(
            json.dumps(errors, indent=2) + "\n", encoding="utf-8"
        )
        raise RuntimeError(f"{len(errors)} metadata requests failed; staging retained")
    rows.sort(key=lambda row: (row["date"], row["platform"]))
    for row in rows:
        expected = "2.0.13" if row["date"] == "2024-11-18" else "2.0.14"
        if row["pge_name"] != "PGE554" or row["pge_version"] != expected:
            raise ValueError(
                f"Unexpected PGE version for {row['granule_id']}: {row['pge_version']}"
            )
        scale = row["DNB_At_Sensor_Radiance_scale_factor"]
        if row["date"] == "2024-11-18" and scale is not None:
            raise ValueError("Unexpected DNB scale_factor before PGE 2.0.14")
        if row["date"] == "2024-11-19" and scale not in {"1.", "1.0", "1"}:
            raise ValueError("PGE 2.0.14 DNB scale_factor is not 1")
    fields = list(rows[0])
    with (STAGING / "daily_pge554_crosswalk.csv").open(
        "x", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "records": len(rows),
        "platforms": sorted({row["platform"] for row in rows}),
        "pge_versions_by_date": {
            day: sorted({row["pge_version"] for row in rows if row["date"] == day})
            for day in ("2024-11-18", "2024-11-19")
        },
        "same_pge_version_across_platforms_both_dates": all(
            len({row["pge_version"] for row in rows if row["date"] == day}) == 1
            for day in ("2024-11-18", "2024-11-19")
        ),
        "pre_change_scale_factor_absent_both_platforms": all(
            row["DNB_At_Sensor_Radiance_scale_factor"] is None
            for row in rows
            if row["date"] == "2024-11-18"
        ),
        "post_change_scale_factor_one_both_platforms": all(
            row["DNB_At_Sensor_Radiance_scale_factor"] in {"1.", "1.0", "1"}
            for row in rows
            if row["date"] == "2024-11-19"
        ),
        "official_pcr": "VNP 24-016",
        "official_pcr_url": PCR_URL,
        "interpretation": "Both NOAA-20 and Suomi-NPP daily VNP46A1-family products transition from PGE554 2.0.13 on 2024-11-18 to PGE554 2.0.14 on 2024-11-19. The DNB_At_Sensor_Radiance scale_factor is absent in the pre-change metadata and explicitly 1.0 in the post-change metadata on both platforms. NASA PCR 24-016 describes this as a product-attribute correction, not a radiance calibration/LUT change. This synchronized metadata change does not explain the cross-platform bias by itself; downstream scale handling should remain documented as a potential data-interpretation consideration.",
        "raw_granules_downloaded": 0,
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
    }
    (STAGING / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    md = [
        "# Daily PGE554 cross-platform metadata check",
        "",
        f"Created UTC: {summary['created_utc']}",
        "",
        "| Acquisition date | NOAA-20 PGE | Suomi-NPP PGE | DNB radiance scale factor |",
        "|---|---:|---:|---:|",
    ]
    for day in ("2024-11-18", "2024-11-19"):
        subset = [row for row in rows if row["date"] == day]
        md.append(
            f"| {day} | {next(row['pge_version'] for row in subset if row['platform'] == 'NOAA-20')} | {next(row['pge_version'] for row in subset if row['platform'] == 'Suomi-NPP')} | {next((row['DNB_At_Sensor_Radiance_scale_factor'] or 'not present' for row in subset if row['platform'] == 'NOAA-20'))} / {next((row['DNB_At_Sensor_Radiance_scale_factor'] or 'not present' for row in subset if row['platform'] == 'Suomi-NPP'))} |"
        )
    md += [
        "",
        "NASA PCR 24-016 says PGE554 2.0.14 revised the DNB_At_Sensor_Radiance scale_factor attribute to 1 and was implemented for C2 NPP and JPSS1 starting 2024-11-19. The OPeNDAP metadata independently confirms the same date/version/attribute transition on both platforms. This is not a calibration-LUT identifier or evidence of radiance calibration correction.",
        "",
        f"Official source: {PCR_URL}",
        "",
        "No full granules downloaded; no raw or production data modified.",
        "",
    ]
    (STAGING / "README.md").write_text("\n".join(md), encoding="utf-8")
    STAGING.rename(OUTPUT)
    return summary


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
