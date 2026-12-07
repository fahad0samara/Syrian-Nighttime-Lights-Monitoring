from pathlib import Path
from datetime import datetime
import csv
import json
import re
import h5py

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "rasters"
OUT = ROOT / "data" / "readiness" / "project_closure_2026_11"

# NASA LDOPE records overlapping the local Jan-2023..May-2025 archive.
# Event windows are screening flags, not proof that every monthly pixel is
# contaminated. Monthly VNP46A3 input lineage must be confirmed separately.
EVENTS = [
    {
        "id": "TM_NPP_L1B_24031",
        "event": "SNPP X-band downlink data loss",
        "dates_utc": "2024-01-30 23:21 to 2024-01-31 16:00",
        "details": "Stored mission data were not received for a revolution; attempted recovery was unsuccessful. Geographic footprint of the gap is not established by this project audit.",
        "url": "https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS",
        "months": ["2024-01"],
    },
    {
        "id": "TM_NPP_L1B_24116",
        "event": "SNPP single-board-computer lockup / data delay",
        "dates_utc": "2024-04-24; affected L1B granules 18:06-20:18",
        "details": "NASA reports an unrecoverable VIIRS data gap associated with a single-board-computer lockup. The broader SBC event register warns that some downstream DNB products may retain artifacts from events; product-specific impact on these VNP46A3 tiles is unverified.",
        "url": "https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS",
        "months": ["2024-04"],
    },
    {
        "id": "TM_NPP_L1B_24149",
        "event": "SNPP GPS anomaly / geolocation degradation",
        "dates_utc": "2024-05-25 onward; significant degradation reported May 26",
        "details": "NASA reports GPS toggling invalid and geolocation degradation exceeding 1 km; SNPP L2+ products were suspended pending investigation. See linked May 2024 GPS anomaly record for updates.",
        "url": "https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS",
        "months": ["2024-05", "2024-06"],
    },
    {
        "id": "TM_NPP_L1B_24194",
        "event": "SNPP GPS anomaly / invalid geolocation",
        "dates_utc": "2024-07-09 21:42 to 2024-07-16 17:36",
        "details": "NASA states operational and NRT products during the anomaly period were unavailable due to invalid geolocation and timestamps.",
        "url": "https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS",
        "months": ["2024-07"],
    },
    {
        "id": "TM_NPP_L1B_24208 / issue 716",
        "event": "SNPP Command Data Processor reset anomaly",
        "dates_utc": "2024-07-24 05:24 to 2024-07-29 15:18",
        "details": "NASA reports loss of data and temporary unavailability; the final outage range is July 24-29 and all downstream products are listed as affected. This event preceded the Black Marble calibration-coefficient anomaly.",
        "url": "https://landweb.modaps.eosdis.nasa.gov/displayissue?id=716",
        "months": ["2024-07"],
    },
    {
        "id": "TM_NPP_L1B_24248",
        "event": "SNPP downlink data gap",
        "dates_utc": "2024-08-30 19:58:21 to 19:59:46",
        "details": "NASA reports an unrecoverable downlink loss affecting the DOY 243 19:54 granule. Whether the affected observation intersects the Syria tiles is not determined here.",
        "url": "https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS",
        "months": ["2024-08"],
    },
    {
        "id": "TM_NPP_L1B_24284 / issue 876",
        "event": "SNPP Black Marble calibration-coefficient anomaly",
        "dates_utc": "VNP46A1: 2024-08-13 to 2024-09-28; VNP46A2: 2024-08-13 to 2024-10-05",
        "details": "NASA reports a significant radiance drop in VNP46A1/A2 due to calibration-coefficient prediction error in LUT v3.1.0.35 and states all downstream products were affected; corrected-input lineage of local monthly VNP46A3 is unverified.",
        "url": "https://landweb.modaps.eosdis.nasa.gov/displayissue?id=876",
        "months": ["2024-08", "2024-09", "2024-10"],
    },
    {
        "id": "TM_NPP_VNP46_24267",
        "event": "DNB Sensor_Zenith valid-range update",
        "dates_utc": "Operational update 2024-09-19; prior mission period not reprocessed",
        "details": "NASA changed the valid minimum of Sensor_Zenith in daily VNP46A1 and gap-filled VNP46A2 from -90 to 0. The prior mission period was not reprocessed. Relevance to monthly VNP46A3 input lineage and Syria tiles is unverified.",
        "url": "https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS",
        "months": ["2024-09"],
    },
    {
        "id": "TM_NPP_L1B_24269",
        "event": "SNPP GPS anomaly / geolocation degradation",
        "dates_utc": "Final outage 2024-09-26 00:00 to 2024-09-27 17:30",
        "details": "NASA confirms geolocation returned to nominal range after recovery; final outage period is September 26-27.",
        "url": "https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS",
        "months": ["2024-09"],
    },
    {
        "id": "TM_NPP_L1B_24309",
        "event": "SNPP GPS anomaly / geolocation degradation",
        "dates_utc": "2024-11-02 22:15 to 2024-11-04",
        "details": "NASA confirms geolocation degradation in archived testing data.",
        "url": "https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS",
        "months": ["2024-11"],
    },
    {
        "id": "TM_NPP_L1B_25020",
        "event": "SNPP downlink data gap",
        "dates_utc": "2025-01-20 17:12 to 20:12",
        "details": "NASA reports deleted contacts and an unrecoverable data gap. Geographic footprint and impact on the local monthly VNP46A3 composite are unverified.",
        "url": "https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS",
        "months": ["2025-01"],
    },
    {
        "id": "TM_NPP_L1B_25069",
        "event": "SNPP and NOAA-20 cross-calibrated L1B / DNB BRDF reprocessing",
        "dates_utc": "Daily cross-calibrated L1B: 2025-03-03 to 2025-03-06; DNB BRDF: 2025-02-10 to 2025-02-27",
        "details": "NASA observed low cross-calibrated L1B radiance values and scheduled reprocessing for the stated L1B and DNB BRDF periods. Whether local VNP46A3 monthly inputs consume these affected BRDF products is not established.",
        "url": "https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS",
        "months": ["2025-02", "2025-03"],
    },
]

