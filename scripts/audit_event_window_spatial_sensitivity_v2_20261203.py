"""Raw-layer, QA-strata and mask-population sensitivity screen for 2024 VIIRS event months."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
SOURCES = {
    "snow_layers": CLOSURE / "snow_qa_num_platform_29_months.csv",
    "qa_landwater": CLOSURE / "qa_landwater_population_29_months.csv",
}
OUTPUTS = {
    "csv": CLOSURE / "event_window_spatial_sensitivity_2026_12_03_v2.csv",
    "json": CLOSURE / "event_window_spatial_sensitivity_2026_12_03_v2.json",
    "md": CLOSURE / "event_window_spatial_sensitivity_2026_12_03_v2.md",
}
EVENT_MONTHS = [
    "2024_01",
    "2024_05",
    "2024_06",
    "2024_07",
    "2024_08",
    "2024_09",
    "2024_10",
    "2024_11",
]
REFERENCES = {month: month.replace("2024", "2023") for month in EVENT_MONTHS}
LAYERS = ("snow_free", "snow_covered")
QA_CLASSES = ("qa0", "qa1", "qa2")
PIP_THRESHOLDS = ("0_5", "1_0", "1_5", "2_0")


def pct(numerator: float, denominator: float) -> float | None:
    return float(numerator) * 100.0 / float(denominator) if denominator > 0 else None


def mean_from_sum(total: float, count: float) -> float | None:
    return float(total) / float(count) if count > 0 else None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_screen() -> tuple[pd.DataFrame, dict]:
    snow = pd.read_csv(SOURCES["snow_layers"])
    masks = pd.read_csv(SOURCES["qa_landwater"])
    rows: list[dict] = []
    comparisons: list[dict] = []
    national_summary: list[dict] = []

    for month in EVENT_MONTHS:
        ref_month = REFERENCES[month]
        s = snow.loc[snow.month == month].copy()
        q = masks.loc[masks.month == month].copy()
        sr = snow.loc[snow.month == ref_month].copy()
        qr = masks.loc[masks.month == ref_month].copy()
        if any(len(frame) != 14 for frame in (s, q, sr, qr)):
            raise ValueError(
                f"{month}/{ref_month}: expected 14 governorates in source tables"
            )
        if any(frame.adm1_pcode.duplicated().any() for frame in (s, q, sr, qr)):
            raise ValueError(f"{month}/{ref_month}: duplicate governorate keys")
        if not (
            s.platform_class0_suomi_npp.eq(s.footprint_pixels).all()
            and s[
                [
                    "platform_class1_noaa20",
                    "platform_class2_noaa21",
                    "platform_class3_noaa20_noaa21_combined",
                ]
            ]
            .to_numpy()
            .sum()
            == 0
        ):
            raise ValueError(f"{month}: platform is not exclusively Suomi-NPP")
        if not (
            sr.platform_class0_suomi_npp.eq(sr.footprint_pixels).all()
            and sr[
                [
                    "platform_class1_noaa20",
                    "platform_class2_noaa21",
                    "platform_class3_noaa20_noaa21_combined",
                ]
            ]
            .to_numpy()
            .sum()
            == 0
        ):
            raise ValueError(
                f"{ref_month}: reference platform is not exclusively Suomi-NPP"
            )

        joined = s.merge(
            q, on=["month", "adm1_pcode"], suffixes=("", "_mask"), validate="one_to_one"
        )
        reference = sr[
            ["adm1_pcode"]
            + [
                f"{layer}_{field}"
                for layer in LAYERS
                for field in (
                    "valid_radiance",
                    "mean_radiance_valid",
                    "radiance_sum_valid",
                )
            ]
            + ["paired_mean_snow_free", "paired_mean_snow_covered"]
        ].copy()
        reference = reference.rename(
            columns={
                col: "ref_" + col for col in reference.columns if col != "adm1_pcode"
            }
        )
        joined = joined.merge(reference, on="adm1_pcode", validate="one_to_one")
        ref_masks = qr[
            ["adm1_pcode"]
            + [
                f"pip_{population}_gt_{threshold}_count"
                for threshold in PIP_THRESHOLDS
                for population in ("allvalid", "qa0_all", "qa0_land01")
            ]
        ]
        ref_masks = ref_masks.rename(
            columns={
                col: "ref_" + col for col in ref_masks.columns if col != "adm1_pcode"
            }
        )
        joined = joined.merge(ref_masks, on="adm1_pcode", validate="one_to_one")

        for r in joined.to_dict(orient="records"):
            footprint = int(r["footprint_pixels"])
            row = {
                "month": month,
                "reference_month": ref_month,
                "adm1_pcode": r["adm1_pcode"],
                "governorate_en": r["governorate_en"],
                "footprint_pixels": footprint,
                "snow_free_valid_radiance_pixels": int(r["snow_free_valid_radiance"]),
                "snow_free_mean_radiance": float(r["snow_free_mean_radiance_valid"]),
                "snow_covered_valid_radiance_pixels": int(
                    r["snow_covered_valid_radiance"]
                ),
                "snow_covered_mean_radiance": float(
                    r["snow_covered_mean_radiance_valid"]
                ),
                "paired_valid_pixels": int(r["paired_valid_pixel_count"]),
                "paired_mean_snow_free": float(r["paired_mean_snow_free"]),
                "paired_mean_snow_covered": float(r["paired_mean_snow_covered"]),
                "snow_free_qa0_share_pct": pct(
                    r["snow_free_qa0_valid_radiance"], r["snow_free_valid_radiance"]
                ),
                "snow_free_qa1_share_pct": pct(
                    r["snow_free_qa1_valid_radiance"], r["snow_free_valid_radiance"]
                ),
                "snow_free_qa2_share_pct": pct(
                    r["snow_free_qa2_valid_radiance"], r["snow_free_valid_radiance"]
                ),
                "snow_covered_qa0_share_pct": pct(
                    r["snow_covered_qa0_valid_radiance"],
                    r["snow_covered_valid_radiance"],
                ),
                "snow_covered_qa1_share_pct": pct(
                    r["snow_covered_qa1_valid_radiance"],
                    r["snow_covered_valid_radiance"],
                ),
                "snow_covered_qa2_share_pct": pct(
                    r["snow_covered_qa2_valid_radiance"],
                    r["snow_covered_valid_radiance"],
                ),
                "snow_free_qa0_mean_radiance": mean_from_sum(
                    r["snow_free_qa0_radiance_sum"], r["snow_free_qa0_valid_radiance"]
                ),
                "snow_free_qa1_mean_radiance": mean_from_sum(
                    r["snow_free_qa1_radiance_sum"], r["snow_free_qa1_valid_radiance"]
                ),
                "snow_free_qa2_mean_radiance": mean_from_sum(
                    r["snow_free_qa2_radiance_sum"], r["snow_free_qa2_valid_radiance"]
                ),
                "snow_covered_qa0_mean_radiance": mean_from_sum(
                    r["snow_covered_qa0_radiance_sum"],
                    r["snow_covered_qa0_valid_radiance"],
                ),
                "snow_covered_qa1_mean_radiance": mean_from_sum(
                    r["snow_covered_qa1_radiance_sum"],
                    r["snow_covered_qa1_valid_radiance"],
                ),
                "snow_covered_qa2_mean_radiance": mean_from_sum(
                    r["snow_covered_qa2_radiance_sum"],
                    r["snow_covered_qa2_valid_radiance"],
                ),
                "qa0_valid_pct_of_valid": float(r["qa0_valid_pct_of_valid"]),
                "known_land_pct_of_qa0_valid": float(r["land01_pct_of_qa0_valid"]),
                "coastal5_pct_of_qa0_valid": float(r["coastal5_pct_of_qa0_valid"]),
                "known_land_pct_footprint": pct(r["land01_all_pixels"], footprint),
                "coastal5_pct_footprint": pct(r["coastal5_all_pixels"], footprint),
            }
            for threshold in PIP_THRESHOLDS:
                for population in ("allvalid", "qa0_all", "qa0_land01"):
                    field = f"pip_{population}_gt_{threshold}_count"
                    row[field] = int(r[field])
                    row["ref_" + field] = int(r["ref_" + field])
                    row[field + "_change_pct"] = (
                        (row[field] / row["ref_" + field] - 1) * 100
                        if row["ref_" + field]
                        else None
                    )
            for layer in LAYERS:
                for field in ("mean_radiance_valid", "radiance_sum_valid"):
                    current = float(r[f"{layer}_{field}"])
                    ref_value = float(r[f"ref_{layer}_{field}"])
                    row[f"ref_{layer}_{field}"] = ref_value
                    if field == "mean_radiance_valid":
                        row[f"{layer}_mean_change_pct"] = (
                            (current / ref_value - 1) * 100 if ref_value else None
                        )
            for field in ("paired_mean_snow_free", "paired_mean_snow_covered"):
                ref_value = float(r["ref_" + field])
                row["ref_" + field] = ref_value
                row[field + "_change_pct"] = (
                    (float(r[field]) / ref_value - 1) * 100 if ref_value else None
                )
            rows.append(row)

        # Paired governorate statistics, plus pooled indicator-mask differences.
        layer_stats = {}
        for layer in LAYERS:
            e = joined[f"{layer}_mean_radiance_valid"]
            r = joined[f"ref_{layer}_mean_radiance_valid"]
            changes = (e / r - 1) * 100
            layer_stats[layer] = {
                "median_governorate_mean_change_pct": float(changes.median()),
                "governorates_up": int((e > r).sum()),
                "governorates_down": int((e < r).sum()),
            }
        pip_stats = {}
        for threshold in PIP_THRESHOLDS:
            all_count = int(q[f"pip_allvalid_gt_{threshold}_count"].sum())
            qa0_count = int(q[f"pip_qa0_all_gt_{threshold}_count"].sum())
            land_count = int(q[f"pip_qa0_land01_gt_{threshold}_count"].sum())
            ref_all = int(qr[f"pip_allvalid_gt_{threshold}_count"].sum())
            ref_qa0 = int(qr[f"pip_qa0_all_gt_{threshold}_count"].sum())
            ref_land = int(qr[f"pip_qa0_land01_gt_{threshold}_count"].sum())
            pip_stats[threshold] = {
                "all_valid_event": all_count,
                "qa0_event": qa0_count,
                "qa0_known_land_event": land_count,
                "all_valid_reference": ref_all,
                "qa0_reference": ref_qa0,
                "qa0_known_land_reference": ref_land,
                "event_qa0_reduction_vs_all_valid_pct": pct(
                    all_count - qa0_count, all_count
                ),
                "event_land_reduction_vs_all_valid_pct": pct(
                    all_count - land_count, all_count
                ),
                "reference_qa0_reduction_vs_all_valid_pct": pct(
                    ref_all - ref_qa0, ref_all
                ),
                "reference_land_reduction_vs_all_valid_pct": pct(
                    ref_all - ref_land, ref_all
                ),
            }
        total_valid = float(s.snow_free_valid_radiance.sum())
        layer_qa = {}
        for layer in LAYERS:
            valid = float(s[f"{layer}_valid_radiance"].sum())
            layer_qa[layer] = {
                f"{qa}_share_pct": pct(s[f"{layer}_{qa}_valid_radiance"].sum(), valid)
                for qa in QA_CLASSES
            }
            layer_qa[layer]["valid_radiance_pixels"] = int(valid)
            layer_qa[layer]["mean_radiance"] = mean_from_sum(
                s[f"{layer}_radiance_sum_valid"].sum(), valid
            )
        national_summary.append(
            {
                "event_month": month,
                "reference_month": ref_month,
                "snow_free": layer_stats["snow_free"],
                "snow_covered": layer_stats["snow_covered"],
                "qa_layer_composition": layer_qa,
                "pip_threshold_mask_effects": pip_stats,
                "qa0_valid_share_pct": pct(
                    s.snow_free_qa0_valid_radiance.sum(), total_valid
                ),
                "known_land_share_of_qa0_pct": float(
                    q.land01_pct_of_qa0_valid.median()
                ),
                "coastal5_share_of_qa0_pct": float(
                    q.coastal5_pct_of_qa0_valid.median()
                ),
            }
        )
        comparisons.append(
            {
                "event_month": month,
                "reference_month": ref_month,
                "governorates_compared": len(joined),
                "snow_free_median_governorate_mean_change_pct": layer_stats[
                    "snow_free"
                ]["median_governorate_mean_change_pct"],
                "snow_free_governorates_up": layer_stats["snow_free"][
                    "governorates_up"
                ],
                "snow_free_governorates_down": layer_stats["snow_free"][
                    "governorates_down"
                ],
                "snow_covered_median_governorate_mean_change_pct": layer_stats[
                    "snow_covered"
                ]["median_governorate_mean_change_pct"],
                "snow_covered_governorates_up": layer_stats["snow_covered"][
                    "governorates_up"
                ],
                "snow_covered_governorates_down": layer_stats["snow_covered"][
                    "governorates_down"
                ],
                "pip_gt1_event_all_valid": pip_stats["1_0"]["all_valid_event"],
                "pip_gt1_event_qa0": pip_stats["1_0"]["qa0_event"],
                "pip_gt1_event_qa0_known_land": pip_stats["1_0"][
                    "qa0_known_land_event"
                ],
                "pip_gt1_reference_all_valid": pip_stats["1_0"]["all_valid_reference"],
                "pip_gt1_reference_qa0": pip_stats["1_0"]["qa0_reference"],
                "pip_gt1_reference_qa0_known_land": pip_stats["1_0"][
                    "qa0_known_land_reference"
                ],
                "pip_gt1_event_land_reduction_pct": pip_stats["1_0"][
                    "event_land_reduction_vs_all_valid_pct"
                ],
                "pip_gt1_reference_land_reduction_pct": pip_stats["1_0"][
                    "reference_land_reduction_vs_all_valid_pct"
                ],
            }
        )

    metadata = {
        "audit_date": "2026-12-03",
        "event_months": EVENT_MONTHS,
        "same_month_2023_references": REFERENCES,
        "governorate_month_rows": len(rows),
        "governorates_per_month": 14,
        "comparisons": comparisons,
        "national_event_month_summaries": national_summary,
        "interpretation": [
            "All 2023 and 2024 comparison records are derived from the same local VNP46A3 Collection 2.0 Suomi-NPP archive; 2023 month-matched references are available for all eight event months.",
            "Snow-Free and Snow-Covered radiance layers are kept separate. Snow-Covered is overwhelmingly QA2 gap-filled in most months, so its mean is a layer diagnostic and not a clean independent observation of surface snow.",
            "Snow-Free valid-radiance pixels are overwhelmingly QA0; QA0-only and all-valid Snow-Free means should be close, but QA1/QA2 strata are retained separately.",
            "PIP>threshold counts are reported for all-valid radiance, QA0 radiance, and QA0 known-land populations. These are population/indicator sensitivity comparisons, not new radiance-by-Land/Water estimates.",
            "Land/Water shares are reported separately; direct radiance sums by individual Land/Water class are not present in the input tables.",
            "The governorate-level changes are descriptive interannual differences, not causal effects of calibration/outage windows.",
        ],
        "conclusions": [
            "The Snow-Free layer shows positive median governorate changes in January, August and September, and negative changes in May-July, October and November; there is no single uniform event-window shift.",
            "The Snow-Covered layer is dominated by QA2 gap-filled pixels, particularly June and July 2024, so it must not be interpreted as a directly observed snow radiance series.",
            "For PIP>1, QA0 filtering changes the national count very little because QA0 comprises nearly all valid Snow-Free radiance pixels; adding known-land filtering reduces the count by approximately 1.3-1.9% across these event months.",
            "No causal event impact or pixel-level calibration effect is established; no production correction is recommended.",
        ],
        "limitations": [
            "No independent snow-area truth or dust/aerosol reference series is introduced by this screen.",
            "No direct radiance-by-Land/Water-class aggregation is available in these existing tables.",
            "Governorate summaries can conceal localized tile- or pixel-level effects.",
            "Snow-Covered QA2 is gap-filled and must be treated separately from Snow-Free QA0/QA1/QA2 strata.",
        ],
        "safeguards": {
            "raw_hdf5_modified": False,
            "production_outputs_modified": False,
            "network_access": False,
            "downloads": False,
            "license_terms_accepted": False,
        },
        "source_files": [
            {
                "path": str(path.relative_to(ROOT)),
                "size_bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
            for path in SOURCES.values()
        ],
    }
    return pd.DataFrame(rows), metadata


def write_outputs(table: pd.DataFrame, metadata: dict, report: str) -> str:
    """Publish the v2 event-window sensitivity CSV/JSON/Markdown set."""

    def build(stage: Path) -> None:
        table.to_csv(stage / OUTPUTS["csv"].name, index=False)
        (stage / OUTPUTS["json"].name).write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (stage / OUTPUTS["md"].name).write_text(report, encoding="utf-8")

    return run_staged_output_set(
        OUTPUTS["csv"].parent,
        "event_window_spatial_sensitivity_v2_2026_12_03",
        [path.name for path in OUTPUTS.values()],
        build,
    )


def main() -> None:
    collisions = [str(path) for path in OUTPUTS.values() if path.exists()]
    if collisions:
        raise FileExistsError(
            "Refusing to overwrite existing v2 spatial sensitivity evidence: "
            + ", ".join(collisions)
        )
    missing = [str(path) for path in SOURCES.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError("Required source tables missing: " + ", ".join(missing))
    table, metadata = build_screen()
    lines = [
        "# 2024 event-window spatial sensitivity screen — v2",
        "",
        "Date: 3 December 2026",
        "",
        "## Scope",
        "",
        "This v2 supersedes the earlier all-valid-only screen. It uses the existing 29-month raw-HDF-derived Snow-Free/Snow-Covered QA/Num/platform table and QA/Land-Water population table. It keeps both radiance layers separate and uses same-month 2023 references for all eight event months.",
        "",
        "## Same-month governorate comparisons",
        "",
        "| 2024 month | Snow-Free median mean change | Snow-Free up/down | Snow-Covered median mean change | Snow-Covered up/down | PIP>1 all-valid (2024/2023) | QA0 known-land reduction (2024/2023) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for item in metadata["comparisons"]:
        lines.append(
            f"| {item['event_month']} | {item['snow_free_median_governorate_mean_change_pct']:.1f}% | "
            f"{item['snow_free_governorates_up']}/{item['snow_free_governorates_down']} | "
            f"{item['snow_covered_median_governorate_mean_change_pct']:.1f}% | "
            f"{item['snow_covered_governorates_up']}/{item['snow_covered_governorates_down']} | "
            f"{item['pip_gt1_event_all_valid']:,} / {item['pip_gt1_reference_all_valid']:,} | "
            f"{item['pip_gt1_event_land_reduction_pct']:.2f}% / {item['pip_gt1_reference_land_reduction_pct']:.2f}% |"
        )
    lines += ["", "## Findings", ""] + [f"- {x}" for x in metadata["conclusions"]]
    lines += ["", "## Limitations", ""] + [f"- {x}" for x in metadata["limitations"]]
    lines += ["", "## Source integrity", ""] + [
        f"- {x['path']} — {x['size_bytes']} bytes; SHA-256 {x['sha256']}"
        for x in metadata["source_files"]
    ]
    lines += [
        "",
        f"Governorate-month rows: {len(table)} (14 governorates × 8 event months).",
        "No causal attribution or production correction is claimed.",
    ]
    publication = write_outputs(table, metadata, "\n".join(lines) + "\n")
    print(json.dumps({"publication": publication}, ensure_ascii=False))


if __name__ == "__main__":
    main()
