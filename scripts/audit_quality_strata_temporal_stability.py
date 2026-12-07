from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

try:
    from .safe_audit_outputs import ensure_outputs_absent
except ImportError:  # Direct execution: python scripts/<audit>.py
    from safe_audit_outputs import ensure_outputs_absent

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
SOURCE = CLOSURE / "snow_qa_num_platform_29_months.csv"


def audit(output_dir: Path | None = None) -> dict:
    output_dir = Path(output_dir) if output_dir is not None else CLOSURE
    ensure_outputs_absent(
        [
            output_dir / "quality_strata_temporal_stability.csv",
            output_dir / "quality_strata_national_monthly.csv",
            output_dir / "quality_strata_temporal_stability.json",
        ]
    )
    data = pd.read_csv(SOURCE)
    required = [
        "month",
        "adm1_pcode",
        "footprint_pixels",
        "snow_free_valid_radiance",
        "snow_free_qa0_valid_radiance",
        "snow_free_qa1_valid_radiance",
        "snow_free_qa2_valid_radiance",
        "snow_free_qa0_radiance_sum",
        "snow_free_qa1_radiance_sum",
        "snow_free_qa2_radiance_sum",
        "snow_free_radiance_sum_valid",
        "snow_covered_valid_radiance",
        "snow_covered_qa0_valid_radiance",
        "snow_covered_qa1_valid_radiance",
        "snow_covered_qa2_valid_radiance",
        "snow_covered_qa0_radiance_sum",
        "snow_covered_qa1_radiance_sum",
        "snow_covered_qa2_radiance_sum",
        "snow_covered_radiance_sum_valid",
        "platform_class0_suomi_npp",
        "platform_class1_noaa20",
        "platform_class2_noaa21",
        "platform_class3_noaa20_noaa21_combined",
        "platform_class255_fill",
        "platform_other_codes",
    ]
    missing = sorted(set(required) - set(data.columns))
    if missing:
        raise ValueError(f"Missing required source fields: {missing}")
    if (
        len(data) != 406
        or data.month.nunique() != 29
        or data.adm1_pcode.nunique() != 14
    ):
        raise ValueError(
            "Expected 406 governorate-month rows, 29 months, 14 governorates"
        )

    checks = 0
    failures: list[str] = []
    for layer in ("snow_free", "snow_covered"):
        valid = data[f"{layer}_valid_radiance"]
        qsum = sum(data[f"{layer}_qa{q}_valid_radiance"] for q in (0, 1, 2))
        checks += len(data)
        bad = qsum != valid
        failures.extend(
            f"{layer} QA valid-radiance partition: row {i}"
            for i in data.index[bad][:20]
        )
        for q in (0, 1, 2):
            checks += len(data)
            count = data[f"{layer}_qa{q}_valid_radiance"]
            if ((count < 0) | (count > valid)).any():
                failures.append(
                    f"{layer} QA{q}: count outside valid-radiance population"
                )
    platform_sum = data[
        [
            "platform_class0_suomi_npp",
            "platform_class1_noaa20",
            "platform_class2_noaa21",
            "platform_class3_noaa20_noaa21_combined",
            "platform_class255_fill",
            "platform_other_codes",
        ]
    ].sum(axis=1)
    checks += len(data)
    if not (platform_sum == data.footprint_pixels).all():
        failures.append("Platform classes do not partition footprint pixels")

    rows = []
    for layer in ("snow_free", "snow_covered"):
        for rec in data.to_dict("records"):
            valid = int(rec[f"{layer}_valid_radiance"])
            total_sum = float(rec[f"{layer}_radiance_sum_valid"])
            qa0_count = int(rec[f"{layer}_qa0_valid_radiance"])
            qa0_sum = float(rec[f"{layer}_qa0_radiance_sum"])
            qa1_count = int(rec[f"{layer}_qa1_valid_radiance"])
            qa2_count = int(rec[f"{layer}_qa2_valid_radiance"])
            all_mean = total_sum / valid if valid else None
            qa0_mean = qa0_sum / qa0_count if qa0_count else None
            rows.append(
                {
                    "month": rec["month"],
                    "adm1_pcode": rec["adm1_pcode"],
                    "layer": layer,
                    "valid_radiance_pixels": valid,
                    "qa0_pixels": qa0_count,
                    "qa1_pixels": qa1_count,
                    "qa2_pixels": qa2_count,
                    "qa0_share_of_valid_pct": qa0_count / valid * 100
                    if valid
                    else None,
                    "qa1_share_of_valid_pct": qa1_count / valid * 100
                    if valid
                    else None,
                    "qa2_share_of_valid_pct": qa2_count / valid * 100
                    if valid
                    else None,
                    "all_valid_mean_radiance": all_mean,
                    "qa0_only_mean_radiance": qa0_mean,
                    "qa0_only_vs_all_mean_difference_pct": (qa0_mean / all_mean - 1)
                    * 100
                    if qa0_mean is not None and all_mean
                    else None,
                    "platform_suomi_npp_share_pct": rec["platform_class0_suomi_npp"]
                    / rec["footprint_pixels"]
                    * 100
                    if rec["footprint_pixels"]
                    else None,
                    "platform_noaa20_pixels": rec["platform_class1_noaa20"],
                    "platform_noaa21_pixels": rec["platform_class2_noaa21"],
                    "platform_combined_pixels": rec[
                        "platform_class3_noaa20_noaa21_combined"
                    ],
                }
            )
    result = pd.DataFrame(rows)
    output = output_dir / "quality_strata_temporal_stability.csv"
    result.to_csv(output, index=False, encoding="utf-8-sig")

    national = []
    for (month, layer), group in result.groupby(["month", "layer"], sort=True):
        valid = int(group.valid_radiance_pixels.sum())
        q0 = int(group.qa0_pixels.sum())
        q1 = int(group.qa1_pixels.sum())
        q2 = int(group.qa2_pixels.sum())
        total_sum = float(
            data[data.month == month][f"{layer}_radiance_sum_valid"].sum()
        )
        q0_sum = float(data[data.month == month][f"{layer}_qa0_radiance_sum"].sum())
        all_mean = total_sum / valid if valid else None
        q0_mean = q0_sum / q0 if q0 else None
        national.append(
            {
                "month": month,
                "layer": layer,
                "valid_radiance_pixels": valid,
                "qa0_share_pct": q0 / valid * 100 if valid else None,
                "qa1_share_pct": q1 / valid * 100 if valid else None,
                "qa2_share_pct": q2 / valid * 100 if valid else None,
                "all_valid_mean_radiance": all_mean,
                "qa0_only_mean_radiance": q0_mean,
                "qa0_only_vs_all_mean_difference_pct": (q0_mean / all_mean - 1) * 100
                if q0_mean is not None and all_mean
                else None,
            }
        )
    national_df = pd.DataFrame(national)
    national_path = output_dir / "quality_strata_national_monthly.csv"
    national_df.to_csv(national_path, index=False, encoding="utf-8-sig")

    sf = national_df[national_df.layer == "snow_free"]
    sc = national_df[national_df.layer == "snow_covered"]
    sf_diff = sf.qa0_only_vs_all_mean_difference_pct.dropna()
    sf_q0 = sf.qa0_share_pct.dropna()
    sc_q0 = sc.qa0_share_pct.dropna()
    platform_totals = (
        data[
            [
                "platform_class0_suomi_npp",
                "platform_class1_noaa20",
                "platform_class2_noaa21",
                "platform_class3_noaa20_noaa21_combined",
                "platform_class255_fill",
                "platform_other_codes",
            ]
        ]
        .sum()
        .to_dict()
    )
    summary = {
        "audit": "quality_strata_temporal_stability",
        "source": str(SOURCE.relative_to(ROOT)),
        "rows": len(data),
        "months": int(data.month.nunique()),
        "governorates": int(data.adm1_pcode.nunique()),
        "structural_checks": checks,
        "structural_failures": len(failures),
        "failure_examples": failures[:30],
        "snow_free_national_qa0_share_min_median_max_pct": [
            float(sf_q0.min()),
            float(sf_q0.median()),
            float(sf_q0.max()),
        ],
        "snow_free_national_qa0_only_vs_all_mean_difference_min_median_max_pct": [
            float(sf_diff.min()),
            float(sf_diff.median()),
            float(sf_diff.max()),
        ],
        "snow_covered_national_qa0_share_min_median_max_pct": [
            float(sc_q0.min()),
            float(sc_q0.median()),
            float(sc_q0.max()),
        ],
        "snow_covered_national_qa0_months_below_1pct": int(
            (sc.qa0_share_pct < 1).sum()
        ),
        "platform_pixel_totals": {k: int(v) for k, v in platform_totals.items()},
        "platform_observation": "All footprint pixels are attributed to Suomi-NPP in this 29-month archive; no NOAA-20/21 classes occur. This is platform attribution, not cross-calibration validation.",
        "interpretation": "Snow_Free QA0 accounts for nearly all valid-radiance pixels in these source summaries, so its mean is close to the all-valid mean for this period. Snow_Covered QA0 is sparse in every month; the Snow_Covered QA0 mean is not a representative alternative estimate of snow-free radiance and is not a snow-area measurement. QA1 and QA2 are separate quality classes, not deterministic observation-count bins. This is a source-summary sensitivity audit, not atmospheric or causal validation.",
        "outputs": [
            str(output.relative_to(ROOT))
            if output.is_relative_to(ROOT)
            else str(output),
            str(national_path.relative_to(ROOT))
            if national_path.is_relative_to(ROOT)
            else str(national_path),
        ],
    }
    (output_dir / "quality_strata_temporal_stability.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    report = audit()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["structural_failures"]:
        raise SystemExit(1)
