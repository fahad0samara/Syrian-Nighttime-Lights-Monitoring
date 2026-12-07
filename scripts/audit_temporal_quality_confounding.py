from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

try:
    from .safe_audit_outputs import ensure_outputs_absent
except ImportError:  # Direct execution: python scripts/<audit>.py
    from safe_audit_outputs import ensure_outputs_absent

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data/processed/release_candidate_2026_11"
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"


def _spearman(frame: pd.DataFrame, x: str, y: str) -> dict:
    paired = frame[[x, y]].replace([float("inf"), float("-inf")], pd.NA).dropna()
    if len(paired) < 3:
        return {"n": int(len(paired)), "rho": None}
    return {
        "n": int(len(paired)),
        "rho": float(paired[x].corr(paired[y], method="spearman")),
    }


def write_outputs(
    output_dir: Path,
    national: pd.DataFrame,
    governorates: pd.DataFrame,
    summary: dict,
) -> str:
    """Publish national CSV, governorate CSV and JSON as one recoverable set."""

    def build(stage: Path) -> None:
        national.to_csv(
            stage / "temporal_quality_national_comparison.csv",
            index=False,
            encoding="utf-8-sig",
        )
        governorates.to_csv(
            stage / "temporal_quality_governorate_comparison.csv",
            index=False,
            encoding="utf-8-sig",
        )
        (stage / "temporal_quality_confounding.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    return run_staged_output_set(
        output_dir,
        "temporal_quality_confounding_2026_12_04",
        [
            "temporal_quality_national_comparison.csv",
            "temporal_quality_governorate_comparison.csv",
            "temporal_quality_confounding.json",
        ],
        build,
    )


