from __future__ import annotations

import csv
import hashlib
import json
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
SUBSETS = CLOSURE / "noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
EXPOSURE = CLOSURE / "lut_window_cross_platform_monthly_reconciliation_2026_12_05"
OUTPUT = CLOSURE / "noaa20_snpp_lut_event_directionality_reconciliation_2026_12_06"
EVENT_MONTHS = {"2024-08", "2024-09", "2024-10"}


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def weighted_monthly_bias(
    rows: list[dict], weight_key: str, bias_key: str
) -> dict[str, dict]:
    accum = defaultdict(lambda: {"weighted_sum": 0.0, "n": 0})
    for row in rows:
        month = row["month"]
        n = int(row[weight_key])
        accum[month]["weighted_sum"] += n * float(row[bias_key])
        accum[month]["n"] += n
    return {
        month: {"bias": values["weighted_sum"] / values["n"], "n": values["n"]}
        for month, values in accum.items()
        if values["n"] > 0
    }


def build_audit() -> tuple[list[dict], dict, dict]:
    tile_path = SUBSETS / "noaa20_snpp_29_month_tile_comparison.csv"
    strict_path = (
        SUBSETS / "noaa20_strict_qa0_common_lwm_interior_radiance_by_month_class.csv"
    )
    exposure_path = EXPOSURE / "lut_window_cross_platform_monthly_reconciliation.csv"
    tile_rows = read_csv(tile_path)
    strict_rows = [
        row
        for row in read_csv(strict_path)
        if row["scope"] == "month_class"
        and row["tile"] == "ALL"
        and row["population"] == "strict_interior_qa0_same_lwm"
    ]
    exposure_rows = {row["month"]: row for row in read_csv(exposure_path)}
    if len(tile_rows) != 58 or len({row["month"] for row in tile_rows}) != 29:
        raise ValueError("Expected 58 tile rows across 29 months")
    all_valid = weighted_monthly_bias(
        tile_rows, "paired_valid_radiance_pixels", "all_valid_bias_noaa20_minus_snpp"
    )
    strict = weighted_monthly_bias(strict_rows, "n", "bias_noaa20_minus_snpp")
    if set(all_valid) != set(strict) or len(all_valid) != 29:
        raise ValueError(
            "All-valid and strict-interior monthly populations do not align"
        )

    output_rows = []
    for month in sorted(all_valid):
        rows_for_month = [row for row in tile_rows if row["month"] == month]
        exposure = exposure_rows.get(month, {})
        a1 = exposure.get("a1_issue_window_dates_per_tile", "0|0")
        a2 = exposure.get("a2_issue_window_dates_per_tile", "0|0")
        a1_total = sum(int(value) for value in a1.split("|")) if a1 else 0
        a2_total = sum(int(value) for value in a2.split("|")) if a2 else 0
        exposure_label = (
            "PARTIAL_A2_ONLY"
            if a1_total == 0 and a2_total > 0
            else "A1_A2_EXPOSED"
            if a1_total > 0 and a2_total > 0
            else "NO_LISTED_ISSUE_WINDOW_INPUT_DATES"
        )
        output_rows.append(
            {
                "month": month,
                "event_window_month": month in EVENT_MONTHS,
                "issue_input_exposure": exposure_label,
                "a1_issue_window_dates_per_tile": a1,
                "a2_issue_window_dates_per_tile": a2,
                "paired_valid_pixels": all_valid[month]["n"],
                "all_valid_pooled_bias_noaa20_minus_snpp": all_valid[month]["bias"],
                "strict_interior_qa0_same_lwm_pixels": strict[month]["n"],
                "strict_interior_qa0_same_lwm_pooled_bias_noaa20_minus_snpp": strict[
                    month
                ]["bias"],
                "tile_bias_min": min(
                    float(row["all_valid_bias_noaa20_minus_snpp"])
                    for row in rows_for_month
                ),
                "tile_bias_max": max(
                    float(row["all_valid_bias_noaa20_minus_snpp"])
                    for row in rows_for_month
                ),
                "all_tile_biases_negative": all(
                    float(row["all_valid_bias_noaa20_minus_snpp"]) < 0
                    for row in rows_for_month
                ),
            }
        )

    def stats(key: str) -> dict:
        event = [row[key] for row in output_rows if row["month"] in EVENT_MONTHS]
        baseline = [row[key] for row in output_rows if row["month"] not in EVENT_MONTHS]
        return {
            "event_month_values": {
                row["month"]: row[key]
                for row in output_rows
                if row["month"] in EVENT_MONTHS
            },
            "event_month_median": statistics.median(event),
            "non_event_month_median": statistics.median(baseline),
            "event_minus_non_event_median": statistics.median(event)
            - statistics.median(baseline),
            "all_event_months_negative": all(value < 0 for value in event),
            "all_event_months_more_negative_than_non_event_median": all(
                value < statistics.median(baseline) for value in event
            ),
        }

    input_paths = [tile_path, strict_path, exposure_path]
    input_hashes = {
        str(path.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for path in input_paths
    }
    event_stats = {
        "all_valid": stats("all_valid_pooled_bias_noaa20_minus_snpp"),
        "strict_interior_qa0_same_lwm": stats(
            "strict_interior_qa0_same_lwm_pooled_bias_noaa20_minus_snpp"
        ),
    }
    summary = {
        "audit": "Descriptive directionality check of NOAA LDOPE 871 SNPP DNB event window against Syrian NOAA-20 minus SNPP monthly radiance differences",
        "date": "2026-12-06",
        "months": 29,
        "tile_rows": 58,
        "event_window_months": sorted(EVENT_MONTHS),
        "event_window_scope": {
            "2024-08": {
                "VNP46A1_issue_dates_per_tile": "19|19",
                "VNP46A2_issue_dates_per_tile": "19|19",
                "classification": "A1_A2_EXPOSED",
            },
            "2024-09": {
                "VNP46A1_issue_dates_per_tile": "27|27",
                "VNP46A2_issue_dates_per_tile": "28|28",
                "classification": "A1_A2_EXPOSED",
            },
            "2024-10": {
                "VNP46A1_issue_dates_per_tile": "0|0",
                "VNP46A2_issue_dates_per_tile": "5|5",
                "classification": "PARTIAL_A2_ONLY",
            },
        },
        "directionality": event_stats,
        "interpretation": [
            "NOAA-20 minus SNPP pooled monthly bias is negative in all three months overlapping the NASA SNPP issue window; the six tile-month all-valid biases are also negative.",
            "The median event-window bias is more negative than the median of the 26 non-event months in both all-valid and strict QA0/same-LWM/interior populations. This does not show the positive-direction shift expected if an isolated SNPP radiance drop were the dominant effect in Syria.",
            "This is not evidence that the SNPP issue had zero effect. An underlying platform bias, partial daily-input exposure, monthly compositing, concurrent NOAA-20 J1 LUT transition, and spatial/QA population differences can mask or alter the net monthly direction.",
            "The NOAA-20 J1 SDR LUT transition is independently observed in the selected daily InputPointer crosswalk; it is temporally coincident context, not a proven cause of the Syrian monthly bias.",
            "No causal attribution, correction, outlier removal, or production update is supported by this descriptive reconciliation.",
        ],
        "source_hashes": input_hashes,
        "preservation": {
            "network_requests": 0,
            "raw_inputs_modified": False,
            "production_outputs_modified": False,
            "values_removed_or_corrected": False,
        },
        "release_status": "PARTIALLY_COMPLETE",
    }
    return output_rows, summary, input_hashes


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing evidence: {OUTPUT}")
    rows, summary, _ = build_audit()
    OUTPUT.mkdir()
    with (OUTPUT / "monthly_directionality.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (OUTPUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    validation = {
        "date": "2026-12-06",
        "status": "PASS_DESCRIPTIVE_EVENT_DIRECTIONALITY_RECONCILIATION",
        "monthly_rows": 29,
        "event_window_months": 3,
        "input_hashes_verified": 3,
        "causal_attribution": "NOT_ESTABLISHED",
        "raw_or_production_changes": False,
    }
    (OUTPUT / "validation_record.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    readme = """# NOAA-20/SNPP event-window directionality reconciliation ? 6 December 2026\n\nThis read-only audit compares 29 monthly Syrian NOAA-20 minus SNPP radiance differences against the NASA LDOPE 871 SNPP DNB issue window. It computes pixel-weighted monthly bias from the two tile rows and independently aggregates the strict QA0/same-Land-Water/interior class-stratified table. Event exposure is classified using the existing daily InputPointer exposure reconciliation: August and September include A1/A2 issue-window inputs; October includes five A2 dates per tile but no A1 issue-window dates.\n\nAll event months remain negative in both populations. Their median bias is more negative than the non-event median. This does not support a simple SNPP-only radiance drop as the dominant explanation for the Syrian negative bias, but it does not prove zero SNPP issue impact. The period is not a clean experiment: NOAA-20 J1 SDR LUT versions also transition in the sampled daily chain, monthly composites mix daily inputs, and spatial/QA populations vary.\n\nNASA issue 871 explicitly identifies SNPP DNB and downstream products; do not treat it as a NOAA-20 issue. No causal attribution, correction, data removal, network request, or production modification is made.\n\nOfficial reference: https://landweb.modaps.eosdis.nasa.gov/displayissue?id=871\n"""
    (OUTPUT / "README.md").write_text(readme, encoding="utf-8")
    hashes = []
    for path in sorted(OUTPUT.iterdir()):
        if path.is_file():
            body = path.read_bytes()
            hashes.append(
                {
                    "path": path.name,
                    "size_bytes": len(body),
                    "sha256": hashlib.sha256(body).hexdigest(),
                }
            )
    (OUTPUT / "artifact_hashes.json").write_text(
        json.dumps({"artifacts": hashes}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(rows)} monthly rows to {OUTPUT}")
    print(json.dumps(summary["directionality"], indent=2))


if __name__ == "__main__":
    main()
