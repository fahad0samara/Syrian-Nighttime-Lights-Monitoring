from __future__ import annotations

import csv
import json
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
INPUTS = CLOSURE / "vnp46a3_inputpointer_daily_inputs_v2.csv"
OUT = CLOSURE / "laads_v2_file_metadata_event_samples_v1.json"
USER_AGENT = "Syrian-NTL-Closure-Metadata-Audit/1.0"
DETAILS_ENDPOINT = "https://ladsweb.modaps.eosdis.nasa.gov/api/v2/content/details"
EVENTS = {
    "VNP46A1": (date(2024, 8, 13), date(2024, 9, 28)),
    "VNP46A2": (date(2024, 8, 13), date(2024, 10, 5)),
}
FIELDS = (
    "name",
    "fileId",
    "archiveSets",
    "collections",
    "dataDay",
    "start",
    "mtime",
    "status",
    "size",
    "md5sum",
    "cksum",
    "westBoundCoord",
    "southBoundCoord",
    "eastBoundCoord",
    "northBoundCoord",
)


def query_file_details(filename: str) -> dict:
    body = urllib.parse.urlencode({"fileNames": filename}).encode("utf-8")
    request = urllib.request.Request(
        DETAILS_ENDPOINT,
        data=body,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, dict) or payload.get("name") != filename:
        raise RuntimeError(
            "LAADS metadata response did not match the requested filename"
        )
    return payload


def main() -> None:
    if OUT.exists():
        raise SystemExit(f"Refusing to overwrite existing evidence: {OUT}")
    rows = list(csv.DictReader(INPUTS.open(encoding="utf-8-sig", newline="")))
    samples = {}
    for product, (start, end) in EVENTS.items():
        eligible = [
            row
            for row in rows
            if row["product"] == product
            and start <= date.fromisoformat(row["input_date"]) <= end
        ]
        if not eligible:
            raise RuntimeError(f"No local InputPointer samples found for {product}")
        eligible.sort(
            key=lambda row: (row["input_date"], row["tile"], row["input_granule"])
        )
        filename = eligible[0]["input_granule"]
        metadata = query_file_details(filename)
        samples[product] = {
            "sample_input_date": eligible[0]["input_date"],
            "requested_filename": filename,
            "metadata": {field: metadata.get(field) for field in FIELDS},
            "returned_metadata_keys": sorted(metadata),
            "science_provenance_fields_present": {
                field: field in metadata
                for field in (
                    "PGEVersion",
                    "PGE_Name",
                    "AlgorithmVersion",
                    "ReprocessingPlanned",
                    "ReprocessingActual",
                    "LUTVersion",
                    "CalibrationLUTVersion",
                )
            },
        }

    result = {
        "audit": "Read-only LAADS API-V2 content/details file metadata probe for VNP46A1 and VNP46A2 event-window samples",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source": DETAILS_ENDPOINT,
        "authentication": "No Earthdata/LAADS token or browser login used",
        "method": "One POST content/details request per product sample using fileNames",
        "scope": "File catalogue metadata only; no archive/download endpoint called; no file payload or download URL stored",
        "samples": samples,
        "interpretation": [
            "The API response exposes archive/file catalogue fields such as archive set, collection, file ID, acquisition date, mtime, online status, size, checksum, and bounding coordinates.",
            "The returned file-details records do not expose HDF5 global attributes such as PGEVersion, AlgorithmVersion, ReprocessingPlanned, ReprocessingActual, or calibration LUT version.",
            "The NASA Black Marble User Guide documents those provenance fields as HDF5 global metadata attributes; this API endpoint is not a substitute for reading those attributes from the granule itself.",
            "No raw HDF5 payloads, historical production outputs, or existing evidence files were modified.",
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
                "products": {
                    product: {
                        "filename": sample["requested_filename"],
                        "file_id": sample["metadata"]["fileId"],
                        "archive_set": sample["metadata"]["archiveSets"],
                        "collection": sample["metadata"]["collections"],
                        "metadata_fields": len(sample["returned_metadata_keys"]),
                        "science_provenance_fields_present": sample[
                            "science_provenance_fields_present"
                        ],
                    }
                    for product, sample in samples.items()
                },
                "output": str(OUT),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
