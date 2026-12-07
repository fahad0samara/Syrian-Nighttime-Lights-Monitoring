from __future__ import annotations

import csv
import json
import math
import statistics
from pathlib import Path

from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"
MOD10CM = BASE / "mod10cm_snow_2023_01_2025_05_governorates.csv"
VNP46A3 = BASE / "snow_qa_num_platform_29_months.csv"
OUT_CSV = BASE / "mod10cm_vnp46a3_snow_crossproduct_2023_01_2025_05.csv"
OUT_JSON = BASE / "mod10cm_vnp46a3_snow_crossproduct_2023_01_2025_05_summary.json"


def read_csv(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def safe_float(value):
    if value in (None, ""):
        return None
    result = float(value)
    return result if math.isfinite(result) else None


def correlation(rows, x_key: str, y_key: str):
    pairs = [(safe_float(row.get(x_key)), safe_float(row.get(y_key))) for row in rows]
    pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
    if len(pairs) < 3:
        return {"n": len(pairs), "spearman_rho": None}
    xs, ys = zip(*pairs)
    if len(set(xs)) < 2 or len(set(ys)) < 2:
        return {"n": len(pairs), "spearman_rho": None}
    result = spearmanr(xs, ys)
    rho = float(result.statistic)
    return {"n": len(pairs), "spearman_rho": rho if math.isfinite(rho) else None}


def median_rho(results):
    values = [
        item["spearman_rho"] for item in results if item["spearman_rho"] is not None
    ]
    return statistics.median(values) if values else None


def main() -> None:
    if OUT_CSV.exists() or OUT_JSON.exists():
        raise SystemExit(
            "Refusing to overwrite existing cross-product comparison evidence."
        )

    mod_rows = read_csv(MOD10CM)
    vnp_rows = read_csv(VNP46A3)
    mod_map = {(row["month"], row["adm1_pcode"]): row for row in mod_rows}
    vnp_map = {
        (row["month"].replace("_", "-"), row["adm1_pcode"]): row for row in vnp_rows
    }
    keys = sorted(set(mod_map) & set(vnp_map))
    if len(keys) != 406 or len(mod_map) != 406 or len(vnp_map) != 406:
        raise RuntimeError(
            f"Expected 406 month/governorate pairs; MOD10CM={len(mod_map)}, VNP46A3={len(vnp_map)}, joined={len(keys)}."
        )

    joined = []
    for month, pcode in keys:
        mod = mod_map[(month, pcode)]
        vnp = vnp_map[(month, pcode)]
        footprint = int(vnp["footprint_pixels"])
        qa0 = int(vnp["snow_covered_qa0_valid_radiance"])
        qa1 = int(vnp["snow_covered_qa1_valid_radiance"])
        qa2 = int(vnp["snow_covered_qa2_valid_radiance"])
        free_qa0 = int(vnp["snow_free_qa0_valid_radiance"])
        row = {
            "month": month,
            "adm1_pcode": pcode,
            "governorate_en": mod["governorate_en"],
            "mod10cm_area_weighted_mean_snow_cover_pct_qa0": mod[
                "area_weighted_mean_snow_cover_pct_qa0"
            ],
            "mod10cm_snow_cell_share_qa0_pct": mod["snow_cell_share_qa0_pct"],
            "mod10cm_qa0_coverage_pct": mod["qa0_coverage_pct"],
            "vnp46a3_footprint_pixels": footprint,
            "vnp46a3_snow_covered_qa0_valid_radiance": qa0,
            "vnp46a3_snow_covered_qa1_valid_radiance": qa1,
            "vnp46a3_snow_covered_qa2_gapfilled_radiance": qa2,
            "vnp46a3_snow_free_qa0_valid_radiance": free_qa0,
            "vnp46a3_snow_covered_qa0_rate_pct": 100 * qa0 / footprint
            if footprint
            else None,
            "vnp46a3_snow_covered_qa01_rate_pct": 100 * (qa0 + qa1) / footprint
            if footprint
            else None,
            "vnp46a3_snow_covered_qa2_gapfill_rate_pct": 100 * qa2 / footprint
            if footprint
            else None,
            "vnp46a3_snow_free_qa0_rate_pct": 100 * free_qa0 / footprint
            if footprint
            else None,
        }
        joined.append(row)

    with OUT_CSV.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(joined[0]))
        writer.writeheader()
        writer.writerows(joined)

    pooled_snow_mean_vs_covered_qa0 = correlation(
        joined,
        "mod10cm_area_weighted_mean_snow_cover_pct_qa0",
        "vnp46a3_snow_covered_qa0_rate_pct",
    )
    pooled_snow_share_vs_covered_qa0 = correlation(
        joined,
        "mod10cm_snow_cell_share_qa0_pct",
        "vnp46a3_snow_covered_qa0_rate_pct",
    )
    pooled_snow_mean_vs_free_qa0 = correlation(
        joined,
        "mod10cm_area_weighted_mean_snow_cover_pct_qa0",
        "vnp46a3_snow_free_qa0_rate_pct",
    )
    pooled_snow_mean_vs_gapfilled_qa2 = correlation(
        joined,
        "mod10cm_area_weighted_mean_snow_cover_pct_qa0",
        "vnp46a3_snow_covered_qa2_gapfill_rate_pct",
    )

    by_gov = []
    for pcode in sorted({row["adm1_pcode"] for row in joined}):
        rows = [row for row in joined if row["adm1_pcode"] == pcode]
        by_gov.append(
            {
                "adm1_pcode": pcode,
                "governorate_en": rows[0]["governorate_en"],
                **correlation(
                    rows,
                    "mod10cm_area_weighted_mean_snow_cover_pct_qa0",
                    "vnp46a3_snow_covered_qa0_rate_pct",
                ),
            }
        )
    by_month = []
    for month in sorted({row["month"] for row in joined}):
        rows = [row for row in joined if row["month"] == month]
        by_month.append(
            {
                "month": month,
                **correlation(
                    rows,
                    "mod10cm_area_weighted_mean_snow_cover_pct_qa0",
                    "vnp46a3_snow_covered_qa0_rate_pct",
                ),
            }
        )

    summary = {
        "comparison": "MOD10CM monthly snow-cover percentage versus VNP46A3 Snow_Covered direct QA0 radiance availability",
        "period": ["2023-01", "2025-05"],
        "governorates": 14,
        "months": 29,
        "joined_rows": len(joined),
        "primary_pair": {
            "x": "MOD10CM area_weighted_mean_snow_cover_pct_qa0",
            "y": "VNP46A3 Snow_Covered QA0 valid-radiance rate (% of governorate footprint)",
            "pooled_spearman": pooled_snow_mean_vs_covered_qa0,
        },
        "secondary_checks": {
            "mod10cm_snow_cell_share_vs_vnp_snow_covered_qa0": pooled_snow_share_vs_covered_qa0,
            "mod10cm_snow_mean_vs_vnp_snow_free_qa0_control": pooled_snow_mean_vs_free_qa0,
            "mod10cm_snow_mean_vs_vnp_snow_covered_qa2_gapfilled": pooled_snow_mean_vs_gapfilled_qa2,
        },
        "within_governorate_spearman": by_gov,
        "within_governorate_median_rho": median_rho(by_gov),
        "within_governorate_positive_count": sum(
            item["spearman_rho"] is not None and item["spearman_rho"] > 0
            for item in by_gov
        ),
        "within_governorate_negative_count": sum(
            item["spearman_rho"] is not None and item["spearman_rho"] < 0
            for item in by_gov
        ),
        "within_month_spearman": by_month,
        "within_month_median_rho": median_rho(by_month),
        "limitations": [
            "This is an exploratory cross-product consistency screen, not validation or causal attribution.",
            "MOD10CM is MODIS/Terra monthly snow cover at approximately 5 km; VNP46A3 is VIIRS monthly radiance at approximately 500 m.",
            "Only VNP46A3 Snow_Covered QA0 valid-radiance records are used in the primary comparison; QA2 is gap-filled and excluded from direct-observation interpretation.",
            "VNP46A3 QA1 is reported in the joined file but excluded from the primary comparison because Collection 2.0 defines QA1 as Poor quality. QA1/Num>3 combinations are descriptive cross-tab values, not conflicts; Num is a separate observation-count field.",
            "QA0 radiance availability is not a snow-area measurement; it is a proxy for best-quality Snow_Covered composite availability.",
            "MOD10CM itself has ScienceQualityFlag=Not Investigated; its AutomaticQualityFlag is Passed. Preserve both flags.",
            "No production radiance correction or snow mask was applied.",
        ],
        "outputs": [
            str(OUT_CSV.relative_to(ROOT)),
            str(OUT_JSON.relative_to(ROOT)),
        ],
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "joined_rows": len(joined),
                "pooled_spearman": pooled_snow_mean_vs_covered_qa0,
                "within_governorate_median_rho": summary[
                    "within_governorate_median_rho"
                ],
                "within_month_median_rho": summary["within_month_median_rho"],
                "outputs": summary["outputs"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
