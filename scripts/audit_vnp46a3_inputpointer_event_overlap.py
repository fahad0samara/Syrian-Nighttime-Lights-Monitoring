from __future__ import annotations

import calendar
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import h5py

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "rasters"
OUT = ROOT / "data" / "readiness" / "project_closure_2026_11"

# Date windows are copied from the NASA LDOPE event screening documented in
# audit_known_calibration_event_2024.py. These are overlap windows, not
# assertions that every daily input or Syria pixel was affected.
EVENTS = [
    (
        "TM_NPP_L1B_24031",
        date(2024, 1, 30),
        date(2024, 1, 31),
        "SNPP X-band downlink gap",
    ),
    (
        "TM_NPP_L1B_24116",
        date(2024, 4, 24),
        date(2024, 4, 24),
        "SNPP SBC lockup / data delay",
    ),
    (
        "TM_NPP_L1B_24149",
        date(2024, 5, 25),
        date(2024, 6, 3),
        "SNPP GPS/geolocation degradation and L2+ product suspension through June 3",
    ),
    (
        "TM_NPP_L1B_24194",
        date(2024, 7, 9),
        date(2024, 7, 16),
        "SNPP GPS/geolocation outage",
    ),
    (
        "TM_NPP_L1B_24208",
        date(2024, 7, 24),
        date(2024, 7, 29),
        "SNPP CDP reset anomaly",
    ),
    (
        "TM_NPP_L1B_24248",
        date(2024, 8, 30),
        date(2024, 8, 30),
        "SNPP downlink data gap",
    ),
    (
        "TM_NPP_L1B_24284",
        date(2024, 8, 13),
        date(2024, 10, 5),
        "Black Marble calibration-coefficient anomaly (VNP46A2 window)",
    ),
    (
        "TM_NPP_L1B_24269",
        date(2024, 9, 26),
        date(2024, 9, 27),
        "SNPP GPS/geolocation outage",
    ),
    (
        "TM_NPP_L1B_24309",
        date(2024, 11, 2),
        date(2024, 11, 4),
        "SNPP GPS/geolocation degradation",
    ),
    (
        "TM_NPP_L1B_25020",
        date(2025, 1, 20),
        date(2025, 1, 20),
        "SNPP downlink data gap",
    ),
    (
        "TM_NPP_L1B_25069_BRDF",
        date(2025, 2, 10),
        date(2025, 2, 27),
        "DNB BRDF input reprocessing window",
    ),
    (
        "TM_NPP_L1B_25069_XCAL",
        date(2025, 3, 3),
        date(2025, 3, 6),
        "Cross-calibrated L1B input reprocessing window",
    ),
]

GRANULE_RE = re.compile(
    r"VNP46A3\.A(?P<year>\d{4})(?P<doy>\d{3})\."
    r"(?P<tile>h2[12]v05)\.002\."
)
INPUT_RE = re.compile(
    r"(?P<product>VNP46A[12])\.A(?P<year>\d{4})(?P<doy>\d{3})\."
    r"(?P<tile>h2[12]v05)\.(?P<collection>\d{3})\."
    r"(?P<production>\d{13})\.h5"
)


