from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

from closure_status_io import write_json_with_exclusive_backup

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/readiness/project_closure_2026_11"
STATUS = BASE / "closure_status.json"
AUDIT = BASE / "ims_external_snow_reference_audit_2026_12_05.json"
AUDIT_MD = BASE / "ims_external_snow_reference_audit_2026_12_05.md"
SOURCE_MANIFEST = (
    ROOT / "data/raw/snow/noaa_ims_4km_sample_2023_2025/source_manifest.json"
)
EVIDENCE_FILES = [
    BASE / "ims_syria_governorate_daily_4km_2023_2025.csv",
    BASE / "ims_syria_governorate_monthly_4km_2023_2025.csv",
    BASE / "ims_missing_mod10a1f_dates_governorate_crosscheck.csv",
    AUDIT_MD,
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json_update(path: Path, payload: dict, backup: Path) -> None:
    if backup.exists():
        raise FileExistsError(f"Refusing to overwrite backup: {backup}")
    with backup.open("xb") as stream:
        stream.write(path.read_bytes())
        stream.flush()
        os.fsync(stream.fileno())
    fd, temp_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
        temp_name = ""
    finally:
        if temp_name:
            try:
                os.unlink(temp_name)
            except FileNotFoundError:
                pass


def main() -> None:
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    source = json.loads(SOURCE_MANIFEST.read_text(encoding="utf-8"))

    if status.get("release_status") != "PARTIALLY_COMPLETE":
        raise SystemExit("Unexpected release status; refusing update")
    gate_register = status["scientific_release_gate_reconciliation_2026_12_05"]
    snow_gate = gate_register["gates"]["snow_residual"]
    if snow_gate["status"] != "OPEN_NOT_INDEPENDENTLY_VALIDATED":
        raise SystemExit("Snow gate is not open; refusing disposition change")
    if len(source["files"]) != 120 or source["file_count"] != 120:
        raise SystemExit("IMS source manifest count mismatch")
    if (
        audit["status"]
        != "EXPLORATORY_EXTERNAL_SNOW_REFERENCE_READY_NOT_FULLY_INDEPENDENT"
    ):
        raise SystemExit("Unexpected IMS audit status")

    source_manifest_hash = sha256(SOURCE_MANIFEST)
    if audit["raw_archive"]["manifest_sha256"] != source_manifest_hash:
        raise SystemExit("IMS source-manifest hash mismatch")
    if audit["raw_archive"]["file_count"] != 120:
        raise SystemExit("IMS audit raw file count mismatch")

    for item in source["files"]:
        path = ROOT / item["path"]
        if not path.is_file() or path.stat().st_size != item["bytes"]:
            raise SystemExit(f"IMS raw file missing/size mismatch: {path}")
        if sha256(path) != item["sha256"]:
            raise SystemExit(f"IMS raw file hash mismatch: {path}")

    for path in EVIDENCE_FILES:
        if not path.is_file():
            raise FileNotFoundError(path)

    audit["source_manifest"] = {
        "path": str(SOURCE_MANIFEST.relative_to(ROOT)).replace("\\", "/"),
        "sha256": source_manifest_hash,
        "file_count": 120,
    }
    audit["audit_markdown_path"] = str(AUDIT_MD.relative_to(ROOT)).replace("\\", "/")
    audit["release_gate_disposition"] = "OPEN_NOT_INDEPENDENTLY_VALIDATED"
    audit["terms_accepted"] = False
    audit["existing_raw_files_modified"] = False
    audit["production_outputs_modified"] = False

    audit_backup = AUDIT.with_name(
        AUDIT.name + ".update_ims_source_pointer.pre_update.bak"
    )
    atomic_json_update(AUDIT, audit, audit_backup)

    evidence_paths = [
        str(AUDIT.relative_to(ROOT)).replace("\\", "/"),
        str(AUDIT_MD.relative_to(ROOT)).replace("\\", "/"),
        *[
            str(path.relative_to(ROOT)).replace("\\", "/")
            for path in EVIDENCE_FILES[:-1]
        ],
    ]
    metrics = audit["metrics"]
    validation = {
        "source": audit["source"],
        "doi": audit["doi"],
        "systematic_sample_dates": 116,
        "targeted_zero_direct_dates": 4,
        "months": 29,
        "governorates": 14,
        "daily_governorate_rows": 1624,
        "monthly_governorate_rows": 406,
        "targeted_governorate_rows": 56,
        "pooled_spearman_ims_vs_mod10cm": metrics["IMS_vs_MOD10CM"]["pooled"][
            "spearman"
        ],
        "two_way_residualized_spearman_ims_vs_mod10cm": metrics["IMS_vs_MOD10CM"][
            "two_way_month_governorate_residualized"
        ]["spearman"],
        "pooled_spearman_ims_vs_vnp_snow_covered_qa0": metrics[
            "IMS_vs_VNP46A3_snow_covered_QA0"
        ]["pooled"]["spearman"],
        "two_way_residualized_spearman_ims_vs_vnp_snow_covered_qa0": metrics[
            "IMS_vs_VNP46A3_snow_covered_QA0"
        ]["two_way_month_governorate_residualized"]["spearman"],
        "pooled_spearman_ims_vs_vnp_snow_free_qa0": metrics[
            "IMS_vs_VNP46A3_snow_free_QA0"
        ]["pooled"]["spearman"],
        "two_way_residualized_spearman_ims_vs_vnp_snow_free_qa0": metrics[
            "IMS_vs_VNP46A3_snow_free_QA0"
        ]["two_way_month_governorate_residualized"]["spearman"],
        "raw_reference_files": 120,
        "raw_reference_bytes": source["total_compressed_bytes"],
        "raw_source_manifest_sha256": source_manifest_hash,
        "source_hashes_verified": True,
        "license_terms_accepted": False,
        "existing_raw_files_modified": False,
        "production_outputs_modified": False,
        "status": "EXPLORATORY_MULTISENSOR_CONSISTENCY_SCREEN_NOT_INDEPENDENT_SNOW_VALIDATION",
        "release_gate_disposition": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
        "evidence": evidence_paths,
    }
    status.setdefault("validation", {})["ims_external_snow_reference_2026_12_05"] = (
        validation
    )

    snow_gate["supporting_evidence"] += (
        " Additional external multisensor consistency screen: NOAA/NSIDC IMS 4 km, "
        "116 systematic dates across 29 months and 14 governorates (1,624 daily and "
        "406 monthly rows), plus four targeted MOD10A1F zero-direct dates. Two-way "
        "month/governorate residualized rank correlations are -0.045 vs MOD10CM, "
        "+0.260 vs VNP46A3 Snow-Covered QA0, and -0.205 vs Snow-Free QA0. IMS is "
        "an analyst-produced multisensor product whose documented inputs include "
        "MODIS and Suomi-NPP VIIRS; this is a consistency screen, not independent "
        "sensor or ground-truth validation."
    )
    snow_gate["remaining_gap"] += (
        " NOAA/NSIDC IMS adds a 4 km analyst multisensor reference, but it can use "
        "MODIS and Suomi-NPP VIIRS inputs, is not a ground measurement, and samples "
        "four days per month. Its correlations do not directly test residual snow "
        "contamination in VIIRS radiance. A genuinely independent reference or "
        "ground observations and a direct residual-radiance test remain necessary."
    )

    limitation = (
        "NOAA/NSIDC IMS 4 km snow reference (116 dates, 2023-01 to 2025-05) is an "
        "analyst-produced multisensor consistency screen, not fully independent "
        "validation: documented source platforms include MODIS and Suomi-NPP VIIRS; "
        "four dates/month and 4 km pixels do not establish daily or pixel-level "
        "residual-snow contamination. Snow gate remains OPEN_NOT_INDEPENDENTLY_VALIDATED."
    )
    status.setdefault("remaining_limitations", [])
    if limitation not in status["remaining_limitations"]:
        status["remaining_limitations"].append(limitation)

    audit_hash = sha256(AUDIT)
    evidence_record = {
        "path": str(AUDIT.relative_to(ROOT)).replace("\\", "/"),
        "sha256": audit_hash,
        "size_bytes": AUDIT.stat().st_size,
    }
    if evidence_record not in gate_register["new_checkpoint_evidence"]:
        gate_register["new_checkpoint_evidence"].append(evidence_record)

    status_backup = STATUS.with_name(
        STATUS.name + ".update_ims_snow_reference_2026_12_05.pre_update.bak"
    )
    write_json_with_exclusive_backup(STATUS, status, status_backup)
    print(
        json.dumps(
            {
                "release_status": status["release_status"],
                "snow_gate_status": snow_gate["status"],
                "ims_dates": 116,
                "monthly_rows": 406,
                "targeted_rows": 56,
                "raw_files": 120,
                "source_hashes_verified": True,
                "audit_sha256": audit_hash,
                "status_backup": str(status_backup),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
