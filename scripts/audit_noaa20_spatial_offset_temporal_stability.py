from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
E = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)
HOTSPOT = E / "noaa20_hotspot_spatial_cross_correlation.json"
CONTROL = E / "noaa20_control_site_spatial_cross_correlation.json"
OUT_JSON = E / "noaa20_spatial_offset_temporal_stability.json"
OUT_SITE_CSV = E / "noaa20_spatial_offset_temporal_stability_by_site.csv"
OUT_MONTH_CSV = E / "noaa20_spatial_offset_temporal_stability_by_month.csv"
OUT_MD = E / "noaa20_spatial_offset_temporal_stability.md"
SIZES = (3, 5, 7)


def is_nonzero(row: dict) -> bool:
    return row["best_shift_corr"] is not None and (
        row["best_shift_dy"] != 0 or row["best_shift_dx"] != 0
    )


def offset(row: dict) -> tuple[int, int]:
    return row["best_shift_dy"], row["best_shift_dx"]


def summarize_margins(rows: list[dict]) -> dict:
    margins = [
        row["best_minus_runner_up_corr"]
        for row in rows
        if row.get("best_minus_runner_up_corr") is not None
    ]
    if not margins:
        return {
            "count": 0,
            "median": None,
            "p10": None,
            "p25": None,
            "p75": None,
            "minimum": None,
            "share_below_0_01": None,
            "share_below_0_05": None,
        }
    values = np.asarray(margins, dtype=float)
    return {
        "count": int(values.size),
        "median": float(np.median(values)),
        "p10": float(np.quantile(values, 0.10)),
        "p25": float(np.quantile(values, 0.25)),
        "p75": float(np.quantile(values, 0.75)),
        "minimum": float(np.min(values)),
        "share_below_0_01": float(np.mean(values < 0.01)),
        "share_below_0_05": float(np.mean(values < 0.05)),
    }


def summarize_site(rows: list[dict], group: str, size: int) -> dict:
    rows = sorted(rows, key=lambda row: row["month"])
    usable = [row for row in rows if row["best_shift_corr"] is not None]
    moved = [row for row in usable if is_nonzero(row)]
    west = [row for row in moved if row["best_shift_dx"] == -1]
    counts = Counter(offset(row) for row in usable)
    mode_offset, mode_count = counts.most_common(1)[0] if counts else (None, 0)
    adjacent_usable = 0
    adjacent_nonzero = 0
    adjacent_same_nonzero = 0
    for previous, current in zip(rows, rows[1:]):
        if previous["best_shift_corr"] is None or current["best_shift_corr"] is None:
            continue
        if (
            previous["month"][:4] + previous["month"][5:7]
            == current["month"][:4] + current["month"][5:7]
        ):
            continue
        # The source records are monthly and sorted; explicitly require calendar adjacency.
        py, pm = map(int, previous["month"].split("-"))
        cy, cm = map(int, current["month"].split("-"))
        if (py + (pm == 12), (pm % 12) + 1) != (cy, cm):
            continue
        adjacent_usable += 1
        if is_nonzero(previous) and is_nonzero(current):
            adjacent_nonzero += 1
            if offset(previous) == offset(current):
                adjacent_same_nonzero += 1
    return {
        "group": group,
        "site_id": rows[0]["site_id"] if rows else "",
        "tile": rows[0]["tile"] if rows else "",
        "window_size": size,
        "total_months": len(rows),
        "usable_months": len(usable),
        "zero_best_months": len(usable) - len(moved),
        "zero_best_share": (len(usable) - len(moved)) / len(usable) if usable else None,
        "nonzero_best_months": len(moved),
        "nonzero_best_share": len(moved) / len(usable) if usable else None,
        "dx_minus_one_months": len(west),
        "dx_minus_one_share_among_nonzero": len(west) / len(moved) if moved else None,
        "modal_offset_dy": mode_offset[0] if mode_offset is not None else None,
        "modal_offset_dx": mode_offset[1] if mode_offset is not None else None,
        "modal_offset_months": mode_count,
        "modal_offset_share_of_usable": mode_count / len(usable) if usable else None,
        "adjacent_usable_month_pairs": adjacent_usable,
        "adjacent_nonzero_month_pairs": adjacent_nonzero,
        "adjacent_same_nonzero_offset_pairs": adjacent_same_nonzero,
        "same_offset_share_of_adjacent_nonzero_pairs": adjacent_same_nonzero
        / adjacent_nonzero
        if adjacent_nonzero
        else None,
    }


