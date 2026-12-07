from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import geopandas as gpd
import h5py
import numpy as np
import rasterio.features
from rasterio.transform import from_bounds

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

try:
    from .safe_audit_outputs import ensure_outputs_absent
except ImportError:  # Direct execution: python scripts/<audit>.py
    from safe_audit_outputs import ensure_outputs_absent

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/rasters"
BOUNDARY = ROOT / "data/processed/boundaries/syria_adm.gpkg"
OUT = ROOT / "data/readiness/project_closure_2026_11"
TILES = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
SHAPE = (2400, 2400)


def write_outputs(output_dir: Path, rows: list[dict], summary: dict) -> str:
    """Publish the radiance-tail CSV/JSON pair transactionally."""

    def build(stage: Path) -> None:
        with (stage / "radiance_tail_influence_audit.csv").open(
            "w", newline="", encoding="utf-8-sig"
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        (stage / "radiance_tail_influence_audit.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    return run_staged_output_set(
        output_dir,
        "radiance_tail_influence_audit_2026_12_04",
        ["radiance_tail_influence_audit.csv", "radiance_tail_influence_audit.json"],
        build,
    )


def run_audit(output_dir: Path | None = None) -> dict:
    output_dir = Path(output_dir) if output_dir is not None else OUT
    ensure_outputs_absent(
        [
            output_dir / "radiance_tail_influence_audit.csv",
            output_dir / "radiance_tail_influence_audit.json",
        ]
    )
    boundaries = (
        gpd.read_file(BOUNDARY, layer="adm1_governorates")
        .to_crs("EPSG:4326")
        .sort_values("adm1_pcode")
    )
    if len(boundaries) != 14:
        raise ValueError(f"Expected 14 governorates, got {len(boundaries)}")
    masks = {
        tile: {
            row.adm1_pcode: rasterio.features.rasterize(
                [(row.geometry, 1)],
                out_shape=SHAPE,
                transform=from_bounds(*bounds, 2400, 2400),
                all_touched=False,
            ).astype(bool)
            for row in boundaries.itertuples()
        }
        for tile, bounds in TILES.items()
    }
    syria_masks = {
        tile: np.logical_or.reduce(list(masks[tile].values())) for tile in TILES
    }
    boundary_hash = hashlib.sha256(BOUNDARY.read_bytes()).hexdigest()
    granules: dict[str, dict[str, Path]] = defaultdict(dict)
    for path in RAW.glob("VNP46A3.A*.h5"):
        match = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", path.name)
        if match:
            month = datetime.strptime(match.group(1) + match.group(2), "%Y%j").strftime(
                "%Y_%m"
            )
            granules[month][match.group(3)] = path
    if len(granules) != 29 or any(
        set(pair) != set(TILES) for pair in granules.values()
    ):
        raise ValueError("Expected 29 complete two-tile monthly granule pairs")

    rows: list[dict] = []
    for month, pair in sorted(granules.items()):
        values_by_region: dict[str, list[np.ndarray]] = {
            code: [] for code in boundaries.adm1_pcode
        }
        values_by_region["SYRIA"] = []
        for tile, path in pair.items():
            with h5py.File(path, "r") as handle:
                dataset = handle[
                    "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/AllAngle_Composite_Snow_Free"
                ]
                radiance = dataset[:]
            valid = np.isfinite(radiance) & (radiance != np.float32(-999.9))
            for code in boundaries.adm1_pcode:
                region_values = radiance[masks[tile][code] & valid]
                values_by_region[code].append(
                    region_values.astype(np.float64, copy=False)
                )
            values_by_region["SYRIA"].append(
                radiance[syria_masks[tile] & valid].astype(np.float64, copy=False)
            )
        for code, chunks in values_by_region.items():
            values = np.concatenate(chunks)
            if not values.size:
                continue
            ordered = np.sort(values)
            total = float(np.sum(ordered, dtype=np.float64))
            p95, p99 = np.quantile(ordered, [0.95, 0.99], method="linear")
            top_1_n = max(1, int(np.ceil(values.size * 0.01)))
            top_01_n = max(1, int(np.ceil(values.size * 0.001)))
            top_1_sum = float(np.sum(ordered[-top_1_n:], dtype=np.float64))
            top_01_sum = float(np.sum(ordered[-top_01_n:], dtype=np.float64))
            rows.append(
                {
                    "month": month,
                    "adm1_pcode": code,
                    "valid_radiance_pixels": int(values.size),
                    "radiance_sum_float64": total,
                    "mean_radiance": float(np.mean(values, dtype=np.float64)),
                    "median_radiance": float(np.median(values)),
                    "p95_radiance_linear": float(p95),
                    "p99_radiance_linear": float(p99),
                    "max_radiance": float(ordered[-1]),
                    "top_1pct_pixel_count_ceil": top_1_n,
                    "top_1pct_radiance_sum_share_pct": top_1_sum / total * 100
                    if total
                    else None,
                    "top_0_1pct_pixel_count_ceil": top_01_n,
                    "top_0_1pct_radiance_sum_share_pct": top_01_sum / total * 100
                    if total
                    else None,
                    "winsorized_at_p99_mean": float(
                        np.mean(np.minimum(values, p99), dtype=np.float64)
                    ),
                    "mean_reduction_after_p99_winsorization_pct": (
                        1
                        - float(np.mean(np.minimum(values, p99), dtype=np.float64))
                        / float(np.mean(values, dtype=np.float64))
                    )
                    * 100
                    if total
                    else None,
                    "count_gt_1": int(np.count_nonzero(values > 1.0)),
                    "count_gt_10": int(np.count_nonzero(values > 10.0)),
                    "boundary_sha256": boundary_hash,
                    "method": "raw AllAngle_Composite_Snow_Free; exact float32 -999.9 and nonfinite excluded; zeros retained; pooled pixel distribution; NumPy linear quantiles; top-tail counts use ceil(n*fraction)",
                }
            )
    output = output_dir / "radiance_tail_influence_audit.csv"

    # Independently validate the pre-existing threshold sensitivity tables.
    import pandas as pd

    gov = pd.read_csv(
        ROOT
        / "data/processed/release_candidate_2026_11/pip_threshold_sensitivity_governorate_3654_rows.csv"
    )
    nat = pd.read_csv(
        ROOT
        / "data/processed/release_candidate_2026_11/pip_threshold_sensitivity_national_261_rows.csv"
    )
    sensitivity_checks = 0
    failures: list[str] = []
    # Count bounds and the published six-decimal percentage formula.
    sensitivity_checks += len(gov) + len(nat)
    for label, frame in (("governorate", gov), ("national", nat)):
        expected_pct = (
            frame.pixels_above_threshold / frame.valid_radiance_pixels * 100
        ).round(6)
        mismatch = frame.percent_valid_pixels_above_threshold.round(6) != expected_pct
        if mismatch.any():
            failures.append(
                f"{label}: {int(mismatch.sum())} percentage formula mismatches"
            )
        invalid_counts = (frame.pixels_above_threshold < 0) | (
            frame.pixels_above_threshold > frame.valid_radiance_pixels
        )
        if invalid_counts.any():
            failures.append(
                f"{label}: {int(invalid_counts.sum())} threshold counts outside valid denominator"
            )
    national_raw = pd.read_csv(
        ROOT
        / "data/processed/release_candidate_2026_11/national_raw_summary_29_months.csv"
    )
    national_pip = nat[
        (nat.threshold_nw_cm2_sr == 1.0) & (nat.adm1_pcode == "SYRIA")
    ].merge(
        national_raw[["month", "pip_lit_gt1_count"]], on="month", validate="one_to_one"
    )
    sensitivity_checks += len(national_pip)
    if not (
        national_pip.pixels_above_threshold == national_pip.pip_lit_gt1_count
    ).all():
        failures.append(
            "National threshold >1 counts differ from raw-derived national PIP counts"
        )
    production = pd.read_csv(
        ROOT
        / "data/processed/release_candidate_2026_11/governorate_metrics_harmonized.csv"
    )
    gov_pip = gov[(gov.threshold_nw_cm2_sr == 1.0) & (gov.adm1_pcode != "SYRIA")].merge(
        production[["month", "adm1_pcode", "pip_lit_gt1_count", "pip_lit_gt1_pct"]],
        on=["month", "adm1_pcode"],
        validate="one_to_one",
    )
    gov_pip = gov_pip.dropna(subset=["pip_lit_gt1_count"])
    sensitivity_checks += len(gov_pip) * 2
    if not (gov_pip.pixels_above_threshold == gov_pip.pip_lit_gt1_count).all():
        failures.append(
            "Governorate threshold >1 counts differ from available harmonized PIP counts"
        )
    if not np.allclose(
        gov_pip.percent_valid_pixels_above_threshold.round(4),
        gov_pip.pip_lit_gt1_pct,
        rtol=0,
        atol=0,
    ):
        failures.append(
            "Governorate threshold >1 percentages differ at the production table's 4-decimal precision"
        )
    for (month, threshold), group in gov.groupby(["month", "threshold_nw_cm2_sr"]):
        national = nat[(nat.month == month) & (nat.threshold_nw_cm2_sr == threshold)]
        if len(national) != 1:
            failures.append(
                f"{month} threshold {threshold}: missing/nonunique national row"
            )
            continue
        national_row = national.iloc[0]
        for column in ("valid_radiance_pixels", "pixels_above_threshold"):
            sensitivity_checks += 1
            if int(group[column].sum()) != int(national_row[column]):
                failures.append(
                    f"{month} threshold {threshold}: national {column} != sum of governorates"
                )
    for (month, code), group in gov.groupby(["month", "adm1_pcode"]):
        group = group.sort_values("threshold_nw_cm2_sr")
        sensitivity_checks += 2
        if group.valid_radiance_pixels.nunique() != 1:
            failures.append(f"{month} {code}: threshold denominator changes")
        if not np.all(np.diff(group.pixels_above_threshold.to_numpy()) <= 0):
            failures.append(f"{month} {code}: threshold counts are not monotonic")
        sensitivity_checks += 1
        if not np.all(
            np.diff(group.percent_valid_pixels_above_threshold.to_numpy()) <= 1e-9
        ):
            failures.append(f"{month} {code}: threshold percentages are not monotonic")
    for (month,), group in nat.groupby(["month"]):
        group = group.sort_values("threshold_nw_cm2_sr")
        sensitivity_checks += 3
        if group.valid_radiance_pixels.nunique() != 1:
            failures.append(f"{month} Syria: threshold denominator changes")
        if not np.all(np.diff(group.pixels_above_threshold.to_numpy()) <= 0):
            failures.append(f"{month} Syria: threshold counts are not monotonic")
        if not np.all(
            np.diff(group.percent_valid_pixels_above_threshold.to_numpy()) <= 1e-9
        ):
            failures.append(f"{month} Syria: threshold percentages are not monotonic")

    tail = pd.DataFrame(rows)
    syria = tail[tail.adm1_pcode == "SYRIA"]
    summary = {
        "audit": "radiance_tail_influence_and_pip_sensitivity_integrity",
        "months": len(granules),
        "regions_including_national": 15,
        "tail_rows": len(rows),
        "sensitivity_integrity_checks": sensitivity_checks,
        "sensitivity_failures": len(failures),
        "sensitivity_failure_examples": failures[:30],
        "national_top_1pct_share_min_pct": float(
            syria.top_1pct_radiance_sum_share_pct.min()
        ),
        "national_top_1pct_share_median_pct": float(
            syria.top_1pct_radiance_sum_share_pct.median()
        ),
        "national_top_1pct_share_max_pct": float(
            syria.top_1pct_radiance_sum_share_pct.max()
        ),
        "national_top_0_1pct_share_min_pct": float(
            syria.top_0_1pct_radiance_sum_share_pct.min()
        ),
        "national_top_0_1pct_share_median_pct": float(
            syria.top_0_1pct_radiance_sum_share_pct.median()
        ),
        "national_top_0_1pct_share_max_pct": float(
            syria.top_0_1pct_radiance_sum_share_pct.max()
        ),
        "national_winsorized_mean_reduction_min_pct": float(
            syria.mean_reduction_after_p99_winsorization_pct.min()
        ),
        "national_winsorized_mean_reduction_median_pct": float(
            syria.mean_reduction_after_p99_winsorization_pct.median()
        ),
        "national_winsorized_mean_reduction_max_pct": float(
            syria.mean_reduction_after_p99_winsorization_pct.max()
        ),
        "boundary_sha256": boundary_hash,
        "interpretation": "Tail influence is descriptive. High radiance may be genuine concentrated lighting or artifacts; this audit does not classify sources or justify removing/winsorizing pixels. PIP thresholds are sensitivity scenarios, not a validated lit/urban threshold.",
        "output_csv": str(output.relative_to(ROOT))
        if output.is_relative_to(ROOT)
        else str(output),
    }
    write_outputs(output_dir, rows, summary)
    return summary


if __name__ == "__main__":
    result = run_audit()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["sensitivity_failures"]:
        raise SystemExit(1)
