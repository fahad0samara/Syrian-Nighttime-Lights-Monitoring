from __future__ import annotations

import csv
import json
from collections import deque
from pathlib import Path

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
SOURCE = CLOSURE / "high_tail_pixel_monthly_trajectories_2026_12_03.csv"
CSV_OUT = CLOSURE / "high_tail_pixel_spatial_components_2026_12_03.csv"
JSON_OUT = CLOSURE / "high_tail_pixel_spatial_components_2026_12_03.json"
MD_OUT = CLOSURE / "high_tail_pixel_spatial_components_2026_12_03.md"
MONTHS = (
    "2024_01",
    "2024_05",
    "2024_06",
    "2024_07",
    "2024_08",
    "2024_09",
    "2024_10",
    "2024_11",
)


def connected_components(points: set[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    remaining = set(points)
    result = []
    while remaining:
        start = min(remaining)
        remaining.remove(start)
        queue = deque([start])
        component = []
        while queue:
            row, col = queue.popleft()
            component.append((row, col))
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    neighbor = (row + dr, col + dc)
                    if (dr or dc) and neighbor in remaining:
                        remaining.remove(neighbor)
                        queue.append(neighbor)
        result.append(sorted(component))
    return sorted(result, key=lambda item: (-len(item), item[0]))


def build_audit():
    with SOURCE.open(encoding="utf-8-sig", newline="") as stream:
        source_rows = list(csv.DictReader(stream))
    if len(source_rows) != 336:
        raise ValueError(f"Expected 336 trajectory rows, got {len(source_rows)}")
    event = [row for row in source_rows if row["side"] == "event"]
    if len(event) != 168:
        raise ValueError(f"Expected 168 event observations, got {len(event)}")
    selected = {}
    for row in event:
        if row["exceeds_1000"].lower() == "true":
            key = (int(row["row"]), int(row["column"]))
            selected.setdefault(key, []).append(row)
    if len(selected) != 21:
        raise ValueError(
            f"Expected 21 unique event high-tail pixels, got {len(selected)}"
        )

    overall_components = connected_components(set(selected))
    overall = []
    for index, component in enumerate(overall_components, 1):
        values = [selected[key][0] for key in component]
        rows = [key[0] for key in component]
        cols = [key[1] for key in component]
        overall.append(
            {
                "component_id": index,
                "pixel_count": len(component),
                "row_min": min(rows),
                "row_max": max(rows),
                "column_min": min(cols),
                "column_max": max(cols),
                "latitude_min": min(float(row["latitude"]) for row in values),
                "latitude_max": max(float(row["latitude"]) for row in values),
                "longitude_min": min(float(row["longitude"]) for row in values),
                "longitude_max": max(float(row["longitude"]) for row in values),
                "event_pixel_month_exceedances": sum(
                    len(selected[key]) for key in component
                ),
                "maximum_pixel_month_persistence": max(
                    len(selected[key]) for key in component
                ),
            }
        )

    monthly_rows = []
    monthly_summary = []
    for month in MONTHS:
        active_rows = [
            row
            for row in event
            if row["event_month"] == month and row["exceeds_1000"].lower() == "true"
        ]
        points = {(int(row["row"]), int(row["column"])) for row in active_rows}
        components = connected_components(points)
        monthly_summary.append(
            {
                "event_month": month,
                "active_pixels": len(points),
                "components_8_neighbor": len(components),
                "component_sizes": [len(component) for component in components],
            }
        )
        lookup = {(int(row["row"]), int(row["column"])): row for row in active_rows}
        for index, component in enumerate(components, 1):
            values = [lookup[key] for key in component]
            rows = [key[0] for key in component]
            cols = [key[1] for key in component]
            monthly_rows.append(
                {
                    "event_month": month,
                    "monthly_component_id": index,
                    "pixel_count": len(component),
                    "row_min": min(rows),
                    "row_max": max(rows),
                    "column_min": min(cols),
                    "column_max": max(cols),
                    "latitude_min": min(float(row["latitude"]) for row in values),
                    "latitude_max": max(float(row["latitude"]) for row in values),
                    "longitude_min": min(float(row["longitude"]) for row in values),
                    "longitude_max": max(float(row["longitude"]) for row in values),
                }
            )

    summary = {
        "audit": "Eight-neighbor connected components of exact VNP46A3 high-tail pixels",
        "date": "2026-12-03",
        "source": "high_tail_pixel_monthly_trajectories_2026_12_03.csv",
        "threshold_nw_cm2_sr": 1000,
        "cohort_selection": "Pixels exceeding the threshold in at least one of the eight 2024 event months",
        "connectivity": "Eight-neighbor adjacency on the native HDF5 row/column grid",
        "unique_pixels": len(selected),
        "overall_component_count": len(overall),
        "overall_components": overall,
        "monthly": monthly_summary,
        "monthly_component_rows": len(monthly_rows),
        "total_event_pixel_month_exceedances": sum(
            len(observations) for observations in selected.values()
        ),
        "limitations": [
            "Connectedness is a descriptive grid-topology result, not a spatial significance test.",
            "The 21-pixel cohort was selected by event-window radiance and is not representative of Syria.",
            "Spatial clustering does not identify a physical source or establish an artifact, calibration defect, or causal event effect.",
            "No raw HDF5 or production output was modified.",
        ],
        "raw_or_production_files_modified": False,
        "network_access": False,
        "downloads": False,
        "license_terms_accepted": False,
        "release_status": "PARTIALLY_COMPLETE",
    }
    return monthly_rows, summary


def write_outputs(rows: list[dict], summary: dict, report: str) -> str:
    """Publish the spatial component CSV/JSON/Markdown set transactionally."""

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
        "high_tail_pixel_spatial_components_2026_12_03",
        [CSV_OUT.name, JSON_OUT.name, MD_OUT.name],
        build,
    )


def main():
    if any(path.exists() for path in (CSV_OUT, JSON_OUT, MD_OUT)):
        raise FileExistsError(
            "Refusing to overwrite high-tail spatial component evidence"
        )
    rows, summary = build_audit()
    lines = [
        "# Spatial components of recurring high-tail pixels",
        "",
        "**Date:** 2026-12-03",
        "",
        f"- Event-selected pixels: **{summary['unique_pixels']}**",
        f"- Overall 8-neighbor components: **{summary['overall_component_count']}**",
        f"- Total event pixel-month exceedances: **{summary['total_event_pixel_month_exceedances']}**",
        f"- Monthly component records: **{summary['monthly_component_rows']}**",
        "",
        "## Overall cohort components",
        "",
        "| Component | Pixels | Row range | Column range | Exceedances | Max persistence |",
        "|---:|---:|---|---|---:|---:|",
    ]
    for item in summary["overall_components"]:
        lines.append(
            f"| {item['component_id']} | {item['pixel_count']} | "
            f"{item['row_min']}–{item['row_max']} | "
            f"{item['column_min']}–{item['column_max']} | "
            f"{item['event_pixel_month_exceedances']} | "
            f"{item['maximum_pixel_month_persistence']} |"
        )
    lines += [
        "",
        "## Monthly connected components",
        "",
        "| Event month | Active pixels | Components | Component sizes |",
        "|---|---:|---:|---|",
    ]
    for item in summary["monthly"]:
        lines.append(
            f"| {item['event_month']} | {item['active_pixels']} | "
            f"{item['components_8_neighbor']} | {item['component_sizes']} |"
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "The 21 pixels that exceeded 1,000 in at least one event month form two disconnected eight-neighbor components on the native grid: a 17-pixel component and a four-pixel component. Monthly exceedance pixels form one to three components depending on the month. This establishes that the selected high tail is spatially clustered in two separate grid neighborhoods, but it does not identify a source, establish statistical significance, or prove an artifact/calibration issue. The selected cohort is not representative of Syria.",
        "",
        "- No source attribution or causal interpretation is made.",
        "- No threshold filtering or production correction is proposed.",
        "- Raw HDF5 and production outputs remain unchanged.",
        "- Release remains PARTIALLY_COMPLETE.",
        "",
    ]
    publication = write_outputs(rows, summary, "\n".join(lines))
    print(
        json.dumps(
            {
                "pixels": summary["unique_pixels"],
                "overall_components": summary["overall_component_count"],
                "component_sizes": [
                    item["pixel_count"] for item in summary["overall_components"]
                ],
                "monthly_component_counts": [
                    item["components_8_neighbor"] for item in summary["monthly"]
                ],
                "monthly_rows": len(rows),
                "publication": publication,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
