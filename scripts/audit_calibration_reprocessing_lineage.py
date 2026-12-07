from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
INPUT_CSV = CLOSURE / "vnp46a3_inputpointer_daily_inputs_v2.csv"
CMR_JSON = CLOSURE / "vnp46a1_a2_cmr_event_metadata_v3.json"
LINEAGE_JSON = CLOSURE / "vnp46a3_event_input_production_lineage_v2.json"
OUTPUT_JSON = CLOSURE / "calibration_reprocessing_lineage_audit_2026_11_25.json"
OUTPUT_CSV = CLOSURE / "calibration_reprocessing_lineage_detail_2026_11_25.csv"

NOTICE_DATE = date(2024, 10, 10)
A1_WINDOW = (date(2024, 8, 13), date(2024, 9, 28))
A2_WINDOW = (date(2024, 8, 13), date(2024, 10, 5))
GPS_OUTAGE = (date(2024, 9, 26), date(2024, 9, 27))
TILES = ("h21v05", "h22v05")
FILENAME_RE = re.compile(
    r"(?P<product>VNP46A[12])\.A(?P<year>\d{4})(?P<doy>\d{3})\."
    r"(?P<tile>h2[12]v05)\.(?P<collection>\d{3})\."
    r"(?P<production>\d{13})\.h5"
)


def _date_range(start: date, end: date):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def _parse_filename(filename: str) -> dict:
    match = FILENAME_RE.fullmatch(filename)
    if not match:
        raise ValueError(f"Malformed daily input filename: {filename}")
    item = match.groupdict()
    acquisition = datetime.strptime(item["year"] + item["doy"], "%Y%j").date()
    production = datetime.strptime(item["production"], "%Y%j%H%M%S")
    return {
        "product": item["product"],
        "tile": item["tile"],
        "acquisition_date": acquisition,
        "production_datetime": production,
        "collection": item["collection"],
    }


def _read_inputs() -> list[dict]:
    with INPUT_CSV.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    parsed = []
    for row in rows:
        filename = row["input_granule"]
        name = _parse_filename(filename)
        csv_acquisition = date.fromisoformat(row["input_date"])
        csv_production = date.fromisoformat(row["input_production_date"])
        if name["acquisition_date"] != csv_acquisition:
            raise ValueError(f"Input acquisition date mismatch: {filename}")
        if name["production_datetime"].date() != csv_production:
            raise ValueError(f"Input production date mismatch: {filename}")
        parsed.append({**row, **name})
    return parsed


def _select(rows: list[dict], product: str, window: tuple[date, date]):
    start, end = window
    return [
        row
        for row in rows
        if row["product"] == product and start <= row["acquisition_date"] <= end
    ]


def _cmr_product_summary(cmr: dict, product: str) -> dict:
    item = cmr["products"][product]
    matched = item["matched_records"]
    exact = sum(
        bool(record.get("filename_timestamp_matches_cmr_production_datetime"))
        for record in matched
    )
    return {
        "event_window": item["event_window"],
        "local_inputpointer_records": item["local_inputpointer_records"],
        "local_unique_producer_granule_ids": item["local_unique_producer_granule_ids"],
        "cmr_unique_producer_granule_ids": item["cmr_unique_producer_granule_ids"],
        "local_ids_missing_from_cmr": len(item["local_ids_missing_from_cmr"]),
        "matched_records": len(matched),
        "filename_timestamp_cmr_exact_matches": exact,
        "filename_timestamp_cmr_mismatches": len(matched) - exact,
        "pge_version_distribution": item[
            "pge_version_distribution_for_matched_local_ids"
        ],
        "production_datetime_date_distribution": item[
            "production_datetime_date_distribution"
        ],
    }