TARGET_MONTHS = sorted({m for event in EVENTS for m in event["months"]})


def main():
    output = OUT / "known_calibration_event_2024_vnp46a3_audit.json"
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing evidence: {output}")
    OUT.mkdir(parents=True, exist_ok=True)
    records = []
    for path in sorted(RAW.glob("VNP46A3.A*.h5")):
        match = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", path.name)
        if not match:
            continue
        month = datetime.strptime(match.group(1) + match.group(2), "%Y%j").strftime(
            "%Y-%m"
        )
        if month not in TARGET_MONTHS:
            continue
        with h5py.File(path, "r") as h:
            attrs = h.attrs

            def val(key):
                value = attrs.get(key)
                if isinstance(value, bytes):
                    return value.decode("utf-8", errors="replace")
                return str(value) if value is not None else None

            records.append(
                {
                    "file": path.name,
                    "month": month,
                    "tile": match.group(3),
                    "short_name": val("ShortName"),
                    "version_id": val("VersionID"),
                    "algorithm_version": val("AlgorithmVersion"),
                    "pge_version": val("PGEVersion"),
                    "production_time": val("ProductionTime"),
                    "range_beginning_date": val("RangeBeginningDate"),
                    "range_ending_date": val("RangeEndingDate"),
                    "platform": val("PlatformShortName"),
                }
            )

    expected = {(m, t) for m in TARGET_MONTHS for t in ("h21v05", "h22v05")}
    found = {(r["month"], r["tile"]) for r in records}

    # Reuse independent raw-HDF5 QA/Num results for descriptive monthly context.
    # These statistics do not establish causality or whether NASA reprocessed inputs.
    qa_path = OUT / "snow_qa_num_platform_29_months.csv"
    monthly_stats = {}
    if qa_path.is_file():
        with qa_path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                month = row["month"].replace("_", "-")
                if month not in TARGET_MONTHS:
                    continue
                rec = monthly_stats.setdefault(
                    month,
                    {
                        "footprint_pixels": 0,
                        "snow_free_valid_radiance": 0,
                        "snow_free_qa0": 0,
                        "snow_free_qa1": 0,
                        "snow_free_qa2": 0,
                        "snow_free_num_valid": 0,
                        "snow_free_num_gt3": 0,
                        "snow_free_qa1_num_gt3_cross_tab": 0,
                        "snow_free_radiance_sum_valid": 0.0,
                    },
                )
                for key in rec:
                    rec[key] += float(row[key])
        for rec in monthly_stats.values():
            rec["snow_free_qa0_share_of_valid_pct"] = (
                100 * rec["snow_free_qa0"] / rec["snow_free_valid_radiance"]
                if rec["snow_free_valid_radiance"]
                else None
            )
            rec["snow_free_mean_radiance_valid"] = (
                rec["snow_free_radiance_sum_valid"] / rec["snow_free_valid_radiance"]
                if rec["snow_free_valid_radiance"]
                else None
            )

    summary = {
        "audit": "NASA LDOPE event-window screening against local VNP46A3 Collection 2 metadata",
        "source_register": "https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS",
        "events": EVENTS,
        "target_months": TARGET_MONTHS,
        "local_product": "VNP46A3 Collection 2.0",
        "expected_granules": len(expected),
        "found_granules": len(records),
        "missing_month_tile_pairs": [list(x) for x in sorted(expected - found)],
        "granules": records,
        "monthly_raw_qa_context": monthly_stats,
        "qa_num_semantics": "Collection 2.0 defines QA=0 Good quality, QA=1 Poor quality, QA=2 Gap filled, QA=255 Fill; Num is a separate observation-count field. QA1/Num>3 values in monthly context are descriptive cross-tab counts, not conflicts.",
        "snpp_data_delivery_cessation": {
            "effective_utc": "2026-11-02T15:40:00Z",
            "status": "NOAA announced permanent cessation of S-NPP science product delivery",
            "recommended_successors": ["NOAA-21 primary", "NOAA-20 secondary"],
            "source": "https://www.nesdis.noaa.gov/news/update-4-cessation-of-suomi-national-polar-orbiting-partnership-s-npp-data-users-november-02-2026-1540-utc-and-decommissioning-issued-november-2-2026-1800-utc",
            "impact_on_this_archive": "Historical 2023-01..2025-05 files remain a bounded historical SNPP archive; new SNPP observations cannot extend it after the cessation time. Successor platform products require separate validation and cross-calibration.",
        },
        "interpretation": (
            "NASA event windows identify months requiring review, not months proven "
            "contaminated. Presence, production time, QA/Num summaries and aggregate "
            "radiance statistics do not establish the geographic footprint of every "
            "event or whether daily inputs were reprocessed, hidden or otherwise "
            "handled according to NASA notices. Do not silently adjust or remove "
            "observations. Closure requires authoritative VNP46A3 input lineage or "
            "a controlled comparison against confirmed reprocessed inputs."
        ),
        "status": "NASA_EVENT_WINDOWS_SCREENED; MONTHLY_VNP46A3_LINEAGE_AND_SPATIAL_IMPACTS_UNVERIFIED",
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
    }
    out = OUT / "known_calibration_event_2024_vnp46a3_audit.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "target_months": TARGET_MONTHS,
                "expected_granules": len(expected),
                "found_granules": len(records),
                "missing_month_tile_pairs": sorted(expected - found),
                "monthly_qa_context_months": sorted(monthly_stats),
                "event_records": len(EVENTS),
                "status": summary["status"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
