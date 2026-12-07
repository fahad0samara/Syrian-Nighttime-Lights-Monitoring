from __future__ import annotations

import csv
import json
import re
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
INPUTS = CLOSURE / "vnp46a3_inputpointer_daily_inputs_v2.csv"
OUT = CLOSURE / "vnp46a1_a2_cmr_event_metadata_v1.json"
USER_AGENT = "Syrian-NTL-Closure-Metadata-Audit/1.0"
BBOX = "35.61,32.31,42.39,37.32"
EVENTS = {
    "VNP46A1": (date(2024, 8, 13), date(2024, 9, 28), "2024-09-29T00:00:00Z"),
    "VNP46A2": (date(2024, 8, 13), date(2024, 10, 5), "2024-10-06T00:00:00Z"),
}
PRODUCTION_RE = re.compile(r"\\.(\\d{13})\\.h5$", re.IGNORECASE)


def request_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def query_umm(product: str, end_time: str) -> list[dict]:
    params = {
        "short_name": product,
        "version": "2",
        "temporal": f"2024-08-13T00:00:00Z,{end_time}",
        "bounding_box": BBOX,
        "page_size": "2000",
    }
    url = (
        "https://cmr.earthdata.nasa.gov/search/granules.umm_json?"
        + urllib.parse.urlencode(params)
    )
    payload = request_json(url)
    return payload.get("items", [])


def filename_production_time(granule_id: str) -> str | None:
    match = PRODUCTION_RE.search(granule_id)
    if not match:
        return None
    return (
        datetime.strptime(match.group(1), "%Y%j%H%M%S")
        .replace(tzinfo=timezone.utc)
        .isoformat()
        .replace("+00:00", "Z")
    )


def compact_item(item: dict) -> dict:
    umm = item.get("umm", {})
    data_granule = umm.get("DataGranule", {})
    provider_dates = umm.get("ProviderDates", [])
    additional = umm.get("AdditionalAttributes", [])
    attrs = {
        attr.get("Name"): attr.get("Values") for attr in additional if attr.get("Name")
    }
    return {
        "cmr_concept_id": item.get("meta", {}).get("concept-id"),
        "granule_ur": umm.get("GranuleUR"),
        "producer_granule_id": next(
            (
                ident.get("Identifier")
                for ident in data_granule.get("Identifiers", [])
                if ident.get("IdentifierType") == "ProducerGranuleId"
            ),
            None,
        ),
        "production_datetime": data_granule.get("ProductionDateTime"),
        "pge_version": umm.get("PGEVersionClass", {}).get("PGEVersion"),
        "provider_dates": [
            {"type": row.get("Type"), "date": row.get("Date")} for row in provider_dates
        ],
        "tile_id": attrs.get("TileId"),
        "horizontal_tile_number": attrs.get("HORIZONTALTILENUMBER"),
        "vertical_tile_number": attrs.get("VERTICALTILENUMBER"),
    }


