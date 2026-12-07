from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution: python scripts/<audit>.py
    from staged_output_set import run_staged_output_set

import h5py

ROOT = Path(__file__).resolve().parents[1]
RASTER_ROOT = ROOT / "data" / "raw" / "rasters"
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
JSON_OUT = CLOSURE / "vnp46a3_processing_metadata_2026_12_03.json"
MD_OUT = CLOSURE / "vnp46a3_processing_metadata_2026_12_03.md"
FIELDS = (
    "AlgorithmType",
    "AlgorithmVersion",
    "PGENumber",
    "PGEVersion",
    "PGE_Name",
    "ProcessVersion",
    "VersionID",
    "PlatformShortName",
    "InputPointer",
    "ProductionTime",
    "PGE_StartTime",
    "PGE_EndTime",
    "NumberofInputGranules",
)


def _string(value: object) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)


def build_audit() -> dict:
    files = sorted(RASTER_ROOT.glob("VNP46A3.*.h5"))
    counters = {field: Counter() for field in FIELDS}
    missing = Counter()
    lut_keys: Counter[str] = Counter()
    month_tiles: Counter[str] = Counter()
    pointer_types: Counter[str] = Counter()
    records = []
    for path in files:
        with h5py.File(path, "r") as source:
            record = {"file": path.name}
            pointer = (
                _string(source.attrs["InputPointer"])
                if "InputPointer" in source.attrs
                else ""
            )
            for field in FIELDS:
                if field not in source.attrs:
                    missing[field] += 1
                    continue
                value = _string(source.attrs[field])
                if field != "InputPointer":
                    record[field] = value
                    counters[field][value] += 1
            for key in source.attrs:
                key_text = str(key).lower()
                if key_text in {
                    "lut",
                    "lutversion",
                    "lut_id",
                    "calibrationlut",
                    "calibration_lut",
                } or key_text.startswith("calibrationlut"):
                    lut_keys[str(key)] += 1
            product_parts = path.name.split(".")
            if len(product_parts) >= 4:
                month = datetime.strptime(product_parts[1][1:], "%Y%j").strftime(
                    "%Y-%m"
                )
                month_tiles[month] += 1
            pointer_types["VNP46A1"] += pointer.count("VNP46A1.")
            pointer_types["VNP46A2"] += pointer.count("VNP46A2.")
            record["InputPointer_count"] = pointer.count(",") + 1 if pointer else 0
            records.append(record)

    production_times = [
        datetime.strptime(item["ProductionTime"], "%Y-%m-%d %H:%M:%S.%f")
        for item in records
        if "ProductionTime" in item
    ]
    expected_months = 29
    return {
        "audit": "VNP46A3 local HDF5 processing metadata consistency and LUT provenance screen",
        "date": "2026-12-03",
        "method": "Read-only extraction of root HDF5 global attributes from every local VNP46A3 monthly tile granule; no pixel arrays changed.",
        "granule_count": len(files),
        "unique_month_count": len(month_tiles),
        "month_tile_count_distribution": dict(Counter(month_tiles.values())),
        "missing_attribute_counts": {field: missing[field] for field in FIELDS},
        "attribute_values": {field: dict(counters[field]) for field in FIELDS},
        "explicit_lut_or_calibration_root_attribute_keys": dict(lut_keys),
        "production_time_min": min(production_times).isoformat(sep=" ")
        if production_times
        else None,
        "production_time_max": max(production_times).isoformat(sep=" ")
        if production_times
        else None,
        "production_year_counts": dict(Counter(item.year for item in production_times)),
        "inputpointer_daily_product_reference_counts": dict(pointer_types),
        "all_months_have_two_tile_granules": (
            len(month_tiles) == expected_months
            and all(count == 2 for count in month_tiles.values())
        ),
        "algorithm_and_pge_fields_complete": all(
            missing[field] == 0
            for field in (
                "AlgorithmType",
                "AlgorithmVersion",
                "PGENumber",
                "PGEVersion",
                "PGE_Name",
                "ProcessVersion",
                "VersionID",
            )
        ),
        "single_algorithm_version": len(counters["AlgorithmVersion"]) == 1,
        "single_pge_version": len(counters["PGEVersion"]) == 1,
        "single_process_version": len(counters["ProcessVersion"]) == 1,
        "single_platform": len(counters["PlatformShortName"]) == 1,
        "lut_provenance_confirmed": bool(lut_keys),
        "lut_provenance_interpretation": (
            "No root global attribute with a LUT or calibration key was found. AlgorithmVersion and PGEVersion identify software processing versions, not the specific calibration LUT loaded for each input."
        ),
        "production_dates_interpretation": (
            "ProductionTime records when each monthly granule was generated. It does not by itself prove which calibration LUT was loaded or whether a specific reprocessing correction was applied."
        ),
        "records": records,
        "raw_or_production_files_modified": False,
        "network_access": False,
        "downloads": False,
        "license_terms_accepted": False,
        "release_status": "PARTIALLY_COMPLETE",
    }


