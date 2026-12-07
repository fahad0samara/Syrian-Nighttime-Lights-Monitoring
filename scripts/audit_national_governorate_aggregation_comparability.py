from pathlib import Path
import json
import numpy as np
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
BASE = ROOT / "data/processed/release_candidate_2026_11"
OUT = ROOT / "data/readiness/project_closure_2026_11"


def write_outputs(frame, summary, output_dir=None):
    """Publish the national/governorate comparability CSV/JSON pair together."""
    output_dir = Path(output_dir) if output_dir is not None else OUT
    csv_name = "national_governorate_aggregation_comparability.csv"
    json_name = "national_governorate_aggregation_comparability.json"

    def build(stage: Path) -> None:
        frame.to_csv(stage / csv_name, index=False, encoding="utf-8-sig")
        (stage / json_name).write_text(
            json.dumps(summary, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    return run_staged_output_set(
        output_dir,
        "national_governorate_aggregation_comparability",
        [csv_name, json_name],
        build,
    )


def run():
    ensure_outputs_absent(
        [
            OUT / "national_governorate_aggregation_comparability.csv",
            OUT / "national_governorate_aggregation_comparability.json",
        ]
    )
    g = pd.read_csv(BASE / "governorate_metrics_harmonized.csv")
    n = pd.read_csv(BASE / "national_metrics_harmonized.csv")
    rows = []
    for _, nr in n.iterrows():
        m = str(nr.month)
        gg = g[g.month.astype(str).str.replace("_", "-", regex=False) == m]
        if len(gg) != 14:
            continue
        counts = pd.to_numeric(gg.valid_pixels, errors="coerce")
        means = pd.to_numeric(gg.mean_radiance, errors="coerce")
        sums = pd.to_numeric(gg.radiance_sum_float64, errors="coerce")
        valid = counts.notna() & means.notna()
        weighted = (
            float(sums[valid].sum() / counts[valid].sum())
            if valid.all() and counts.sum() > 0
            else np.nan
        )
        unweighted = float(means[valid].mean()) if valid.all() else np.nan
        national = float(nr.mean_radiance)
        qcols = [
            "median_radiance",
            "p25_radiance",
            "p75_radiance",
            "p95_radiance",
            "p99_radiance",
        ]
        r = {
            "month": m,
            "governorates": len(gg),
            "all_14_valid": bool(valid.all()),
            "national_mean": national,
            "pooled_from_governorate_sums": weighted,
            "unweighted_governorate_mean": unweighted,
            "weighted_minus_unweighted": weighted - unweighted,
            "national_minus_unweighted": national - unweighted,
            "mean_reconciliation_abs_diff": abs(national - weighted),
        }
        for c in qcols:
            vals = pd.to_numeric(gg[c], errors="coerce")
            r[f"national_{c}"] = float(nr[c])
            r[f"unweighted_governorate_{c}"] = float(vals.mean())
            r[f"national_minus_unweighted_{c}"] = float(nr[c] - vals.mean())
        rows.append(r)
    d = pd.DataFrame(rows)
    summary = {
        "audit": "national and governorate aggregation comparability",
        "months_compared": len(d),
        "period": f"{d.month.min()} to {d.month.max()}" if len(d) else None,
        "governorates_per_month": 14,
        "national_mean_vs_pooled": {
            "max_abs_difference": float(d.mean_reconciliation_abs_diff.max())
            if len(d)
            else None,
            "all_within_0_000051": bool(
                (d.mean_reconciliation_abs_diff <= 0.000051).all()
            )
            if len(d)
            else False,
        },
        "unweighted_governorate_mean": {
            "max_abs_difference_from_pooled": float(
                d.weighted_minus_unweighted.abs().max()
            )
            if len(d)
            else None,
            "median_abs_difference_from_pooled": float(
                d.weighted_minus_unweighted.abs().median()
            )
            if len(d)
            else None,
        },
        "quantile_rule": "National median/P25/P75/P95/P99 are calculated from pooled pixel populations. They cannot be reconstructed by averaging the 14 governorate quantiles; differences are expected and are not validation failures.",
        "limitations": [
            "This comparison covers only months with both national and governorate harmonized metric tables (Jan 2024-May 2025).",
            "It tests aggregation arithmetic, not calibration, radiometric accuracy, or independent scientific validity.",
            "National quantiles and governorate quantiles describe different populations; unweighted governorate averages are not national quantiles.",
            "Governorate metrics must be weighted by valid pixel counts when deriving a pooled national mean.",
        ],
        "outputs": [
            "national_governorate_aggregation_comparability.csv",
            "national_governorate_aggregation_comparability.json",
        ],
    }
    publication = write_outputs(d, summary)
    summary["publication"] = publication
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    run()
