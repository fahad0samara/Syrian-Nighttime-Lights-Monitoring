from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/merra2_hourly_aerosol_syria_pilot_2026_12_06"
)
CSV_PATH = EVIDENCE / "merra2_m2t1nxaer_20240813_syria_bbox_hourly_3vars.csv"
JSON_PATH = EVIDENCE / "merra2_hourly_aerosol_syria_pilot_2026_12_06.json"
EXPECTED_VARIABLES = {"DUEXTTAU", "DUCMASS", "DUSMASS"}


def validate() -> dict:
    summary = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    with CSV_PATH.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    counts = {name: 0 for name in EXPECTED_VARIABLES}
    for row in rows:
        variable = row["variable"]
        if variable not in counts:
            raise ValueError(f"Unexpected variable: {variable}")
        counts[variable] += 1
        if not (32.0 <= float(row["latitude"]) <= 38.0):
            raise ValueError("Latitude outside requested Syria subset")
        if not (35.0 <= float(row["longitude"]) <= 42.5):
            raise ValueError("Longitude outside requested Syria subset")
    expected = 4056
    if counts != {name: expected for name in EXPECTED_VARIABLES}:
        raise ValueError(f"Unexpected scalar counts: {counts}")
    if len(rows) != 12168:
        raise ValueError(f"Unexpected total scalar values: {len(rows)}")
    if summary["time_axis"]["first_timestamp_utc"] != "2024-08-13T00:30:00Z":
        raise ValueError("Unexpected first timestamp")
    if summary["time_axis"]["last_timestamp_utc"] != "2024-08-13T23:30:00Z":
        raise ValueError("Unexpected last timestamp")
    return {
        "status": "PASS",
        "total_scalar_values": len(rows),
        "values_per_variable": counts,
    }


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2))