def main() -> None:
    datasets = {
        "hotspots": json.loads(HOTSPOT.read_text(encoding="utf-8")),
        "controls": json.loads(CONTROL.read_text(encoding="utf-8")),
    }
    source_hashes = {
        "hotspot_json_sha256": hashlib.sha256(HOTSPOT.read_bytes()).hexdigest(),
        "control_json_sha256": hashlib.sha256(CONTROL.read_bytes()).hexdigest(),
    }
    site_rows: list[dict] = []
    month_rows: list[dict] = []
    group_summaries: dict = {}
    for group, data in datasets.items():
        for size in SIZES:
            rows = [row for row in data["results"] if row["window_size"] == size]
            by_site: dict[str, list[dict]] = defaultdict(list)
            by_month: dict[str, list[dict]] = defaultdict(list)
            for row in rows:
                by_site[row["site_id"]].append(row)
                by_month[row["month"]].append(row)
            site_stats = [
                summarize_site(values, group, size)
                for _, values in sorted(by_site.items())
            ]
            site_rows.extend(site_stats)
            usable = [row for row in rows if row["best_shift_corr"] is not None]
            moved = [row for row in usable if is_nonzero(row)]
            west = [row for row in moved if row["best_shift_dx"] == -1]
            adjacent_pairs = 0
            adjacent_nonzero_pairs = 0
            adjacent_same_nonzero_pairs = 0
            # Recompute adjacent-month continuity directly from the ordered raw rows.
            for site_id, values in by_site.items():
                values = sorted(values, key=lambda row: row["month"])
                for previous, current in zip(values, values[1:]):
                    py, pm = map(int, previous["month"].split("-"))
                    cy, cm = map(int, current["month"].split("-"))
                    if (py + (pm == 12), (pm % 12) + 1) != (cy, cm):
                        continue
                    if (
                        previous["best_shift_corr"] is None
                        or current["best_shift_corr"] is None
                    ):
                        continue
                    adjacent_pairs += 1
                    if is_nonzero(previous) and is_nonzero(current):
                        adjacent_nonzero_pairs += 1
                        if offset(previous) == offset(current):
                            adjacent_same_nonzero_pairs += 1
            for month, values in sorted(by_month.items()):
                valid = [row for row in values if row["best_shift_corr"] is not None]
                nonzero = [row for row in valid if is_nonzero(row)]
                west_month = [row for row in nonzero if row["best_shift_dx"] == -1]
                month_rows.append(
                    {
                        "group": group,
                        "month": month,
                        "window_size": size,
                        "sites_total": len(values),
                        "sites_usable": len(valid),
                        "nonzero_best_sites": len(nonzero),
                        "nonzero_share_of_usable": len(nonzero) / len(valid)
                        if valid
                        else None,
                        "dx_minus_one_sites": len(west_month),
                        "dx_minus_one_share_among_nonzero": len(west_month)
                        / len(nonzero)
                        if nonzero
                        else None,
                    }
                )
            group_summaries[f"{group}_{size}x{size}"] = {
                "site_month_rows": len(rows),
                "usable_site_months": len(usable),
                "nonzero_best_site_months": len(moved),
                "nonzero_best_share": len(moved) / len(usable) if usable else None,
                "zero_best_share": 1 - len(moved) / len(usable) if usable else None,
                "dx_minus_one_site_months": len(west),
                "dx_minus_one_share_among_nonzero": len(west) / len(moved)
                if moved
                else None,
                "adjacent_usable_month_pairs": adjacent_pairs,
                "adjacent_nonzero_month_pairs": adjacent_nonzero_pairs,
                "adjacent_same_nonzero_offset_pairs": adjacent_same_nonzero_pairs,
                "same_offset_share_of_adjacent_nonzero_pairs": adjacent_same_nonzero_pairs
                / adjacent_nonzero_pairs
                if adjacent_nonzero_pairs
                else None,
                "sites_with_any_nonzero_month": sum(
                    stat["nonzero_best_months"] > 0 for stat in site_stats
                ),
                "sites_with_majority_zero_best": sum(
                    (stat["zero_best_share"] or 0) > 0.5 for stat in site_stats
                ),
                "runner_up_margin_all": summarize_margins(usable),
                "runner_up_margin_nonzero_best": summarize_margins(moved),
                "runner_up_margin_zero_best": summarize_margins(
                    [row for row in usable if not is_nonzero(row)]
                ),
            }

    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "audit": "Temporal stability and site-level persistence of integer-pixel cross-correlation best offsets",
        "source_hashes": source_hashes,
        "window_sizes": list(SIZES),
        "definition": {
            "nonzero_offset": "best dy or dx differs from zero",
            "dx_minus_one": "best dx equals -1; array-column direction only, not a geographic longitude shift",
            "adjacent_same_nonzero_offset": "same exact (dy,dx) best offset in consecutive calendar months, where both months have usable correlations and both best offsets are nonzero",
            "selection_note": "The analysis inherits the selected hotspot and selected textured-land control populations. It does not create an independent or probability sample.",
        },
        "group_summaries": group_summaries,
        "site_summaries": site_rows,
        "monthly_summaries": month_rows,
        "interpretation": {
            "correlation_argmax_is_selection_biased": True,
            "monthly_best_offset_is_not_geolocation_validation": True,
            "no_correction_applied": True,
            "raw_inputs_modified": False,
            "production_outputs_modified": False,
            "platform_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
        },
    }
    with OUT_JSON.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    for path, rows in ((OUT_SITE_CSV, site_rows), (OUT_MONTH_CSV, month_rows)):
        with path.open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    lines = [
        "# NOAA-20 / Suomi-NPP spatial-offset temporal stability audit",
        "",
        "This follow-up measures whether the best integer offset persists at the same sites across adjacent months. It does not treat the best-of-nine correlation offset as a geolocation estimate; selecting the maximum among nine candidate offsets creates an upward-selection effect.",
        "",
        "| Group | Window | Usable | Nonzero best | Nonzero share | dx=-1 among nonzero | Adjacent nonzero pairs | Same exact offset in adjacent nonzero pairs |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key, value in group_summaries.items():
        group, size = key.rsplit("_", 1)
        share = value["dx_minus_one_share_among_nonzero"]
        same = value["same_offset_share_of_adjacent_nonzero_pairs"]
        lines.append(
            f"| {group} | {size} | {value['usable_site_months']} | {value['nonzero_best_site_months']} | {value['nonzero_best_share']:.1%} | {share:.1%} | {value['adjacent_nonzero_month_pairs']} | {same:.1%} |"
            if share is not None and same is not None
            else f"| {group} | {size} | {value['usable_site_months']} | {value['nonzero_best_site_months']} | {value['nonzero_best_share']:.1%} | n/a | {value['adjacent_nonzero_month_pairs']} | n/a |"
        )
    lines += [
        "",
        "## Site-level persistence at 7x7",
        "",
        "| Group | Site | Usable months | Zero-best share | Nonzero months | dx=-1 among nonzero | Modal offset share | Same offset in adjacent nonzero pairs |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in site_rows:
        if row["window_size"] != 7:
            continue
        west = row["dx_minus_one_share_among_nonzero"]
        same = row["same_offset_share_of_adjacent_nonzero_pairs"]
        lines.append(
            f"| {row['group']} | {row['site_id']} | {row['usable_months']} | {row['zero_best_share']:.1%} | {row['nonzero_best_months']} | {west:.1%} | {row['modal_offset_share_of_usable']:.1%} | {same:.1%} |"
            if west is not None and same is not None
            else f"| {row['group']} | {row['site_id']} | {row['usable_months']} | {row['zero_best_share']:.1%} | {row['nonzero_best_months']} | n/a | {row['modal_offset_share_of_usable']:.1%} | n/a |"
        )
    lines += [
        "",
        "## Best-versus-runner-up correlation margin",
        "",
        "The margin is the highest valid candidate correlation minus the second-highest among the tested nine offsets. It measures separation between the two best tested candidates, not statistical significance or geolocation accuracy.",
        "",
        "| Group | Window | Subset | n | Median margin | P10 | P25 | P75 | Share <0.01 | Share <0.05 |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key, value in group_summaries.items():
        group, size = key.rsplit("_", 1)
        for subset, margin_key in (
            ("all", "runner_up_margin_all"),
            ("nonzero", "runner_up_margin_nonzero_best"),
            ("zero", "runner_up_margin_zero_best"),
        ):
            margin = value[margin_key]
            if margin["count"]:
                lines.append(
                    f"| {group} | {size} | {subset} | {margin['count']} | {margin['median']:.5f} | {margin['p10']:.5f} | {margin['p25']:.5f} | {margin['p75']:.5f} | {margin['share_below_0_01']:.1%} | {margin['share_below_0_05']:.1%} |"
                )
            else:
                lines.append(
                    f"| {group} | {size} | {subset} | 0 | n/a | n/a | n/a | n/a | n/a | n/a |"
                )
    lines += [
        "",
        "## Interpretation",
        "",
        "A high nonzero-offset share alone is not evidence of a stable displacement. The relevant persistence check is whether the same nonzero offset recurs in adjacent months at the same site. The best-versus-runner-up margin is reported descriptively; a small margin indicates an ambiguous winner, but even a large margin does not establish significance because nine candidate offsets are searched and the correlation scores are dependent. Even a persistent correlation maximum is not geolocation validation because the best-of-nine selection, local texture, PSF, angular response, compositing, resampling and real temporal changes remain confounders. The control sites are selected textured-land sites, not a probability sample or independent geolocation reference. No correction, resampling, raw-input or production-output change was made; the platform gate remains open.",
        "",
        "## Reproduction",
        "",
        "- Script: scripts/audit_noaa20_spatial_offset_temporal_stability.py",
        "- JSON: noaa20_spatial_offset_temporal_stability.json",
        "- CSV: noaa20_spatial_offset_temporal_stability_by_site.csv and noaa20_spatial_offset_temporal_stability_by_month.csv",
        "",
    ]
    with OUT_MD.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines))
    print(
        json.dumps(
            {
                "status": "PASS",
                "site_rows": len(site_rows),
                "monthly_rows": len(month_rows),
                "summaries": group_summaries,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
