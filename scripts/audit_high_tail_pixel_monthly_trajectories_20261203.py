from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
SOURCE = ROOT / "scripts" / "audit_high_tail_pixel_temporal_persistence_20261203.py"
CSV_OUT = CLOSURE / "high_tail_pixel_monthly_trajectories_2026_12_03.csv"
JSON_OUT = CLOSURE / "high_tail_pixel_monthly_trajectories_2026_12_03.json"
MD_OUT = CLOSURE / "high_tail_pixel_monthly_trajectories_2026_12_03.md"


def load_source():
    spec = importlib.util.spec_from_file_location(
        "high_tail_persistence_source", SOURCE
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load source persistence audit")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_artifact():
    _, base = load_source().build_review()
    rows = base["high_tail_pixel_monthly_observations"]
    if len(rows) != 21 * 8 * 2:
        raise ValueError(f"Unexpected trajectory row count: {len(rows)}")
    if len({(r["row"], r["column"]) for r in rows}) != 21:
        raise ValueError("Expected exactly 21 unique high-tail pixels")
    event_high = [r for r in rows if r["side"] == "event" and r["exceeds_1000"]]
    reference_high = [r for r in rows if r["side"] == "reference" and r["exceeds_1000"]]
    qa_counts = {}
    for row in event_high:
        qa_counts[str(row["qa"])] = qa_counts.get(str(row["qa"]), 0) + 1
    summary = {
        "audit": "Monthly QA/Num/Std trajectories for exact pixels exceeding 1000 in the 2024 event window",
        "date": "2026-12-03",
        "source_audit": "high_tail_pixel_temporal_persistence_2026_12_03.json",
        "unique_pixels": 21,
        "event_reference_pairs": 8,
        "rows": len(rows),
        "event_exceedances_gt1000": len(event_high),
        "reference_exceedances_gt1000": len(reference_high),
        "event_exceedance_qa_distribution": qa_counts,
        "event_exceedance_num_median": median(r["num"] for r in event_high),
        "event_exceedance_std_median": median(r["std"] for r in event_high),
        "monthly": [],
        "limitations": [
            "The 21 pixels were selected because at least one 2024 event-month value exceeded 1000 nW/(cm2 sr); this is a selected high-tail cohort, not a representative sample.",
            "QA, Num and Std are product fields and do not independently validate radiometric correctness or identify the physical source.",
            "The 2023 same-month observations are one-year comparators, not a long-term climatology.",
            "No raw HDF5 or production output was modified; no network access, downloads or license acceptance.",
        ],
        "raw_or_production_files_modified": False,
        "network_access": False,
        "downloads": False,
        "license_terms_accepted": False,
        "release_status": "PARTIALLY_COMPLETE",
    }
    for month in sorted({r["event_month"] for r in rows}):
        ev = [r for r in rows if r["event_month"] == month and r["side"] == "event"]
        ref = [
            r for r in rows if r["event_month"] == month and r["side"] == "reference"
        ]
        high = [r for r in ev if r["exceeds_1000"]]
        summary["monthly"].append(
            {
                "event_month": month,
                "reference_month": ev[0]["reference_month"],
                "event_gt1000": len(high),
                "reference_gt1000": sum(r["exceeds_1000"] for r in ref),
                "event_gt1000_qa_distribution": {
                    str(q): sum(r["qa"] == q for r in high)
                    for q in sorted({r["qa"] for r in high})
                },
                "event_gt1000_num_median": median(r["num"] for r in high)
                if high
                else None,
                "event_gt1000_std_median": median(r["std"] for r in high)
                if high
                else None,
                "event_cohort_radiance_median": median(r["radiance"] for r in ev),
                "reference_cohort_radiance_median": median(r["radiance"] for r in ref),
            }
        )
    return rows, summary


def write_outputs(rows: list[dict], summary: dict, report: str) -> str:
    """Publish the monthly trajectory CSV/JSON/Markdown set transactionally."""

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
        "high_tail_pixel_monthly_trajectories_2026_12_03",
        [CSV_OUT.name, JSON_OUT.name, MD_OUT.name],
        build,
    )


def main():
    if any(p.exists() for p in (CSV_OUT, JSON_OUT, MD_OUT)):
        raise FileExistsError(
            "Refusing to overwrite monthly high-tail trajectory evidence"
        )
    rows, summary = build_artifact()
    lines = [
        "# Monthly trajectories for recurring high-tail pixels",
        "",
        "**Date:** 2026-12-03",
        "",
        f"- Exact pixels in selected cohort: **{summary['unique_pixels']}**",
        f"- Event/reference monthly pairs: **{summary['event_reference_pairs']}**",
        f"- Detailed observations: **{summary['rows']}**",
        f"- 2024 event exceedances above 1,000: **{summary['event_exceedances_gt1000']}**",
        f"- 2023 reference exceedances above 1,000: **{summary['reference_exceedances_gt1000']}**",
        f"- QA distribution among event exceedances: **{summary['event_exceedance_qa_distribution']}**",
        f"- Median Num among event exceedances: **{summary['event_exceedance_num_median']}**",
        f"- Median Std among event exceedances: **{summary['event_exceedance_std_median']}**",
        "",
        "## Monthly summary",
        "",
        "| Event month | Reference month | Event >1000 | Reference >1000 | QA distribution | Median Num | Median Std |",
        "|---|---|---:|---:|---|---:|---:|",
    ]
    for m in summary["monthly"]:
        lines.append(
            f"| {m['event_month']} | {m['reference_month']} | {m['event_gt1000']} | {m['reference_gt1000']} | {m['event_gt1000_qa_distribution']} | {m['event_gt1000_num_median']} | {m['event_gt1000_std_median']} |"
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "This table exposes the month-by-month product fields for the exact 21-pixel cohort selected by an event-window threshold. It enables inspection of whether radiance exceedances coincide with QA, observation-count (Num), and within-month variability (Std) patterns. These fields are descriptive and not independent validation. The cohort is selected on the event values, so its aggregate medians must not be generalized to Syria or to all pixels.",
        "",
        "- No source is identified and no flare, industrial site, artifact, or calibration defect is asserted.",
        "- No threshold filtering or production correction is proposed.",
        "- Raw HDF5 and production outputs remain unchanged.",
        "- Release remains PARTIALLY_COMPLETE.",
        "",
    ]
    publication = write_outputs(rows, summary, "\n".join(lines))
    print(
        json.dumps(
            {
                "rows": len(rows),
                "pixels": summary["unique_pixels"],
                "event_exceedances": summary["event_exceedances_gt1000"],
                "reference_exceedances": summary["reference_exceedances_gt1000"],
                "qa": summary["event_exceedance_qa_distribution"],
                "publication": publication,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
