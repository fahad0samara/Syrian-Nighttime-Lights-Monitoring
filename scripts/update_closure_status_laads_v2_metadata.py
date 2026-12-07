from __future__ import annotations

from closure_status_io import write_json_with_exclusive_backup

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
STATUS = CLOSURE / "closure_status.json"
EVIDENCE = CLOSURE / "laads_v2_file_metadata_event_samples_v1.json"


def main() -> None:
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    samples = {}
    for product, sample in evidence["samples"].items():
        metadata = sample["metadata"]
        samples[product] = {
            "sample_filename": sample["requested_filename"],
            "file_id": metadata["fileId"],
            "archive_set": metadata["archiveSets"],
            "collection": metadata["collections"],
            "metadata_field_count": len(sample["returned_metadata_keys"]),
            "science_provenance_fields_present": sample[
                "science_provenance_fields_present"
            ],
        }

    status["validation"]["laads_v2_file_metadata_probe"] = {
        "source": "NASA LAADS API-V2 content/details",
        "authentication": "No token or browser login",
        "metadata_only": True,
        "sample_count": len(samples),
        "samples": samples,
        "hdf5_science_provenance_exposed": False,
        "lut_version_exposed": False,
        "status": "PUBLIC_FILE_CATALOGUE_METADATA_RETRIEVED; HDF5_PROVENANCE_NOT_EXPOSED",
        "interpretation": (
            "One VNP46A1 and one VNP46A2 sample were queried using the public POST "
            "content/details endpoint. Each response exposed 19 archive/file catalogue "
            "fields (including file ID, archive set, collection, mtime, size, checksum, "
            "online status and geographic bounds), but no PGE, algorithm, reprocessing "
            "or LUT fields. NASA documents PGE and other provenance attributes in the "
            "HDF5 global metadata; the file-details endpoint does not return those "
            "attributes. CMR UMM remains the public source for PGEVersion across the "
            "196 matched event-window inputs, but not LUT provenance."
        ),
        "script": "scripts/probe_laads_v2_file_metadata.py",
        "evidence": "data/readiness/project_closure_2026_11/laads_v2_file_metadata_event_samples_v1.json",
    }

    lint = status.setdefault("validation", {}).setdefault("static_lint", {})
    files = set(lint.get("files", []))
    files.update(
        {
            "scripts/probe_laads_v2_file_metadata.py",
            "scripts/update_closure_status_laads_v2_metadata.py",
        }
    )
    lint["files"] = sorted(files)
    status["release_status"] = "PARTIALLY_COMPLETE"
    backup_path = STATUS.with_name(
        "closure_status.json.laads_v2_metadata.pre_update.bak"
    )
    if backup_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite closure-status backup: {backup_path}"
        )
    write_json_with_exclusive_backup(STATUS, status, backup_path)
    print("Updated closure status with LAADS API-V2 metadata-only probe.")


if __name__ == "__main__":
    main()
