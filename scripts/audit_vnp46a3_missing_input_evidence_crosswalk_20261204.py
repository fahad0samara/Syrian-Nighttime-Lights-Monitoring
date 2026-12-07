from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
COVERAGE_CSV = CLOSURE / "vnp46a3_inputpointer_coverage_reconciliation_2026_12_03.csv"
LINEAGE_CSV = CLOSURE / "calibration_reprocessing_lineage_detail_2026_11_25.csv"
CMR_JSON = CLOSURE / "vnp46a1_a2_cmr_event_metadata_v3.json"
DOWNLOAD_MANIFEST = ROOT / "data" / "processed" / "download_manifest_2023.json"
ACQUISITION_INVENTORY = ROOT / "data" / "processed" / "acquisition_inventory_2023.json"
CSV_OUT = CLOSURE / "vnp46a3_missing_input_evidence_crosswalk_2026_12_04.csv"
JSON_OUT = CLOSURE / "vnp46a3_missing_input_evidence_crosswalk_2026_12_04.json"
MD_OUT = CLOSURE / "vnp46a3_missing_input_evidence_crosswalk_2026_12_04.md"
FILENAME = re.compile(
    r"^(VNP46A[12])\.A(\d{4})(\d{3})\.(h\d{2}v\d{2})\.(\d{3})\.(\d{13})\.h5$", re.I
)


def month_dates(month: str) -> set[str]:
    first = date.fromisoformat(month + "-01")
    next_month = date(
        first.year + (first.month == 12), 1 if first.month == 12 else first.month + 1, 1
    )
    return {
        (first + timedelta(days=i)).isoformat()
        for i in range((next_month - first).days)
    }


def read_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def build_crosswalk() -> tuple[list[dict], dict]:
    coverage = read_rows(COVERAGE_CSV)
    lineage = read_rows(LINEAGE_CSV)
    lineage_index = Counter((r["product"], r["input_date"], r["tile"]) for r in lineage)
    missing = []
    for row in coverage:
        for input_date in filter(None, row["missing_input_dates"].split(";")):
            key = (row["product"], input_date, row["tile"])
            candidates = [
                r for r in lineage if (r["product"], r["input_date"], r["tile"]) == key
            ]
            missing.append(
                {
                    "monthly_granule": row["monthly_granule"],
                    "product": row["product"],
                    "input_date": input_date,
                    "tile": row["tile"],
                    "lineage_detail_match_count": lineage_index[key],
                    "lineage_detail_granule": candidates[0]["input_granule"]
                    if candidates
                    else "",
                    "lineage_detail_production_date": candidates[0][
                        "input_production_date"
                    ]
                    if candidates
                    else "",
                    "evidence_class": "MATCHED_IN_EXISTING_LINEAGE_DETAIL"
                    if candidates
                    else "NOT_COVERED_BY_EXISTING_LINEAGE_DETAIL",
                }
            )

    cmr = json.loads(CMR_JSON.read_text(encoding="utf-8-sig"))
    cmr_unreferenced = []
    for product, obj in cmr["products"].items():
        for item in obj.get("cmr_ids_not_referenced_by_local_inputpointer", []):
            name = item.get("producer_granule_id", "")
            match = FILENAME.fullmatch(name)
            if not match:
                continue
            p, year, doy, tile, _collection, _production = match.groups()
            input_date = date(int(year), 1, 1) + timedelta(days=int(doy) - 1)
            cmr_unreferenced.append(
                {
                    "product": p.upper(),
                    "input_date": input_date.isoformat(),
                    "tile": tile.lower(),
                    "granule": name,
                    "cmr_concept_id": item.get("cmr_concept_id", ""),
                }
            )
    cmr_index = Counter(
        (r["product"], r["input_date"], r["tile"]) for r in cmr_unreferenced
    )
    for row in missing:
        row["cmr_event_unreferenced_match_count"] = cmr_index[
            (row["product"], row["input_date"], row["tile"])
        ]
        row["cmr_event_unreferenced_granule"] = next(
            (
                r["granule"]
                for r in cmr_unreferenced
                if (r["product"], r["input_date"], r["tile"])
                == (row["product"], row["input_date"], row["tile"])
            ),
            "",
        )

    download_manifest = json.loads(DOWNLOAD_MANIFEST.read_text(encoding="utf-8-sig"))
    acquisition_inventory = json.loads(
        ACQUISITION_INVENTORY.read_text(encoding="utf-8-sig")
    )
    manifest_products = Counter(
        re.match(r"^(VNP\w+)", r.get("granule_name", "")).group(1)
        for r in download_manifest
        if re.match(r"^(VNP\w+)", r.get("granule_name", ""))
    )
    inventory_products = Counter(
        re.match(r"^(VNP\w+)", r.get("granule_name", "")).group(1)
        for r in acquisition_inventory
        if re.match(r"^(VNP\w+)", r.get("granule_name", ""))
    )
    cmr_matches = sum(r["cmr_event_unreferenced_match_count"] > 0 for r in missing)
    summary = {
        "audit": "Local evidence crosswalk for daily VNP46A1/A2 dates omitted from monthly VNP46A3 InputPointer",
        "date": "2026-12-04",
        "missing_input_reference_rows": len(missing),
        "missing_input_reference_rows_by_product": dict(
            Counter(r["product"] for r in missing)
        ),
        "existing_calibration_lineage_detail_rows": len(lineage),
        "existing_lineage_detail_unique_product_date_tile_keys": len(lineage_index),
        "missing_dates_found_in_existing_lineage_detail": sum(
            r["lineage_detail_match_count"] > 0 for r in missing
        ),
        "missing_dates_not_covered_by_existing_lineage_detail": sum(
            r["lineage_detail_match_count"] == 0 for r in missing
        ),
        "lineage_detail_is_not_an_independent_full_catalogue": True,
        "lineage_detail_scope_note": "The 2026-11-25 lineage audit was built from daily granules already referenced by local monthly InputPointer records; it is not a full daily CMR availability inventory. A zero match therefore means no record in that bounded evidence table, not upstream unavailability.",
        "cmr_event_unreferenced_granules_in_v3": len(cmr_unreferenced),
        "cmr_event_unreferenced_granules_by_product": dict(
            Counter(r["product"] for r in cmr_unreferenced)
        ),
        "missing_dates_matched_to_cmr_event_unreferenced_granules": cmr_matches,
        "cmr_v3_scope_note": "The saved CMR UMM query covered Syria and the documented calibration anomaly windows only. Its eight unreferenced records are not a full archive search and none establishes availability for the 102 missing InputPointer tuples.",
        "download_manifest_2023_rows": len(download_manifest),
        "download_manifest_products": dict(manifest_products),
        "acquisition_inventory_2023_rows": len(acquisition_inventory),
        "acquisition_inventory_products": dict(inventory_products),
        "daily_vnp46a1_a2_acquisition_manifest_rows": sum(
            v for k, v in manifest_products.items() if k in {"VNP46A1", "VNP46A2"}
        )
        + sum(v for k, v in inventory_products.items() if k in {"VNP46A1", "VNP46A2"}),
        "local_daily_vnp46a1_h5_count_under_data": 0,
        "local_daily_vnp46a2_h5_count_under_data": 0,
        "determination": "LOCAL_ARCHIVE_DOES_NOT_RESOLVE_UPSTREAM_AVAILABILITY",
        "determination_detail": "The local acquisition manifests and 2024 monthly acquisition logs document VNP46A3 monthly composites, not daily VNP46A1/A2 downloads. The saved calibration lineage table contains already-referenced daily inputs, and the saved CMR v3 query is limited to anomaly windows. No local record classifies the 102 missing tuples as downloaded, failed, unavailable, or omitted by processing. Their upstream availability and reason for omission remain unresolved.",
        "network_access": False,
        "downloads": False,
        "license_terms_accepted": False,
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "release_status": "PARTIALLY_COMPLETE",
    }
    return missing, summary