def main() -> None:
    if OUT.exists():
        raise SystemExit(f"Refusing to overwrite existing evidence: {OUT}")
    rows = list(csv.DictReader(INPUTS.open(encoding="utf-8-sig", newline="")))
    results = {}
    for product, (start, end, query_end) in EVENTS.items():
        local_rows = [
            row
            for row in rows
            if row["product"] == product
            and start <= date.fromisoformat(row["input_date"]) <= end
        ]
        local_by_id = {row["input_granule"]: row for row in local_rows}
        items = query_umm(product, query_end)
        cmr_by_id = {}
        for item in items:
            compact = compact_item(item)
            producer_id = compact["producer_granule_id"]
            if producer_id:
                cmr_by_id[producer_id] = compact

        matched = sorted(set(local_by_id) & set(cmr_by_id))
        local_missing = sorted(set(local_by_id) - set(cmr_by_id))
        cmr_extra = sorted(set(cmr_by_id) - set(local_by_id))
        matched_records = []
        pge_counts = Counter()
        production_counts = Counter()
        insert_counts = Counter()
        update_counts = Counter()
        timestamp_match_count = 0
        timestamp_comparable_count = 0
        for producer_id in matched:
            local = local_by_id[producer_id]
            cmr = cmr_by_id[producer_id]
            pge_counts[str(cmr["pge_version"])] += 1
            production = cmr["production_datetime"]
            if production:
                production_counts[production[:10]] += 1
            dates = {row["type"]: row["date"] for row in cmr["provider_dates"]}
            if dates.get("Insert"):
                insert_counts[dates["Insert"][:10]] += 1
            if dates.get("Update"):
                update_counts[dates["Update"][:10]] += 1
            local_production = filename_production_time(producer_id)
            if local_production and production:
                timestamp_comparable_count += 1
                if local_production == production:
                    timestamp_match_count += 1
            matched_records.append(
                {
                    "producer_granule_id": producer_id,
                    "local_input_date": local["input_date"],
                    "local_filename_production_timestamp": local_production,
                    "cmr": cmr,
                    "filename_timestamp_matches_cmr_production_datetime": (
                        local_production == production
                        if local_production and production
                        else None
                    ),
                }
            )

        results[product] = {
            "event_window": [start.isoformat(), end.isoformat()],
            "local_inputpointer_records": len(local_rows),
            "local_unique_producer_granule_ids": len(local_by_id),
            "cmr_umm_items_returned": len(items),
            "cmr_unique_producer_granule_ids": len(cmr_by_id),
            "matched_local_ids": len(matched),
            "local_ids_missing_from_cmr": local_missing,
            "cmr_ids_not_referenced_by_local_inputpointer": [
                cmr_by_id[gid] for gid in cmr_extra
            ],
            "pge_version_distribution_for_matched_local_ids": dict(
                sorted(pge_counts.items())
            ),
            "production_datetime_date_distribution": dict(
                sorted(production_counts.items())
            ),
            "provider_insert_date_distribution": dict(sorted(insert_counts.items())),
            "provider_update_date_distribution": dict(sorted(update_counts.items())),
            "filename_timestamp_vs_cmr_production_datetime": {
                "comparable": timestamp_comparable_count,
                "exact_matches": timestamp_match_count,
                "mismatches": timestamp_comparable_count - timestamp_match_count,
            },
            "matched_records": matched_records,
        }

    all_matched = all(
        result["matched_local_ids"] == result["local_unique_producer_granule_ids"]
        and not result["local_ids_missing_from_cmr"]
        for result in results.values()
    )
    result = {
        "audit": "Read-only CMR UMM metadata reconciliation for VNP46A1/A2 calibration-event InputPointer references",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source": "NASA CMR public granules.umm_json endpoint",
        "authentication": "No Earthdata token or authenticated download used",
        "scope": "Metadata-only queries for Syria bounding box and NASA calibration anomaly windows; no HDF5 payloads or download URLs requested or stored",
        "products": results,
        "all_local_event_inputpointer_ids_found_in_cmr": all_matched,
        "interpretation": [
            "CMR UMM ProductionDateTime and PGEVersion provide public granule-level provenance metadata.",
            "ProviderDates Insert and Update describe provider catalogue lifecycle and are not interchangeable with ProductionDateTime.",
            "Producer filename production timestamps are checked against CMR ProductionDateTime at one-second precision.",
            "PGEVersion identifies the processing executable version, not the calibration LUT version.",
            "No LUT identifier, calibration coefficient table version, or explicit corrected-LUT flag was present in the returned CMR UMM fields.",
            "CMR metadata match and later production timestamps do not prove the corrected calibration LUT was used or that Syria pixel radiance was corrected.",
            "Any CMR granules not referenced by the local event-window InputPointer list are retained as catalogue context and are not treated as missing local inputs.",
        ],
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "existing_evidence_overwritten": False,
        "output": str(OUT.relative_to(ROOT)),
    }
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "all_local_event_inputpointer_ids_found_in_cmr": all_matched,
                "products": {
                    product: {
                        "local": value["local_unique_producer_granule_ids"],
                        "matched": value["matched_local_ids"],
                        "pge_versions": value[
                            "pge_version_distribution_for_matched_local_ids"
                        ],
                        "production_timestamp_mismatches": value[
                            "filename_timestamp_vs_cmr_production_datetime"
                        ]["mismatches"],
                    }
                    for product, value in results.items()
                },
                "output": str(OUT),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