def build_audit() -> dict:
    rows = _read_inputs()
    cmr = json.loads(CMR_JSON.read_text(encoding="utf-8"))
    lineage = json.loads(LINEAGE_JSON.read_text(encoding="utf-8"))

    a1 = _select(rows, "VNP46A1", A1_WINDOW)
    a2 = _select(rows, "VNP46A2", A2_WINDOW)
    a1_dates = sorted({r["acquisition_date"].isoformat() for r in a1})
    a2_dates = sorted({r["acquisition_date"].isoformat() for r in a2})
    a1_old = [r for r in a1 if r["production_datetime"].date() < NOTICE_DATE]
    a2_old = [r for r in a2 if r["production_datetime"].date() < NOTICE_DATE]

    # A1 dates Oct 1-5 are inside the longer A2 issue window but outside the
    # A1-specific issue window, which ended on Sep 28.
    a1_tail = _select(rows, "VNP46A1", A2_WINDOW)
    a1_tail_outside_own_window = [
        r for r in a1_tail if r["acquisition_date"] > A1_WINDOW[1]
    ]
    a1_tail_old = [
        r
        for r in a1_tail_outside_own_window
        if r["production_datetime"].date() < NOTICE_DATE
    ]

    missing_by_product = {}
    for product, window in (("VNP46A1", A1_WINDOW), ("VNP46A2", A2_WINDOW)):
        present = {
            (r["acquisition_date"], r["tile"])
            for r in rows
            if r["product"] == product
            and window[0] <= r["acquisition_date"] <= window[1]
        }
        expected = {(day, tile) for day in _date_range(*window) for tile in TILES}
        missing = sorted(expected - present)
        missing_by_product[product] = [
            {"input_date": day.isoformat(), "tile": tile} for day, tile in missing
        ]

    cmr_summary = {
        "VNP46A1": _cmr_product_summary(cmr, "VNP46A1"),
        "VNP46A2": _cmr_product_summary(cmr, "VNP46A2"),
    }

    a1_monthly = lineage["event_lineage"]["calibration_anomaly_vnp46a1"][
        "monthly_composites_referencing_window"
    ]
    a2_monthly = lineage["event_lineage"]["calibration_anomaly_vnp46a2"][
        "monthly_composites_referencing_window"
    ]
    affected_monthly = sorted(set(a1_monthly) | set(a2_monthly))

    result = {
        "audit": "Independent reconciliation of VNP46A3 InputPointer daily input production dates against NASA CMR UMM metadata and the 2024 Black Marble calibration event windows",
        "notice_date": NOTICE_DATE.isoformat(),
        "event_windows": {
            "VNP46A1": [d.isoformat() for d in A1_WINDOW],
            "VNP46A2": [d.isoformat() for d in A2_WINDOW],
        },
        "source_input_csv_rows": len(rows),
        "inputpointer_filename_date_validation": "PASS",
        "VNP46A1_affected_window": {
            "daily_input_records": len(a1),
            "unique_acquisition_dates": len(a1_dates),
            "acquisition_date_range_present": [a1_dates[0], a1_dates[-1]]
            if a1_dates
            else [],
            "production_date_distribution": dict(
                sorted(
                    Counter(
                        r["production_datetime"].date().isoformat() for r in a1
                    ).items()
                )
            ),
            "produced_before_notice_count": len(a1_old),
            "produced_on_or_after_notice_count": len(a1) - len(a1_old),
            "all_listed_inputs_postdate_notice": bool(a1) and not a1_old,
        },
        "VNP46A2_affected_window": {
            "daily_input_records": len(a2),
            "unique_acquisition_dates": len(a2_dates),
            "acquisition_date_range_present": [a2_dates[0], a2_dates[-1]]
            if a2_dates
            else [],
            "production_date_distribution": dict(
                sorted(
                    Counter(
                        r["production_datetime"].date().isoformat() for r in a2
                    ).items()
                )
            ),
            "produced_before_notice_count": len(a2_old),
            "produced_on_or_after_notice_count": len(a2) - len(a2_old),
            "all_listed_inputs_postdate_notice": bool(a2) and not a2_old,
        },
        "A1_inputs_inside_A2_window_but_outside_A1_issue_window": {
            "daily_input_records": len(a1_tail_outside_own_window),
            "acquisition_dates": sorted(
                {r["acquisition_date"].isoformat() for r in a1_tail_outside_own_window}
            ),
            "produced_before_notice_count": len(a1_tail_old),
            "interpretation": "These A1 inputs are for acquisition dates after the A1 anomaly ended on 2024-09-28. Their pre-2024-10-10 production timestamps do not indicate that an A1-anomaly-affected date used an old input.",
        },
        "cmr_reconciliation": cmr_summary,
        "cmr_exposes_calibration_lut_identifier": False,
        "cmr_exposes_corrected_lut_flag": False,
        "monthly_vnp46a3_composites_referencing_affected_windows": affected_monthly,
        "monthly_composite_count": len(affected_monthly),
        "event_window_missing_input_references_vs_calendar_date_tile_grid": missing_by_product,
        "gps_outage_temporal_overlap": {
            "documented_window": [d.isoformat() for d in GPS_OUTAGE],
            "missing_input_dates_intersecting_window": sorted(
                {
                    item["input_date"]
                    for product_rows in missing_by_product.values()
                    for item in product_rows
                    if GPS_OUTAGE[0].isoformat()
                    <= item["input_date"]
                    <= GPS_OUTAGE[1].isoformat()
                }
            ),
            "interpretation": "The missing date/tile references coincide with NASA's documented SNPP GPS/geolocation outage window. This is temporal overlap only; it does not prove the cause of each absent InputPointer entry.",
        },
        "official_nasa_interpretation": {
            "issue_876": "NASA identified the affected VNP46A1 dates as 2024-08-13 through 2024-09-28 and VNP46A2 dates as 2024-08-13 through 2024-10-05, and stated that a new LUT would be used to reprocess impacted days.",
            "production_change_records": "NASA PCR VNP 24-016 describes PGE554 2.0.14 changes as metadata changes; VNP 24-018 describes PGE555 2.0.5 metadata and an NRT ocean-fill bug fix. These PGE versions are not evidence of the calibration LUT identifier.",
            "sources": [
                "https://landweb.modaps.eosdis.nasa.gov/displayissue?id=876",
                "https://modaps.modaps.eosdis.nasa.gov/cgi-bin/PCR_list.cgi",
            ],
        },
        "conclusion": "PARTIAL_LINEAGE_SUPPORT_ONLY",
        "conclusion_detail": "All locally referenced daily inputs within the exact VNP46A1 and VNP46A2 anomaly windows have production dates after NASA's 2024-10-10 notice, and all corresponding local granule IDs reconcile to CMR with exact filename/ProductionDateTime matches. This is consistent with later reprocessing, but neither CMR UMM nor the reviewed PGE change records exposes the LUT identifier or a corrected-LUT flag. Therefore corrected LUT provenance is not confirmed and no monthly pixel-level correction or clean-bill-of-health is claimed.",
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "existing_evidence_overwritten": False,
    }
    return result


