from __future__ import annotations

import hashlib
import json
from pathlib import Path

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
OUTPUT_MD = CLOSURE / "event_window_input_coverage_context_2026_12_03.md"
OUTPUT_JSON = CLOSURE / "event_window_input_coverage_context_2026_12_03.json"


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_outputs(results: dict, report: str) -> str:
    """Publish the event-window Markdown/JSON pair transactionally."""

    def build(stage: Path) -> None:
        (stage / OUTPUT_MD.name).write_text(report, encoding="utf-8")
        (stage / OUTPUT_JSON.name).write_text(
            json.dumps(results, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    return run_staged_output_set(
        CLOSURE,
        "event_window_input_coverage_context_2026_12_03",
        [OUTPUT_MD.name, OUTPUT_JSON.name],
        build,
    )


def main() -> None:
    # Fail closed before reading evidence or creating either fixed output.
    existing = [p for p in (OUTPUT_MD, OUTPUT_JSON) if p.exists()]
    if existing:
        raise FileExistsError(
            f"Refusing to overwrite existing event-window audit: {existing}"
        )

    event_path = CLOSURE / "vnp46a3_inputpointer_event_overlap_summary_v2.json"
    monthly_path = CLOSURE / "known_calibration_event_2024_vnp46a3_audit.json"
    event_data = json.loads(event_path.read_text(encoding="utf-8-sig"))
    monthly_data = json.loads(monthly_path.read_text(encoding="utf-8-sig"))

    event_rows = []
    for event_id, item in event_data["event_input_overlaps"].items():
        expected = item.get("expected_daily_input_records")
        present = item.get("present_daily_input_records")
        missing = item.get("missing_expected_daily_input_records")
        event_rows.append(
            {
                "event_id": event_id,
                "label": item.get("label"),
                "window_start": item.get("window_start"),
                "window_end": item.get("window_end"),
                "expected_grid_records": expected,
                "listed_input_records": present,
                "unlisted_vs_event_grid": missing,
                "listed_fraction_pct": round(100 * present / expected, 3)
                if expected
                else None,
                "listed_dates": item.get("unique_input_dates_present", []),
                "products_present": item.get("products_present", {}),
                "unlisted_examples": item.get("missing_expected_inputs", [])[:8],
                "interpretation": "Lineage overlap only. The event-grid comparator is not a NASA-validated monthly completeness requirement; absent InputPointer references do not establish missing monthly pixels or contamination.",
            }
        )

    month_rows = []
    for month, values in sorted(monthly_data["monthly_raw_qa_context"].items()):
        if month.startswith("2024-") or month in {"2025-01", "2025-02", "2025-03"}:
            month_rows.append(
                {
                    "month": month,
                    "valid_radiance_pixels": int(values["snow_free_valid_radiance"]),
                    "qa0_share_pct": values["snow_free_qa0_share_of_valid_pct"],
                    "qa1_pixels": int(values["snow_free_qa1"]),
                    "qa2_pixels": int(values["snow_free_qa2"]),
                    "valid_radiance_sum": values["snow_free_radiance_sum_valid"],
                    "mean_valid_radiance": values["snow_free_mean_radiance_valid"],
                }
            )

    all_missing_refs = [
        (entry.get("monthly_granule"), entry.get("product"), entry.get("input_date"))
        for overlap in event_data["event_input_overlaps"].values()
        for entry in overlap.get("missing_expected_inputs", [])
    ]
    unique_missing_refs = set(all_missing_refs)

    totals = {
        "event_windows_reviewed": len(event_rows),
        "event_grid_expected_records": sum(
            x["expected_grid_records"] for x in event_rows
        ),
        "inputpointer_listed_records": sum(
            x["listed_input_records"] for x in event_rows
        ),
        "unlisted_vs_event_grid_records": sum(
            x["unlisted_vs_event_grid"] for x in event_rows
        ),
        "unlisted_event_occurrences": len(all_missing_refs),
        "unique_unlisted_input_references": len(unique_missing_refs),
        "duplicate_event_occurrences": len(all_missing_refs) - len(unique_missing_refs),
        "event_windows_overlap": True,
        "event_grid_comparator_is_validated_completeness_requirement": False,
        "causal_impact_established": False,
        "syria_pixel_impact_established": False,
    }
    results = {
        "audit_date": "2026-12-03",
        "scope": "Read-only reconciliation of existing VNP46A3 InputPointer event-overlap summary and monthly raw QA/radiance context.",
        "totals": totals,
        "event_windows": event_rows,
        "monthly_context": month_rows,
        "conclusions": [
            "The calibration-coefficient event (2024-08-13 to 2024-10-05) has 210 listed InputPointer records against a 216-record date/tile/product event-grid comparator; the six unlisted references fall on 2024-09-26/27, overlapping the separately documented GPS/geolocation outage.",
            "Other documented outage windows also have unlisted references: January 2024 downlink, May-June 2024 GPS degradation, July 2024 GPS/CDP outages, September 2024 GPS outage, and November 2024 GPS degradation. These are lineage flags, not proof of monthly composite incompleteness or Syria pixel impact.",
            "Some event windows have complete listed references (April 2024 SBC event, August 30 2024 downlink event, January 20 2025 downlink event, and February/March 2025 reprocessing windows). Complete InputPointer presence does not prove radiometric correctness.",
            "Monthly QA0 shares and valid-radiance summaries are descriptive product outputs. High QA0 share does not validate radiometric calibration or exclude localized event impact; monthly aggregate radiance variation is not causal evidence.",
            "The previous theoretical full-calendar daily reference count remains unvalidated as a completeness requirement. No missing-required-input count, monthly pixel loss, or calibration contamination is asserted from this comparator.",
        ],
        "safeguards": {
            "raw_hdf5_modified": False,
            "production_outputs_modified": False,
            "existing_evidence_modified": False,
            "network_access": False,
            "downloads": False,
            "license_terms_accepted": False,
        },
        "source_evidence": [
            {
                "path": f"data/readiness/project_closure_2026_11/{event_path.name}",
                "size_bytes": event_path.stat().st_size,
                "sha256": digest(event_path),
            },
            {
                "path": f"data/readiness/project_closure_2026_11/{monthly_path.name}",
                "size_bytes": monthly_path.stat().st_size,
                "sha256": digest(monthly_path),
            },
        ],
    }
    lines = [
        "# Event-window InputPointer coverage and monthly QA context — 3 December 2026",
        "",
        "**Determination: `LINEAGE_ONLY_NO_PIXEL_IMPACT_DETERMINED`.** This is a read-only reconciliation of existing event-window metadata and monthly QA/radiance summaries. It does not rerun processing or modify data.",
        "",
        "## Event-window InputPointer records",
        "",
        "The table compares references listed in VNP46A3 `InputPointer` against the event-specific date × tile × product grid used by the existing audit. That grid is a diagnostic comparator, not an independently validated requirement that every date be present.",
        "",
        "| Event | Window | Listed / comparator | Unlisted references |",
        "|---|---|---:|---:|",
    ]
    for row in event_rows:
        lines.append(
            f"| {row['event_id']} — {row['label']} | {row['window_start']} to {row['window_end']} | {row['listed_input_records']} / {row['expected_grid_records']} | {row['unlisted_vs_event_grid']} |"
        )
    lines += [
        "",
        "## Calibration-event detail",
        "",
        "The 2024-08-13 to 2024-10-05 calibration-coefficient window lists 210 of 216 event-grid references. The six unlisted references are for 2024-09-26/27 in the two Syria tiles and overlap NASA's separately documented GPS/geolocation outage. This is temporal overlap only; it does not prove why each reference is absent or quantify a pixel-level effect.",
        "",
        "## Monthly QA/radiance context",
        "",
        "| Month | Valid radiance pixels | QA0 share (%) | QA1 pixels | QA2 pixels | Mean valid radiance |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in month_rows:
        lines.append(
            f"| {row['month']} | {row['valid_radiance_pixels']:,} | {row['qa0_share_pct']:.4f} | {row['qa1_pixels']:,} | {row['qa2_pixels']:,} | {row['mean_valid_radiance']:.6f} |"
        )
    lines += [
        "",
        "These are monthly aggregate context variables, not event-specific pixel diagnostics. A high QA0 share does not establish radiometric calibration quality. Month-to-month radiance changes are affected by seasonality, geography, human activity, observation conditions and other factors; they cannot be attributed to an event from this table.",
        "",
        "## Decision",
        "",
        "- Retain the calibration LUT and Syria spatial-impact gates as open.",
        "- Treat event-window InputPointer omissions as documented lineage context, not as confirmed missing monthly pixels.",
        "- Do not infer that complete InputPointer coverage proves unaffected radiance.",
        "- Do not apply a correction or alter production outputs.",
        "- No network access, downloads, or license acceptance were performed.",
        "",
        "## Evidence integrity",
        "",
        "The JSON companion records SHA-256 and sizes for both source summaries. Both outputs are additive and the script refuses to overwrite either existing output.",
    ]
    publication = write_outputs(results, "\n".join(lines) + "\n")
    print(
        json.dumps(
            {
                "events": len(event_rows),
                "expected_grid_records": totals["event_grid_expected_records"],
                "listed": totals["inputpointer_listed_records"],
                "unlisted_vs_grid": totals["unlisted_vs_event_grid_records"],
                "monthly_contexts": len(month_rows),
                "determination": "LINEAGE_ONLY_NO_PIXEL_IMPACT_DETERMINED",
                "outputs": [str(OUTPUT_MD), str(OUTPUT_JSON)],
                "publication": publication,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