def main():
    outputs = [
        OUT / "vnp46a3_inputpointer_event_overlap_monthly_v2.csv",
        OUT / "vnp46a3_inputpointer_daily_inputs_v2.csv",
        OUT / "vnp46a3_inputpointer_event_overlap_summary_v2.json",
    ]
    existing = [p for p in outputs if p.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing evidence: "
            + ", ".join(p.name for p in existing)
        )
    OUT.mkdir(parents=True, exist_ok=True)

    granule_rows: list[dict] = []
    input_rows: list[dict] = []
    for path in sorted(RAW.glob("VNP46A3.A*.h5")):
        match = GRANULE_RE.search(path.name)
        if not match:
            continue
        month_start = datetime.strptime(
            match.group("year") + match.group("doy"), "%Y%j"
        ).date()
        month = month_start.strftime("%Y-%m")
        if month not in {
            f"{y}-{m:02d}"
            for y, m in [
                (2024, 1),
                (2024, 4),
                (2024, 5),
                (2024, 6),
                (2024, 7),
                (2024, 8),
                (2024, 9),
                (2024, 10),
                (2024, 11),
                (2025, 1),
                (2025, 2),
                (2025, 3),
            ]
        }:
            continue

        with h5py.File(path, "r") as h:
            raw_pointer = h.attrs.get("InputPointer")
            production_time = h.attrs.get("ProductionTime")
            if isinstance(raw_pointer, bytes):
                pointer = raw_pointer.decode("utf-8", errors="replace")
            else:
                pointer = str(raw_pointer or "")
            if isinstance(production_time, bytes):
                production_time = production_time.decode("utf-8", errors="replace")
            else:
                production_time = (
                    str(production_time) if production_time is not None else ""
                )

        parsed = []
        malformed = []
        for token in filter(None, pointer.split(",")):
            item = INPUT_RE.fullmatch(token.strip())
            if not item:
                malformed.append(token.strip())
                continue
            day = datetime.strptime(
                item.group("year") + item.group("doy"), "%Y%j"
            ).date()
            production_stamp = item.group("production")
            production_date = datetime.strptime(production_stamp[:7], "%Y%j").date()
            row = {
                "monthly_granule": path.name,
                "month": month,
                "tile": match.group("tile"),
                "product": item.group("product"),
                "input_date": day.isoformat(),
                "input_doy": item.group("doy"),
                "input_granule": token.strip(),
                "input_collection": item.group("collection"),
                "input_production_timestamp": production_stamp,
                "input_production_date": production_date.isoformat(),
            }
            overlaps = [
                event_id for event_id, start, end, _ in EVENTS if start <= day <= end
            ]
            row["overlapping_event_ids"] = ";".join(overlaps)
            parsed.append(row)
            input_rows.append(row)

        days_by_product = {
            product: sorted(
                {r["input_date"] for r in parsed if r["product"] == product}
            )
            for product in ("VNP46A1", "VNP46A2")
        }
        expected_days = {
            date(month_start.year, month_start.month, d).isoformat()
            for d in range(
                1, calendar.monthrange(month_start.year, month_start.month)[1] + 1
            )
        }
        event_overlaps = {}
        for event_id, start, end, label in EVENTS:
            matching = sorted(
                {
                    r["input_date"]
                    for r in parsed
                    if start <= date.fromisoformat(r["input_date"]) <= end
                }
            )
            if matching:
                event_overlaps[event_id] = {
                    "label": label,
                    "input_dates": matching,
                    "products": sorted(
                        {r["product"] for r in parsed if r["input_date"] in matching}
                    ),
                }

        a1_days, a2_days = (
            set(days_by_product["VNP46A1"]),
            set(days_by_product["VNP46A2"]),
        )
        granule_rows.append(
            {
                "month": month,
                "tile": match.group("tile"),
                "monthly_granule": path.name,
                "monthly_production_time": production_time,
                "inputpointer_present": bool(pointer),
                "inputpointer_token_count": len(parsed) + len(malformed),
                "malformed_input_tokens": len(malformed),
                "vnp46a1_input_count": sum(r["product"] == "VNP46A1" for r in parsed),
                "vnp46a2_input_count": sum(r["product"] == "VNP46A2" for r in parsed),
                "vnp46a1_unique_dates": len(a1_days),
                "vnp46a2_unique_dates": len(a2_days),
                "expected_calendar_days": len(expected_days),
                "vnp46a1_missing_dates": ";".join(sorted(expected_days - a1_days)),
                "vnp46a2_missing_dates": ";".join(sorted(expected_days - a2_days)),
                "a1_a2_date_sets_equal": a1_days == a2_days,
                "event_overlap_count": len(event_overlaps),
                "event_overlap_ids": ";".join(sorted(event_overlaps)),
                "event_overlap_dates": ";".join(
                    sorted(
                        {d for e in event_overlaps.values() for d in e["input_dates"]}
                    )
                ),
                "inputpointer_hash_sha256": hashlib.sha256(
                    pointer.encode("utf-8")
                ).hexdigest(),
            }
        )

    if not granule_rows:
        raise SystemExit("No target VNP46A3 granules found")
    if any(r["malformed_input_tokens"] for r in granule_rows):
        raise SystemExit(
            "Malformed InputPointer tokens found; inspect before interpreting"
        )
    if any(not r["inputpointer_present"] for r in granule_rows):
        raise SystemExit("One or more monthly granules lack InputPointer")
    # Differences between A1 and A2 input date sets are retained as findings.
    # They are not treated as fatal because upstream product availability can differ.

    for target, rows in zip(outputs[:2], (granule_rows, input_rows)):
        with target.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    event_totals = {}
    for event_id, start, end, label in EVENTS:
        matching = [
            r for r in input_rows if start <= date.fromisoformat(r["input_date"]) <= end
        ]
        expected_keys = set()
        for granule in granule_rows:
            month_start = date.fromisoformat(granule["month"] + "-01")
            month_end = date(
                month_start.year,
                month_start.month,
                calendar.monthrange(month_start.year, month_start.month)[1],
            )
            overlap_start, overlap_end = max(start, month_start), min(end, month_end)
            if overlap_start <= overlap_end:
                day = overlap_start
                while day <= overlap_end:
                    for product in ("VNP46A1", "VNP46A2"):
                        expected_keys.add(
                            (granule["monthly_granule"], product, day.isoformat())
                        )
                    day = date.fromordinal(day.toordinal() + 1)
        present_keys = {
            (r["monthly_granule"], r["product"], r["input_date"]) for r in matching
        }
        missing_keys = sorted(expected_keys - present_keys)
        if expected_keys:
            event_totals[event_id] = {
                "label": label,
                "window_start": start.isoformat(),
                "window_end": end.isoformat(),
                "expected_daily_input_records": len(expected_keys),
                "present_daily_input_records": len(present_keys),
                "missing_expected_daily_input_records": len(missing_keys),
                "missing_expected_inputs": [
                    {"monthly_granule": g, "product": p, "input_date": d}
                    for g, p, d in missing_keys
                ],
                "unique_input_dates_present": sorted(
                    {r["input_date"] for r in matching}
                ),
                "monthly_granules": sorted({r["monthly_granule"] for r in matching}),
                "products_present": dict(Counter(r["product"] for r in matching)),
            }

    expected_daily_records = sum(
        int(r["expected_calendar_days"]) * 2 for r in granule_rows
    )
    summary = {
        "audit": "Read-only extraction of VNP46A3 global InputPointer metadata for NASA event-window daily-input overlap",
        "monthly_granules_audited": len(granule_rows),
        "daily_input_records": len(input_rows),
        "expected_daily_input_records_if_all_calendar_days_listed": expected_daily_records,
        "missing_daily_input_records_vs_full_month_expectation": expected_daily_records
        - len(input_rows),
        "target_months": sorted({r["month"] for r in granule_rows}),
        "tiles": sorted({r["tile"] for r in granule_rows}),
        "all_granules_have_inputpointer": all(
            r["inputpointer_present"] for r in granule_rows
        ),
        "all_input_tokens_parse": all(
            r["malformed_input_tokens"] == 0 for r in granule_rows
        ),
        "a1_a2_daily_date_sets_equal": all(
            r["a1_a2_date_sets_equal"] for r in granule_rows
        ),
        "all_daily_inputs_cover_full_calendar_month": all(
            not r["vnp46a1_missing_dates"] and not r["vnp46a2_missing_dates"]
            for r in granule_rows
        ),
        "monthly_granule_production_time_range": [
            min(r["monthly_production_time"] for r in granule_rows),
            max(r["monthly_production_time"] for r in granule_rows),
        ],
        "event_input_overlaps": event_totals,
        "interpretation_limits": [
            "InputPointer establishes the daily granule filenames declared as inputs by the monthly VNP46A3 metadata; it does not establish the pixel-level impact of a known issue.",
            "Filename production timestamps and collection identifiers are recorded but do not independently prove corrected calibration, successful reprocessing, or science-team disposition.",
            "Daily date overlap is a lineage flag for follow-up, not evidence that every daily granule or every Syria pixel is contaminated.",
            "No raw HDF5, monthly production output, or existing evidence file was modified.",
        ],
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "existing_evidence_overwritten": False,
        "outputs": [str(p.relative_to(ROOT)) for p in outputs],
    }
    outputs[2].write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "monthly_granules_audited": summary["monthly_granules_audited"],
                "daily_input_records": summary["daily_input_records"],
                "event_ids_with_input_overlap": sorted(event_totals),
                "all_inputpointer_present": summary["all_granules_have_inputpointer"],
                "all_tokens_parse": summary["all_input_tokens_parse"],
                "full_month_coverage": summary[
                    "all_daily_inputs_cover_full_calendar_month"
                ],
                "outputs": summary["outputs"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