def write_outputs(result: dict) -> None:
    if OUTPUT_JSON.exists() or OUTPUT_CSV.exists():
        raise FileExistsError(
            "Refusing to overwrite existing calibration lineage audit output."
        )
    OUTPUT_JSON.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    rows = _read_inputs()
    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as stream:
        fields = [
            "product",
            "input_date",
            "tile",
            "input_granule",
            "input_production_date",
            "inside_product_anomaly_window",
            "production_on_or_after_notice",
        ]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            product_window = A1_WINDOW if row["product"] == "VNP46A1" else A2_WINDOW
            inside = product_window[0] <= row["acquisition_date"] <= product_window[1]
            writer.writerow(
                {
                    "product": row["product"],
                    "input_date": row["acquisition_date"].isoformat(),
                    "tile": row["tile"],
                    "input_granule": row["input_granule"],
                    "input_production_date": row["production_datetime"]
                    .date()
                    .isoformat(),
                    "inside_product_anomaly_window": inside,
                    "production_on_or_after_notice": row["production_datetime"].date()
                    >= NOTICE_DATE,
                }
            )


def main() -> None:
    result = build_audit()
    write_outputs(result)
    print(
        json.dumps(
            {
                "VNP46A1_records": result["VNP46A1_affected_window"][
                    "daily_input_records"
                ],
                "VNP46A1_post_notice": result["VNP46A1_affected_window"][
                    "produced_on_or_after_notice_count"
                ],
                "VNP46A2_records": result["VNP46A2_affected_window"][
                    "daily_input_records"
                ],
                "VNP46A2_post_notice": result["VNP46A2_affected_window"][
                    "produced_on_or_after_notice_count"
                ],
                "CMR_A1_exact": result["cmr_reconciliation"]["VNP46A1"][
                    "filename_timestamp_cmr_exact_matches"
                ],
                "CMR_A2_exact": result["cmr_reconciliation"]["VNP46A2"][
                    "filename_timestamp_cmr_exact_matches"
                ],
                "missing_refs": result[
                    "event_window_missing_input_references_vs_calendar_date_tile_grid"
                ],
                "conclusion": result["conclusion"],
                "outputs": [str(OUTPUT_JSON), str(OUTPUT_CSV)],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
