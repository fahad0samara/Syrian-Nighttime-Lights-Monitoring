from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
SOURCE_DIR = CLOSURE / "noaa20_daily_input_chain_metadata_2026_12_06"
OUTPUT = CLOSURE / "noaa20_sdr_lut_source_crosswalk_2026_12_06"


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


def _scalar(row: dict, key: str) -> str:
    try:
        values = json.loads(row.get(key, "[]"))
    except (TypeError, json.JSONDecodeError):
        return row.get(key, "")
    return values[0] if isinstance(values, list) and values else ""


def build_crosswalk() -> tuple[list[dict], list[dict]]:
    with (SOURCE_DIR / "sdr_input_metadata.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        source_rows = list(csv.DictReader(stream))
    if len(source_rows) != 16:
        raise ValueError(f"Expected 16 SDR metadata records, found {len(source_rows)}")

    records, lut_rows = [], []
    for row in sorted(
        source_rows, key=lambda item: (item["sdr_product"], item["granule_id"])
    ):
        snapshot = ROOT / row["snapshot_path"]
        raw = snapshot.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != row["das_sha256"]:
            raise ValueError(f"Snapshot SHA-256 mismatch: {row['granule_id']}")
        text = raw.decode("utf-8", errors="replace")
        source = parse_string_attribute(text, "source")
        history = parse_string_attribute(text, "history")
        if not source or not history:
            raise ValueError(f"Missing source/history: {row['granule_id']}")
        names = parse_lut_names(source)
        if not names:
            raise ValueError(f"No source LUT names: {row['granule_id']}")
        parsed = [parse_lut_filename(name) for name in names]
        day = (
            datetime.strptime(row["granule_id"].split(".")[1][1:], "%Y%j")
            .date()
            .isoformat()
        )
        record = {
            "date": day,
            "source_daily_granule": row["source_daily_granule"],
            "sdr_product": row["sdr_product"],
            "granule_id": row["granule_id"],
            "collection": row["collection"],
            "pge_name": _scalar(row, "pge_name"),
            "pge_version": _scalar(row, "pge_version"),
            "algorithm_version": _scalar(row, "algorithm_version"),
            "production_time": _scalar(row, "production_time"),
            "processing_center": _scalar(row, "processing_center"),
            "history_pcf": history,
            "source_lut_count": len(names),
            "source_lut_filenames": ";".join(names),
            "source_lut_families": ";".join(family for family, _ in parsed),
            "source_lut_versions": ";".join(version for _, version in parsed),
            "snapshot_path": row["snapshot_path"],
            "snapshot_sha256": digest,
        }
        records.append(record)
        for name, (family, version) in zip(names, parsed):
            lut_rows.append(
                {
                    "date": day,
                    "source_daily_granule": row["source_daily_granule"],
                    "sdr_product": row["sdr_product"],
                    "sdr_granule_id": row["granule_id"],
                    "pge_name": record["pge_name"],
                    "pge_version": record["pge_version"],
                    "history_pcf": history,
                    "lut_family": family,
                    "lut_version": version,
                    "lut_filename": name,
                    "snapshot_sha256": digest,
                }
            )
    return records, lut_rows


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing evidence: {OUTPUT}")
    records, lut_rows = build_crosswalk()
    OUTPUT.mkdir()
    for filename, rows in (
        ("sdr_lut_crosswalk.csv", records),
        ("sdr_lut_files.csv", lut_rows),
    ):
        with (OUTPUT / filename).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(f"Wrote {len(records)} SDR records and {len(lut_rows)} LUT references")


if __name__ == "__main__":
    main()