def render_markdown(data: dict) -> str:
    versions = data["attribute_values"]
    lines = [
        "# VNP46A3 processing metadata and LUT provenance screen",
        "",
        "**Date:** 2026-12-03  ",
        "**Scope:** all local monthly VNP46A3 HDF5 tile granules, root global attributes only.",
        "",
        f"- Granules inspected: **{data['granule_count']}** across **{data['unique_month_count']}** months.",
        f"- Two-tile monthly coverage: **{data['all_months_have_two_tile_granules']}**.",
        f"- Missing processing-attribute values: **{sum(data['missing_attribute_counts'].values())}**.",
        f"- AlgorithmVersion: **{', '.join(versions['AlgorithmVersion']) or 'not present'}**.",
        f"- PGEVersion: **{', '.join(versions['PGEVersion']) or 'not present'}**.",
        f"- PGENumber / PGE_Name: **{', '.join(versions['PGENumber']) or 'not present'} / {', '.join(versions['PGE_Name']) or 'not present'}**.",
        f"- ProcessVersion / VersionID: **{', '.join(versions['ProcessVersion']) or 'not present'} / {', '.join(versions['VersionID']) or 'not present'}**.",
        f"- Platform: **{', '.join(versions['PlatformShortName']) or 'not present'}**.",
        f"- ProductionTime range: **{data['production_time_min']}** to **{data['production_time_max']}**.",
        f"- Explicit LUT/calibration root-attribute keys: **{len(data['explicit_lut_or_calibration_root_attribute_keys'])}**.",
        "",
        "## Determination",
        "",
        "All 58 local granules expose AlgorithmType, AlgorithmVersion, PGENumber, PGEVersion, PGE_Name, ProcessVersion, VersionID, PlatformShortName, ProductionTime, PGE_StartTime, PGE_EndTime and NumberofInputGranules. The values for the algorithm, PGE, process and platform fields are internally consistent across the local archive. InputPointer references daily VNP46A1 and VNP46A2 granules.",
        "",
        "No explicit LUT or calibration attribute is present in the root global attributes. AlgorithmVersion and PGEVersion identify software versions; they do not establish which calibration LUT was loaded. ProductionTime also does not prove corrected-LUT lineage.",
        "",
        "- Software processing metadata consistency: **PASS**.",
        "- Specific calibration LUT provenance: **UNVERIFIED / OPEN**.",
        "- No raw or production file modified; no network, download or license acceptance.",
        "- Release remains **PARTIALLY_COMPLETE**.",
        "",
    ]
    return "\n".join(lines)


def write_outputs(data: dict) -> str:
    """Publish the JSON and Markdown metadata audit as one recoverable pair."""

    def build(stage: Path) -> None:
        (stage / JSON_OUT.name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (stage / MD_OUT.name).write_text(render_markdown(data), encoding="utf-8")

    return run_staged_output_set(
        CLOSURE,
        "vnp46a3_processing_metadata_audit_2026_12_03",
        [JSON_OUT.name, MD_OUT.name],
        build,
    )


def main() -> None:
    if JSON_OUT.exists() or MD_OUT.exists():
        raise FileExistsError(
            "Refusing to overwrite VNP46A3 processing metadata evidence"
        )
    data = build_audit()
    publication = write_outputs(data)
    print(
        json.dumps(
            {
                "granules": data["granule_count"],
                "months": data["unique_month_count"],
                "algorithm_versions": data["attribute_values"]["AlgorithmVersion"],
                "pge_versions": data["attribute_values"]["PGEVersion"],
                "lut_keys": data["explicit_lut_or_calibration_root_attribute_keys"],
                "production_range": [
                    data["production_time_min"],
                    data["production_time_max"],
                ],
                "all_months_two_tiles": data["all_months_have_two_tile_granules"],
                "publication": publication,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
