"""Recompute MAIAC AOD / VIIRS radiance associations with explicit sample coverage."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
SOURCE = CLOSURE / "mcd19a2_aod_viirs_radiance_snow_crosscheck_2023_01_2025_05.csv"
OUTPUT = CLOSURE / "aod_viirs_association_reanalysis_2026_12_06"
AOD_FIELDS = [
    "mean_aod047_strict",
    "mean_aod055_strict",
    "dust_model_share_of_strict_pct",
    "dust_model_best_records",
    "strict_clear_land_best_records",
]
RESPONSE_FIELDS = [
    "mean_radiance",
    "p95_radiance",
    "p99_radiance",
    "positive_radiance_count",
    "positive_radiance_share",
    "zero_radiance_pct",
    "q0_pct_valid_rad",
    "direct_snow_positive_fraction_of_valid",
    "gapfilled_snow_positive_fraction_of_valid",
    "mean_daily_direct_valid_share_of_polygon_pixels",
    "mean_daily_gapfilled_valid_share_of_polygon_pixels",
    "pip_lit_gt1_pct",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def two_way_residualized_rank_spearman(frame: pd.DataFrame, x: str, y: str) -> float:
    """Spearman correlation after alternating-projection removal of month and ADM1 effects."""
    sample = frame[[x, y, "month", "adm1_pcode"]].dropna().copy()
    if len(sample) < 4:
        return float("nan")
    residuals = []
    for field in (x, y):
        values = sample[field].rank(method="average").astype(float)
        values = values - values.mean()
        for _ in range(500):
            previous = values.copy()
            values = values - values.groupby(sample["month"]).transform("mean")
            values = values - values.groupby(sample["adm1_pcode"]).transform("mean")
            if float(np.max(np.abs(values.to_numpy() - previous.to_numpy()))) < 1e-11:
                break
        residuals.append(values)
    if residuals[0].nunique() < 2 or residuals[1].nunique() < 2:
        return float("nan")
    return float(spearmanr(residuals[0], residuals[1]).statistic)


def build_results(frame: pd.DataFrame) -> pd.DataFrame:
    expected_months = sorted(frame["month"].dropna().unique().tolist())
    rows = []
    for exposure in AOD_FIELDS:
        for outcome in RESPONSE_FIELDS:
            sample = frame[[exposure, outcome, "month", "adm1_pcode"]].dropna()
            months = sorted(sample["month"].unique().tolist())
            if (
                len(sample) >= 2
                and sample[exposure].nunique() > 1
                and sample[outcome].nunique() > 1
            ):
                pooled = float(spearmanr(sample[exposure], sample[outcome]).statistic)
            else:
                pooled = float("nan")
            residualized = two_way_residualized_rank_spearman(frame, exposure, outcome)
            rows.append(
                {
                    "aod_field": exposure,
                    "viirs_field": outcome,
                    "n_pairs": int(len(sample)),
                    "month_count": int(len(months)),
                    "first_month": months[0] if months else None,
                    "last_month": months[-1] if months else None,
                    "missing_month_count": int(len(set(expected_months) - set(months))),
                    "missing_months": ";".join(
                        sorted(set(expected_months) - set(months))
                    ),
                    "temporal_scope": "FULL_29_MONTHS"
                    if len(months) == len(expected_months)
                    else "RESTRICTED_TEMPORAL_COVERAGE",
                    "pooled_spearman": pooled,
                    "two_way_month_governorate_residualized_rank_spearman": residualized,
                }
            )
    return pd.DataFrame(rows)


def run() -> dict:
    if OUTPUT.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing evidence directory: {OUTPUT}"
        )
    source_hash = sha256(SOURCE)
    frame = pd.read_csv(SOURCE, dtype={"month": str, "adm1_pcode": str})
    if len(frame) != 406 or frame[["month", "adm1_pcode"]].duplicated().any():
        raise ValueError(
            "Source does not match the expected unique 406-row month/governorate grid"
        )
    results = build_results(frame)
    OUTPUT.mkdir(parents=False, exist_ok=False)
    csv_path = OUTPUT / "aod_viirs_association_reanalysis_2026_12_06.csv"
    json_path = OUTPUT / "aod_viirs_association_reanalysis_2026_12_06.json"
    md_path = OUTPUT / "aod_viirs_association_reanalysis_2026_12_06.md"
    results.to_csv(csv_path, index=False, float_format="%.12g")
    summary = {
        "audit": "MAIAC AOD and VIIRS radiance association reanalysis with temporal coverage controls",
        "date": "2026-12-06",
        "status": "PASS_DESCRIPTIVE_REANALYSIS_ONLY",
        "source": SOURCE.relative_to(ROOT).as_posix(),
        "source_sha256": source_hash,
        "source_rows": int(len(frame)),
        "unique_months": int(frame["month"].nunique()),
        "governorates": int(frame["adm1_pcode"].nunique()),
        "sample_design": "Four systematic MAIAC dates per month; monthly governorate aggregates, not daily observations.",
        "comparisons": int(len(results)),
        "full_period_comparisons": int(
            (results["temporal_scope"] == "FULL_29_MONTHS").sum()
        ),
        "restricted_period_comparisons": int(
            (results["temporal_scope"] != "FULL_29_MONTHS").sum()
        ),
        "restricted_outcome_coverage": {
            field: {
                "rows_present": int(frame[field].notna().sum()),
                "rows_missing": int(frame[field].isna().sum()),
                "months_present": sorted(
                    frame.loc[frame[field].notna(), "month"].unique().tolist()
                ),
            }
            for field in RESPONSE_FIELDS
            if frame[field].isna().any()
        },
        "interpretation_limits": [
            "MAIAC AOD and its aerosol model class are not mineral-dust ground truth.",
            "Four dates per month are a systematic sample, not a daily time series.",
            "Associations are ecological monthly governorate comparisons and do not establish causation.",
            "The two-way statistic is a correlation of rank residuals after additive month and governorate effects; it is descriptive, not a causal model.",
            "No nighttime VIIRS residual radiance validation or production correction is performed.",
        ],
        "source_modified": False,
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "external_data_downloaded": False,
        "license_terms_accepted": False,
        "outputs": {
            csv_path.name: {
                "sha256": sha256(csv_path),
                "size_bytes": csv_path.stat().st_size,
            },
        },
    }
    json_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# MAIAC AOD / VIIRS association reanalysis ? 6 December 2026",
        "",
        "This read-only reanalysis recomputes 60 exposure/outcome associations from the existing 406-row monthly governorate table.",
        "",
        "## Coverage rules",
        "",
        "Every result reports paired n, number of months, first/last month, missing months and whether coverage spans all 29 months. No restricted series is labelled full-period.",
        "",
        "The two-way statistic correlates rank residuals after removing additive month and governorate effects. It is descriptive, not causal.",
        "",
        "## Key findings",
        "",
    ]
    for exposure in ("mean_aod047_strict", "mean_aod055_strict"):
        for outcome in ("mean_radiance", "p95_radiance", "p99_radiance"):
            row = results[
                (results.aod_field == exposure) & (results.viirs_field == outcome)
            ].iloc[0]
            lines.append(
                f"- `{exposure}` vs `{outcome}`: n={int(row.n_pairs)}, months={int(row.month_count)}/29, pooled rho={row.pooled_spearman:.3f}, two-way residualized rho={row.two_way_month_governorate_residualized_rank_spearman:.3f}."
            )
    lines += [
        "",
        "## Critical restrictions",
        "",
        "- `positive_radiance_count` and `positive_radiance_share`: only 23 months (2023-07 through 2025-05).",
        "- `zero_radiance_pct`: only 22 months (2023-08 through 2025-05).",
        "- `q0_pct_valid_rad`: only 7 months (2023-01 through 2023-07).",
        "- `pip_lit_gt1_pct`: only 2 months (2025-04 and 2025-05).",
        "- AOD remains aerosol loading, not mineral-dust-specific; the dust-residual validation gate remains open.",
        "- This does not test nighttime VIIRS residuals and authorizes no production correction.",
        "",
        f"Source SHA-256: `{source_hash}`.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    summary["outputs"].update(
        {
            json_path.name: {
                "sha256": sha256(json_path),
                "size_bytes": json_path.stat().st_size,
            },
            md_path.name: {
                "sha256": sha256(md_path),
                "size_bytes": md_path.stat().st_size,
            },
        }
    )
    json_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