def audit(output_dir: Path | None = None) -> dict:
    output_dir = Path(output_dir) if output_dir is not None else CLOSURE
    ensure_outputs_absent(
        [
            output_dir / "temporal_quality_national_comparison.csv",
            output_dir / "temporal_quality_governorate_comparison.csv",
            output_dir / "temporal_quality_confounding.json",
        ]
    )
    national = pd.read_csv(PROCESSED / "national_temporal_diagnostics_29_months.csv")
    qnat = pd.read_csv(CLOSURE / "quality_strata_national_monthly.csv")
    qnat = qnat[qnat.layer == "snow_free"].copy()
    national = national.merge(
        qnat[
            [
                "month",
                "qa0_share_pct",
                "qa1_share_pct",
                "qa2_share_pct",
                "all_valid_mean_radiance",
                "qa0_only_mean_radiance",
            ]
        ],
        on="month",
        validate="one_to_one",
    )
    national = national.sort_values("month").reset_index(drop=True)
    for col in [
        "mean_radiance",
        "p95_radiance",
        "valid_coverage_pct",
        "pip_lit_gt1_pct",
        "pip_lit_gt1_pct",
        "qa0_share_pct",
        "qa1_share_pct",
        "qa2_share_pct",
    ]:
        national[col + "_mom_delta"] = national[col].diff()
    national["mean_radiance_mom_pct_recalc"] = national.mean_radiance.pct_change() * 100
    national["p95_radiance_mom_pct_recalc"] = national.p95_radiance.pct_change() * 100
    nat_path = output_dir / "temporal_quality_national_comparison.csv"

    gm = pd.read_csv(PROCESSED / "governorate_metrics_harmonized.csv")
    gq = pd.read_csv(CLOSURE / "quality_strata_temporal_stability.csv")
    gq = gq[gq.layer == "snow_free"].copy()
    gm = gm.merge(
        gq[
            [
                "month",
                "adm1_pcode",
                "qa0_share_of_valid_pct",
                "qa1_share_of_valid_pct",
                "qa2_share_of_valid_pct",
                "all_valid_mean_radiance",
                "qa0_only_mean_radiance",
            ]
        ],
        on=["month", "adm1_pcode"],
        validate="one_to_one",
    )
    gm["month_sort"] = pd.to_datetime(
        gm.month.str.replace("_", "-", regex=False) + "-01"
    )
    gm = gm.sort_values(["adm1_pcode", "month_sort"]).reset_index(drop=True)
    for col in [
        "mean_radiance",
        "p95_radiance",
        "valid_coverage_pct",
        "pip_lit_gt1_pct",
        "qa0_share_of_valid_pct",
        "qa1_share_of_valid_pct",
        "qa2_share_of_valid_pct",
    ]:
        gm[col + "_mom_delta"] = gm.groupby("adm1_pcode")[col].diff()
    gm["mean_radiance_mom_pct_recalc"] = (
        gm.groupby("adm1_pcode").mean_radiance.pct_change() * 100
    )
    gm["p95_radiance_mom_pct_recalc"] = (
        gm.groupby("adm1_pcode").p95_radiance.pct_change() * 100
    )
    gm_path = output_dir / "temporal_quality_governorate_comparison.csv"

    nat_corr = {
        "mean_radiance_mom_pct_vs_qa1_share_change_pp": _spearman(
            national, "mean_radiance_mom_pct_recalc", "qa1_share_pct_mom_delta"
        ),
        "mean_radiance_mom_pct_vs_qa2_share_change_pp": _spearman(
            national, "mean_radiance_mom_pct_recalc", "qa2_share_pct_mom_delta"
        ),
        "mean_radiance_mom_pct_vs_valid_coverage_change_pp": _spearman(
            national, "mean_radiance_mom_pct_recalc", "valid_coverage_pct_mom_delta"
        ),
        "pip_gt1_change_pp_vs_qa1_share_change_pp": _spearman(
            national, "pip_lit_gt1_pct_mom_delta", "qa1_share_pct_mom_delta"
        ),
        "p95_radiance_mom_pct_vs_qa1_share_change_pp": _spearman(
            national, "p95_radiance_mom_pct_recalc", "qa1_share_pct_mom_delta"
        ),
    }
    gov_corr = {
        "mean_radiance_mom_pct_vs_qa1_share_change_pp": _spearman(
            gm, "mean_radiance_mom_pct_recalc", "qa1_share_of_valid_pct_mom_delta"
        ),
        "mean_radiance_mom_pct_vs_qa2_share_change_pp": _spearman(
            gm, "mean_radiance_mom_pct_recalc", "qa2_share_of_valid_pct_mom_delta"
        ),
        "mean_radiance_mom_pct_vs_valid_coverage_change_pp": _spearman(
            gm, "mean_radiance_mom_pct_recalc", "valid_coverage_pct_mom_delta"
        ),
        "pip_gt1_change_pp_vs_qa1_share_change_pp": _spearman(
            gm, "pip_lit_gt1_pct_mom_delta", "qa1_share_of_valid_pct_mom_delta"
        ),
        "p95_radiance_mom_pct_vs_qa1_share_change_pp": _spearman(
            gm, "p95_radiance_mom_pct_recalc", "qa1_share_of_valid_pct_mom_delta"
        ),
    }
    gov_qa1_all = _spearman(
        gm, "mean_radiance_mom_pct_recalc", "qa1_share_of_valid_pct_mom_delta"
    )
    gm_no_jan24 = gm[gm.month != "2024_01"]
    gov_qa1_ex_jan24 = _spearman(
        gm_no_jan24, "mean_radiance_mom_pct_recalc", "qa1_share_of_valid_pct_mom_delta"
    )
    gm_no_coastal = gm[~gm.adm1_pcode.isin(["SY05", "SY06", "SY10"])]
    gov_qa1_ex_coastal = _spearman(
        gm_no_coastal,
        "mean_radiance_mom_pct_recalc",
        "qa1_share_of_valid_pct_mom_delta",
    )
    qa1_peak = (
        gm.loc[
            gm.qa1_share_of_valid_pct.idxmax(),
            [
                "month",
                "adm1_pcode",
                "qa1_share_of_valid_pct",
                "mean_radiance_mom_pct_recalc",
                "qa1_share_of_valid_pct_mom_delta",
                "qa0_only_vs_all_mean_difference_pct",
            ],
        ].to_dict()
        if "qa0_only_vs_all_mean_difference_pct" in gm.columns
        else gm.loc[
            gm.qa1_share_of_valid_pct.idxmax(),
            [
                "month",
                "adm1_pcode",
                "qa1_share_of_valid_pct",
                "mean_radiance_mom_pct_recalc",
                "qa1_share_of_valid_pct_mom_delta",
            ],
        ].to_dict()
    )
    max_abs = gm.loc[
        gm.mean_radiance_mom_pct_recalc.abs().idxmax(),
        [
            "month",
            "adm1_pcode",
            "mean_radiance_mom_pct_recalc",
            "qa1_share_of_valid_pct_mom_delta",
            "qa2_share_of_valid_pct_mom_delta",
            "valid_coverage_pct_mom_delta",
        ],
    ].to_dict()
    summary = {
        "audit": "temporal_quality_confounding",
        "national_months": int(national.month.nunique()),
        "national_rows": len(national),
        "governorate_month_rows": len(gm),
        "governorates": int(gm.adm1_pcode.nunique()),
        "national_paired_change_observations": int(
            national.mean_radiance_mom_pct_recalc.notna().sum()
        ),
        "governorate_paired_change_observations": int(
            gm.mean_radiance_mom_pct_recalc.notna().sum()
        ),
        "national_spearman_descriptive": nat_corr,
        "governorate_spearman_descriptive": gov_corr,
        "governorate_qa1_correlation_sensitivity": {
            "all_governorate_month_changes": gov_qa1_all,
            "excluding_january_2024": gov_qa1_ex_jan24,
            "excluding_hama_lattakia_tartous_all_months": gov_qa1_ex_coastal,
        },
        "highest_governorate_month_qa1_share": {
            k: (float(v) if isinstance(v, (int, float)) else v)
            for k, v in qa1_peak.items()
        },
        "largest_absolute_governorate_monthly_mean_change": {
            k: (float(v) if isinstance(v, (int, float)) else v)
            for k, v in max_abs.items()
        },
        "coverage_observation": "Radiance valid coverage is extremely high and monthly coverage changes are tiny in this archive; coverage correlation is descriptive and cannot establish absence of other quality effects.",
        "interpretation": "This is a descriptive temporal co-movement audit, not causal inference. QA class shares are derived from the same product and are not independent atmospheric measurements. Month-to-month percentage changes can be volatile when the prior value is small; QA shares are compared as percentage-point differences, not relative percentage changes. A correlation does not establish that quality changes caused radiance changes.",
        "dust_aerosol_status": "Not tested: no validated dust/AOD time series is available in the acquired inputs.",
        "outputs": [
            str(nat_path.relative_to(ROOT))
            if nat_path.is_relative_to(ROOT)
            else str(nat_path),
            str(gm_path.relative_to(ROOT))
            if gm_path.is_relative_to(ROOT)
            else str(gm_path),
        ],
    }
    write_outputs(output_dir, national, gm, summary)
    return summary


if __name__ == "__main__":
    result = audit()
    print(json.dumps(result, ensure_ascii=False, indent=2))
