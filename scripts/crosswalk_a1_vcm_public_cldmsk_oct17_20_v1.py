from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/new_study_2026"
POINTERS = OUT / "A1_UPSTREAM_POINTER_REFERENCE_INVENTORY_OCT01_20_V2.csv"
ARCHIVE_FILES = (
    OUT / "A1_CLDMSK_PUBLIC_ARCHIVE_QUERY_OCT17_20_V2.json",
    OUT / "A1_CLDMSK_PUBLIC_ARCHIVE_QUERY_OCT18_20_V1.json",
)
CSV_OUT = OUT / "A1_VCM_POINTER_TO_PUBLIC_CLDMSK_SLOT_CROSSWALK_OCT17_20_V1.csv"
JSON_OUT = OUT / "A1_VCM_POINTER_TO_PUBLIC_CLDMSK_SLOT_CROSSWALK_OCT17_20_V1.json"
MD_OUT = OUT / "A1_VCM_POINTER_TO_PUBLIC_CLDMSK_SLOT_CROSSWALK_OCT17_20_V1.md"

FAMILY_MAP = {
    "VNP35_L2": "CLDMSK_L2_VIIRS_SNPP",
    "VJ135_L2": "CLDMSK_L2_VIIRS_NOAA20",
}
SLOT_RE = re.compile(r"\.A2026\d{3}\.(\d{4})\.")


def slot(filename: str) -> str | None:
    match = SLOT_RE.search(filename)
    return match.group(1) if match else None


def main() -> None:
    pointers: dict[tuple[str, str], set[str]] = defaultdict(set)
    with POINTERS.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            doy = row["a1_date_doy"][-3:]
            family = row["family"]
            if family in FAMILY_MAP and doy in {"290", "291", "292", "293"}:
                pointers[(doy, family)].add(row["referenced_file"])

    archive: dict[tuple[str, str], set[str]] = defaultdict(set)
    for path in ARCHIVE_FILES:
        payload = json.loads(path.read_text(encoding="utf-8"))
        for result in payload.get("results", []):
            if result.get("http") != 200:
                continue
            product = result["product"]
            for filename in result.get("files", []):
                match = re.search(r"\.A2026(\d{3})\.", filename)
                if match:
                    archive[(match.group(1), product)].add(filename)

    rows = []
    for doy in ("290", "291", "292", "293"):
        for family, product in FAMILY_MAP.items():
            source_files = pointers[(doy, family)]
            archive_files = archive[(doy, product)]
            source_slots = {s for name in source_files if (s := slot(name))}
            archive_slots = {s for name in archive_files if (s := slot(name))}
            common = sorted(source_slots & archive_slots)
            rows.append(
                {
                    "doy": doy,
                    "source_pointer_family": family,
                    "public_candidate_product": product,
                    "source_pointer_unique_files": len(source_files),
                    "source_pointer_unique_slots": len(source_slots),
                    "public_archive_files_intersecting_syria_bbox": len(archive_files),
                    "public_archive_unique_slots": len(archive_slots),
                    "exact_hhmm_slot_matches": len(common),
                    "matched_hhmm_slots_utc": ";".join(common),
                    "source_slots_without_public_slot_match": ";".join(
                        sorted(source_slots - archive_slots)
                    ),
                    "public_slots_without_source_slot_match": ";".join(
                        sorted(archive_slots - source_slots)
                    ),
                }
            )

    with CSV_OUT.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    payload = {
        "version": 1,
        "scope": "A1 VCM source pointers and public LAADS CLDMSK candidate listings for 2026 DOY 290-293",
        "archive_query_scope": "Collection/archiveSet 5200, Syria bounding box N37 S32 E43 W35; metadata/listing only, no file downloads.",
        "mapping_hypothesis": FAMILY_MAP,
        "method": "Compare acquisition HHMM slots only. A matching slot is not proof of same file, algorithm version, calibration lineage, or pixel-level equivalence.",
        "daily_platform_crosswalk": rows,
        "totals": {
            "snpp_public_archive_files": sum(
                row["public_archive_files_intersecting_syria_bbox"]
                for row in rows
                if row["source_pointer_family"] == "VNP35_L2"
            ),
            "noaa20_public_archive_files": sum(
                row["public_archive_files_intersecting_syria_bbox"]
                for row in rows
                if row["source_pointer_family"] == "VJ135_L2"
            ),
            "exact_hhmm_slot_matches": sum(
                row["exact_hhmm_slot_matches"] for row in rows
            ),
        },
        "limitations": [
            "The original A1 pointers name VNP35_L2/VJ135_L2, which LAADS product metadata does not currently resolve as public product shortnames.",
            "CLDMSK_L2_VIIRS_SNPP/NOAA20 are distinct public product shortnames; shared HHMM is only a temporal crosswalk.",
            "The bounding-box query finds public granules intersecting the Syria envelope, not necessarily every granule referenced by A1.",
            "No equivalence or substitution is assumed; pixel geolocation, SDS semantics, algorithm and processing lineage still require validation.",
        ],
    }
    JSON_OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# A1 VCM pointer to public CLDMSK time-slot crosswalk",
        "",
        "Scope: 17–20 October 2026, both VIIRS platforms. Public candidate listings are Collection 2/archiveSet 5200, spatially filtered to a Syria bounding box.",
        "",
        "This crosswalk compares HHMM acquisition slots only. It does not establish product equivalence or permit substituting CLDMSK for the A1-declared VNP35_L2/VJ135_L2 inputs.",
        "",
        "| DOY | A1 pointer family | Public candidate | A1 pointer files | Public files in Syria bbox | Exact HHMM matches | Matched slots UTC |",
        "|---:|---|---|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['doy']} | {row['source_pointer_family']} | {row['public_candidate_product']} | "
            f"{row['source_pointer_unique_files']} | {row['public_archive_files_intersecting_syria_bbox']} | "
            f"{row['exact_hhmm_slot_matches']} | {row['matched_hhmm_slots_utc'] or '—'} |"
        )
    lines += [
        "",
        "## Interpretation limits",
        "",
        "- LAADS metadata does not currently resolve VNP35_L2 or VJ135_L2 as public product shortnames.",
        "- CLDMSK_L2_VIIRS_SNPP and CLDMSK_L2_VIIRS_NOAA20 are distinct public products. Matching HHMM slots do not prove same inputs, algorithm version, calibration lineage, or pixel-level equivalence.",
        "- The spatial filter is a Syria bounding box, not an exact pixel footprint.",
        "- No files were downloaded; no license was accepted; no production data were changed.",
        "",
    ]
    MD_OUT.write_text("\n".join(lines), encoding="utf-8")
    print(
        json.dumps(
            {
                "daily_platform_rows": len(rows),
                "totals": payload["totals"],
                "outputs": [str(CSV_OUT), str(JSON_OUT), str(MD_OUT)],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