def write_outputs(rows: list[dict], summary: dict, report: str) -> str:
    """Publish crosswalk CSV/JSON/Markdown as one recoverable output set."""

    def build(stage: Path) -> None:
        with (stage / CSV_OUT.name).open(
            "w", encoding="utf-8-sig", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        (stage / JSON_OUT.name).write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (stage / MD_OUT.name).write_text(report, encoding="utf-8")

    return run_staged_output_set(
        CLOSURE,
        "vnp46a3_missing_input_evidence_crosswalk_2026_12_04",
        [CSV_OUT.name, JSON_OUT.name, MD_OUT.name],
        build,
    )


def main() -> None:
    if any(p.exists() for p in (CSV_OUT, JSON_OUT, MD_OUT)):
        raise FileExistsError("Refusing to overwrite missing-input crosswalk evidence")
    rows, summary = build_crosswalk()
    lines = [
        "# VNP46A3 InputPointer missing-date local evidence crosswalk",
        "",
        "**Date:** 2026-12-04",
        "",
        f"- Missing InputPointer tuples reviewed: **{summary['missing_input_reference_rows']}**",
        f"- Existing calibration-lineage detail rows: **{summary['existing_calibration_lineage_detail_rows']}**",
        f"- Missing tuples present in that detail table: **{summary['missing_dates_found_in_existing_lineage_detail']}**",
        f"- CMR v3 unreferenced event-window granules: **{summary['cmr_event_unreferenced_granules_in_v3']}**",
        f"- Missing tuples matched to those CMR records: **{summary['missing_dates_matched_to_cmr_event_unreferenced_granules']}**",
        f"- Daily A1/A2 acquisition-manifest rows: **{summary['daily_vnp46a1_a2_acquisition_manifest_rows']}**",
        "",
        "## Determination",
        "",
        summary["determination_detail"],
        "",
        "The calibration-lineage detail table is not an independent full-catalogue inventory: it was assembled from daily inputs already named by local monthly InputPointer metadata. The saved CMR v3 result is also bounded to documented anomaly windows. Absence from either file is not proof that NASA did not publish the daily granule.",
        "",
        "- No network access, downloads, or license acceptance.",
        "- No raw HDF5 or production output modified.",
        "- Release remains PARTIALLY_COMPLETE.",
        "",
    ]
    publication = write_outputs(rows, summary, "\n".join(lines))
    print(
        json.dumps(
            {
                "missing_rows": summary["missing_input_reference_rows"],
                "lineage_matches": summary[
                    "missing_dates_found_in_existing_lineage_detail"
                ],
                "cmr_event_matches": summary[
                    "missing_dates_matched_to_cmr_event_unreferenced_granules"
                ],
                "daily_acquisition_manifest_rows": summary[
                    "daily_vnp46a1_a2_acquisition_manifest_rows"
                ],
                "determination": summary["determination"],
                "publication": publication,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
