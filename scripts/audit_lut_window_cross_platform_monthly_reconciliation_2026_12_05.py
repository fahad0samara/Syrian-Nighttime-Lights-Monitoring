from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/readiness/project_closure_2026_11"
OUT = BASE / "lut_window_cross_platform_monthly_reconciliation_2026_12_05_v2"
IMPACT = BASE / "lut_window_monthly_impact_2026_12_05_v3/lut_window_monthly_impact.json"
EXPOSURE = (
    BASE
    / "vnp46a3_lut_event_exposure_reconciliation_2026_12_05_v2/vnp46a3_lut_event_exposure_reconciliation.json"
)
NOAA20 = (
    BASE
    / "noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/noaa20_syria_monthly_subset_independent_audit.json"
)


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing evidence: {OUT}")
    impact = json.loads(IMPACT.read_text(encoding="utf-8-sig"))
    exposure = json.loads(EXPOSURE.read_text(encoding="utf-8-sig"))
    noaa20 = json.loads(NOAA20.read_text(encoding="utf-8-sig"))

    def layer(month: str, name: str) -> dict:
        return next(
            x
            for x in impact["monthly_layer_metrics"]
            if x["month"] == month and x["layer"] == name
        )

    def qa(month: str, name: str, flag: int) -> dict:
        return next(
            x
            for x in impact["qa_stratified_metrics"]
            if x["month"] == month and x["layer"] == name and x["qa"] == flag
        )

    def source(month: str) -> dict:
        rows = [x for x in impact["source_granules"] if x["month"] == month]
        if len(rows) != 2:
            raise AssertionError(
                f"Expected two Syria tiles for {month}, got {len(rows)}"
            )
        return {
            "tile_rows": rows,
            "a1_input_dates_per_tile": [x["inputpointer_a1_count"] for x in rows],
            "a2_input_dates_per_tile": [x["inputpointer_a2_count"] for x in rows],
            "a1_issue_window_dates_per_tile": [
                x["inputpointer_issue_871_a1_dates"] for x in rows
            ],
            "a2_issue_window_dates_per_tile": [
                x["inputpointer_issue_871_a2_dates"] for x in rows
            ],
        }

    months = ["2024-07", "2024-08", "2024-09", "2024-10", "2024-11"]
    rows = []
    for month in months:
        sf = layer(month, "snow_free")
        sf_qa0 = qa(month, "snow_free", 0)
        sc_qa2 = qa(month, "snow_covered", 2)
        paired = noaa20["by_month_pooled"][month]
        snow_pair = next(
            x for x in impact["paired_snow_regime_diagnostic"] if x["month"] == month
        )
        rows.append(
            {
                "month": month,
                "snpp_snow_free_mean": sf["mean"],
                "snpp_snow_free_p95": sf["p95"],
                "snpp_snow_free_positive_pixels": sf["positive_pixels"],
                "snpp_snow_free_mean_observation_count": sf["valid_num_mean"],
                "snpp_snow_free_qa0_pct_of_total": sf_qa0["valid_pct_total"],
                "snpp_snow_covered_qa2_gapfill_pct_of_total": sc_qa2["valid_pct_total"],
                "noaa20_paired_mean": paired["noaa20_mean"],
                "snpp_paired_mean": paired["snpp_mean"],
                "noaa20_minus_snpp_bias": paired["bias_noaa20_minus_snpp"],
                "paired_valid_pixels": paired["n"],
                "paired_pearson_r": paired["pearson_r"],
                "paired_mae": paired["mae"],
                "paired_snow_free_snow_covered_common_qa0_land_pixels": snow_pair[
                    "common_valid_qa0_land_pixels"
                ],
                **source(month),
            }
        )

    changes = [
        x
        for x in impact["temporal_change_summary"]
        if x["from_month"] in ["2024-07", "2024-08", "2024-09", "2024-10"]
    ]
    issue_windows = exposure["window_definitions"]
    report = {
        "audit": "LUT-window SNPP monthly impact and NOAA-20 paired cross-platform reconciliation",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_evidence": {
            "snpp_monthly_impact": str(IMPACT.relative_to(ROOT)),
            "snpp_inputpointer_event_exposure": str(EXPOSURE.relative_to(ROOT)),
            "noaa20_snpp_paired_pixel_audit": str(NOAA20.relative_to(ROOT)),
        },
        "scope": "Read-only reconciliation of existing 2024-07 through 2024-11 SNPP monthly layer/QA/observation-count metrics, daily InputPointer event exposure, and the existing paired NOAA-20/SNPP regional pixel comparison. No raw raster recalculation or production changes.",
        "event_windows": issue_windows,
        "monthly_reconciliation": rows,
        "temporal_changes": changes,
        "paired_cross_platform_pooled": {
            "all_valid": noaa20["pooled_all_valid_radiance"],
            "qa0": noaa20["pooled_qa0_radiance"],
            "scientific_gate": noaa20["scientific_gate"],
        },
        "event_exposure": exposure["aggregate_exposure"],
        "geolocation_exposure": exposure["geolocation_event_exposure"],
        "existing_snpp_monthly_impact_reconciliations_pass": impact[
            "all_reconciliations_pass"
        ],
        "key_findings": [
            "The July-to-August 2024 SNPP snow-free mean rose by 67.54%, p95 by 76.15%, positive-pixel count by 355.29%, and mean observation count by 70.52%. Snow-free QA0 coverage remained about 99.99%, so the change is not explained by a rise in poor-quality QA flags alone.",
            "The SNPP snow-covered composite was 99.24% QA2 gap-filled in August, 98.74% in September and 99.93% in October. It is not a suitable independent snow-observation series for these months.",
            "The paired QA0 snow-free versus snow-covered common land support was only 1 pixel in August, 954 in September and 72 in October. These counts are insufficient for a robust direct snow-regime comparison.",
            "The NOAA-20 minus SNPP paired monthly bias changed from -0.01488 in July to -0.23775 in August, then -0.16575 in September and -0.12441 in October. This is a material cross-platform divergence coincident with the LUT event window, not a causal estimate of LUT impact.",
            "The monthly VNP46A3 PGEVersion 2.0.5 is product-generation software provenance; it does not identify the L1B calibration LUT applied to every daily input. Direct L1B LUT provenance remains incomplete.",
            "The monthly InputPointer records overlap NASA's LUT issue windows and, separately, the geolocation-degradation window. The two event types must not be conflated.",
        ],
        "limitations": [
            "The paired NOAA-20/SNPP audit is a same-product-family consistency comparison, not independent validation.",
            "The monthly statistics are descriptive and do not control for every environmental, spectral-response, view-geometry or observation-count effect.",
            "No per-pixel L1B LUT version is available for all daily inputs; sampled L1B metadata cannot establish full monthly pixel impact.",
            "No platform correction factor or production indicator update is justified by this reconciliation.",
            "The Snow-Covered composite is predominantly QA2 gap-filled in the affected period; QA2 values must not be treated as direct observations.",
        ],
        "gate_disposition": "OPEN_LUT_REPROCESSING_AND_PIXEL_IMPACT_UNCONFIRMED",
        "cross_platform_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
        "release_status": "PARTIALLY_COMPLETE",
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
        "downloads": False,
        "license_terms_accepted": False,
    }
    OUT.mkdir(parents=True, exist_ok=False)
    (OUT / "lut_window_cross_platform_monthly_reconciliation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    with (OUT / "lut_window_cross_platform_monthly_reconciliation.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            flat = {k: v for k, v in row.items() if k != "tile_rows"}
            for k in [
                "a1_input_dates_per_tile",
                "a2_input_dates_per_tile",
                "a1_issue_window_dates_per_tile",
                "a2_issue_window_dates_per_tile",
            ]:
                flat[k] = "|".join(str(x) for x in row[k])
            writer.writerow(flat)
    lines = [
        "# LUT-window and cross-platform monthly reconciliation",
        "",
        f"Generated: {report['generated_utc']}",
        "",
        "- July to August 2024 SNPP snow-free mean: +67.54%; p95: +76.15%; positive pixels: +355.29%; mean observation count: +70.52%.",
        "- Snow-free QA0 coverage remained approximately 99.99%; poor-QA share alone does not explain the jump.",
        "- Snow-covered QA2 gap-filled share: 99.24% in August, 98.74% in September, 99.93% in October.",
        "- Common QA0 snow-free/snow-covered land pixels: 1 in August, 954 in September, 72 in October; insufficient for robust direct snow-regime comparison.",
        "- NOAA-20 minus SNPP monthly paired bias: July -0.01488, August -0.23775, September -0.16575, October -0.12441.",
        "- The divergence is temporally coincident with the LUT issue window but is not causal attribution. Monthly PGE 2.0.5 does not identify the L1B LUT applied to all daily inputs.",
        "",
        "Decision: keep LUT reprocessing/pixel-impact and cross-platform calibration gates open. No correction factor or production update is justified.",
        "",
        "No raw inputs, production outputs, downloads or license acceptance were involved.",
    ]
    (OUT / "lut_window_cross_platform_monthly_reconciliation.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "months": len(rows),
                "jul_aug_snow_free_mean_pct_change": changes[0][
                    "snow_free_mean_pct_change"
                ],
                "aug_snow_covered_qa2_pct": rows[1][
                    "snpp_snow_covered_qa2_gapfill_pct_of_total"
                ],
                "aug_common_snow_regime_pixels": rows[1][
                    "paired_snow_free_snow_covered_common_qa0_land_pixels"
                ],
                "aug_bias_noaa20_minus_snpp": rows[1]["noaa20_minus_snpp_bias"],
                "lut_gate": report["gate_disposition"],
                "cross_platform_gate": report["cross_platform_gate"],
                "output": str(OUT.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
