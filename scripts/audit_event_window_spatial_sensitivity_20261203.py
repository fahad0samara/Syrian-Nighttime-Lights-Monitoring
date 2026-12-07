"""Read-only descriptive screen of existing VIIRS 2024 event-window monthly summaries."""

from __future__ import annotations
import hashlib
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLE_DIR = ROOT / "data" / "processed" / "release_candidate_2026_11"
OUT_DIR = ROOT / "data" / "readiness" / "project_closure_2026_11"
OUTPUTS = {
    "csv": OUT_DIR / "event_window_spatial_sensitivity_2026_12_03.csv",
    "json": OUT_DIR / "event_window_spatial_sensitivity_2026_12_03.json",
    "md": OUT_DIR / "event_window_spatial_sensitivity_2026_12_03.md",
}
SOURCES = {
    "metrics": TABLE_DIR / "governorate_metrics_harmonized.csv",
    "quality": TABLE_DIR / "governorate_quality_harmonized.csv",
    "land_water": TABLE_DIR / "governorate_land_water_harmonized.csv",
    "national": TABLE_DIR / "national_raw_summary_29_months.csv",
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
PAIRED_REFERENCES = {
    "2024_08": "2023_08",
    "2024_09": "2023_09",
    "2024_10": "2023_10",
    "2024_11": "2023_11",
}


def pct(numerator: float, denominator: float) -> float | None:
    return float(numerator) * 100.0 / float(denominator) if denominator > 0 else None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_screen() -> tuple[pd.DataFrame, dict]:
    metrics = pd.read_csv(SOURCES["metrics"])
    quality = pd.read_csv(SOURCES["quality"])
    lwm = pd.read_csv(SOURCES["land_water"])
    national = pd.read_csv(SOURCES["national"])
    rows: list[dict] = []
    paired: list[dict] = []

    for month in EVENT_MONTHS:
        m = metrics.loc[metrics.month == month].copy()
        q = quality.loc[quality.month == month].copy()
        w = lwm.loc[lwm.month == month].copy()
        if len(m) != 14 or len(q) != 14 or len(w) != 14:
            raise ValueError(f"{month}: expected 14 governorates in all three tables")
        if any(frame.adm1_pcode.duplicated().any() for frame in (m, q, w)):
            raise ValueError(f"{month}: duplicate governorate keys")
        q_fields = [
            "month",
            "adm1_pcode",
            "qa_q0_all_count",
            "qa_q1_all_count",
            "qa_q2_all_count",
            "qa_q255_all_count",
        ]
        w_fields = [
            "month",
            "adm1_pcode",
            "land_classes_0_1_count",
            "class_2_inland_water_count",
            "class_3_sea_water_count",
            "class_5_coastal_count",
        ]
        joined = m.merge(q[q_fields], on=["month", "adm1_pcode"], validate="one_to_one")
        joined = joined.merge(
            w[w_fields], on=["month", "adm1_pcode"], validate="one_to_one"
        )
        ref_month = PAIRED_REFERENCES.get(month)
        if ref_month:
            ref = metrics.loc[metrics.month == ref_month].copy()
            if len(ref) != 14 or set(ref.source_schema_id) != set(m.source_schema_id):
                raise ValueError(
                    f"{month}/{ref_month}: missing governorates or source schema mismatch"
                )
            ref = ref[
                [
                    "adm1_pcode",
                    "mean_radiance",
                    "p95_radiance",
                    "median_radiance",
                    "valid_coverage_pct",
                ]
            ]
            ref = ref.rename(
                columns={
                    "mean_radiance": "ref_mean",
                    "p95_radiance": "ref_p95",
                    "median_radiance": "ref_median",
                    "valid_coverage_pct": "ref_coverage",
                }
            )
            joined = joined.merge(ref, on="adm1_pcode", validate="one_to_one")
        else:
            joined["ref_mean"] = pd.NA
            joined["ref_p95"] = pd.NA
            joined["ref_median"] = pd.NA
            joined["ref_coverage"] = pd.NA

        for r in joined.to_dict(orient="records"):
            total = int(r["total_pixels"])
            ref_mean = r["ref_mean"]
            ref_p95 = r["ref_p95"]
            rows.append(
                {
                    "month": month,
                    "reference_month": ref_month,
                    "adm1_pcode": r["adm1_pcode"],
                    "governorate_en": r["governorate_en"],
                    "metrics_schema": r["source_schema_id"],
                    "total_pixels": total,
                    "valid_pixels": int(r["valid_pixels"]),
                    "valid_coverage_pct": float(r["valid_coverage_pct"]),
                    "mean_radiance_all_valid": float(r["mean_radiance"]),
                    "median_radiance_all_valid": float(r["median_radiance"]),
                    "p95_radiance_all_valid": float(r["p95_radiance"]),
                    "zero_radiance_pct": float(r["zero_radiance_pct"]),
                    "qa_q0_pct_all": pct(r["qa_q0_all_count"], total),
                    "qa_q1_pct_all": pct(r["qa_q1_all_count"], total),
                    "qa_q2_pct_all": pct(r["qa_q2_all_count"], total),
                    "qa_q255_pct_all": pct(r["qa_q255_all_count"], total),
                    "known_land_pct": pct(r["land_classes_0_1_count"], total),
                    "inland_water_pct": pct(r["class_2_inland_water_count"], total),
                    "sea_water_pct": pct(r["class_3_sea_water_count"], total),
                    "coastal_class5_pct": pct(r["class_5_coastal_count"], total),
                    "reference_mean_radiance": ref_mean,
                    "reference_p95_radiance": ref_p95,
                    "reference_median_radiance": r["ref_median"],
                    "reference_coverage_pct": r["ref_coverage"],
                    "mean_radiance_change_pct": (
                        float(r["mean_radiance"]) / float(ref_mean) - 1
                    )
                    * 100
                    if ref_month and float(ref_mean)
                    else None,
                    "p95_radiance_change_pct": (
                        float(r["p95_radiance"]) / float(ref_p95) - 1
                    )
                    * 100
                    if ref_month and float(ref_p95)
                    else None,
                }
            )

        if ref_month:
            x = joined
            q0_ref = quality.loc[quality.month == ref_month, "qa_q0_all_count"].sum()
            q1_ref = quality.loc[quality.month == ref_month, "qa_q1_all_count"].sum()
            total_ref = quality.loc[quality.month == ref_month, "total_pixels"].sum()
            wref = lwm.loc[lwm.month == ref_month]
            changes_mean = (x.mean_radiance / x.ref_mean - 1) * 100
            changes_p95 = (x.p95_radiance / x.ref_p95 - 1) * 100
            paired.append(
                {
                    "event_month": month,
                    "reference_month": ref_month,
                    "governorates_compared": len(x),
                    "median_governorate_mean_change_pct": float(changes_mean.median()),
                    "governorates_mean_up": int((x.mean_radiance > x.ref_mean).sum()),
                    "governorates_mean_down": int((x.mean_radiance < x.ref_mean).sum()),
                    "median_governorate_p95_change_pct": float(changes_p95.median()),
                    "qa_q0_pct_event": pct(
                        x.qa_q0_all_count.sum(), x.total_pixels.sum()
                    ),
                    "qa_q0_pct_reference": pct(q0_ref, total_ref),
                    "qa_q1_pct_event": pct(
                        x.qa_q1_all_count.sum(), x.total_pixels.sum()
                    ),
                    "qa_q1_pct_reference": pct(q1_ref, total_ref),
                    "known_land_pct_event": pct(
                        lwm.loc[lwm.month == month, "land_classes_0_1_count"].sum(),
                        x.total_pixels.sum(),
                    ),
                    "known_land_pct_reference": pct(
                        wref.land_classes_0_1_count.sum(), total_ref
                    ),
                    "coastal_class5_pct_event": pct(
                        lwm.loc[lwm.month == month, "class_5_coastal_count"].sum(),
                        x.total_pixels.sum(),
                    ),
                    "coastal_class5_pct_reference": pct(
                        wref.class_5_coastal_count.sum(), total_ref
                    ),
                }
            )

    nat = national.loc[national.month.isin(EVENT_MONTHS)]
    if len(nat) != len(EVENT_MONTHS):
        raise ValueError("National raw summary does not contain all eight event months")
    nat_summary = []
    for r in nat.to_dict(orient="records"):
        total = int(r["footprint_pixels"])
        nat_summary.append(
            {
                "month": r["month"],
                "valid_coverage_pct": float(r["valid_coverage_pct"]),
                "mean_radiance": float(r["mean_radiance"]),
                "median_radiance": float(r["median_radiance"]),
                "p95_radiance": float(r["p95_radiance"]),
                "zero_radiance_pct": float(r["zero_radiance_pct"]),
                "qa_q0_pct": pct(r["qa_q0_count"], total),
                "qa_q1_pct": pct(r["qa_q1_count"], total),
                "qa_q2_pct": pct(r["qa_q2_count"], total),
                "known_land_pct": pct(
                    r["lwm_class_0_land_desert_count"]
                    + r["lwm_class_1_land_no_desert_count"],
                    total,
                ),
                "coastal_class5_pct": pct(r["lwm_class_5_coastal_count"], total),
            }
        )

    metadata = {
        "audit_date": "2026-12-03",
        "event_months": EVENT_MONTHS,
        "paired_references": PAIRED_REFERENCES,
        "governorate_rows": len(rows),
        "governorates_per_event_month": 14,
        "paired_comparisons": paired,
        "national_event_month_summaries": nat_summary,
        "limitations": [
            "Radiance values are all-valid-radiance summaries; no radiance-by-QA or radiance-by-Land/Water cross-tab is available in these input tables.",
            "QA and Land/Water composition are summarized separately and cannot establish mask-driven radiance changes.",
            "Only August-November 2024 have same-schema, same-platform 2023 month-matched references in the available metric table.",
            "January and May-July 2024 are not assigned a year-over-year reference because available comparison months use a different metric schema or are absent.",
            "Snow-Free and Snow-Covered radiance are not compared; the input tables do not expose matched governorate-level Snow-Free radiance summaries.",
            "The comparisons are descriptive anomalies, not calibration-event effects or evidence of contamination; governorate aggregates cannot resolve pixel-localized impacts.",
        ],
        "conclusions": [
            "Valid-radiance coverage is effectively complete across the eight event months but does not prove radiometric correctness.",
            "Median governorate mean-radiance changes versus same-month 2023 are positive in August and September, then negative in October and November; there is no consistent step-change pattern.",
            "QA and Land/Water composition are broadly stable in August-November comparisons and do not by themselves explain radiance changes.",
            "No causal event impact or Syria pixel-level impact is established; no production correction is recommended from this screen.",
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
                "path": str(p.relative_to(ROOT)),
                "size_bytes": p.stat().st_size,
                "sha256": sha256(p),
            }
            for p in SOURCES.values()
        ],
    }
    return pd.DataFrame(rows), metadata


def main() -> None:
    collisions = [str(p) for p in OUTPUTS.values() if p.exists()]
    if collisions:
        raise FileExistsError(
            "Refusing to overwrite existing evidence: " + ", ".join(collisions)
        )
    missing = [str(p) for p in SOURCES.values() if not p.is_file()]
    if missing:
        raise FileNotFoundError("Required source tables missing: " + ", ".join(missing))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    table, metadata = build_screen()
    table.to_csv(OUTPUTS["csv"], index=False)
    OUTPUTS["json"].write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lines = [
        "# 2024 event-window spatial sensitivity screen",
        "",
        "Date: 3 December 2026",
        "",
        "## Scope",
        "",
        "Read-only descriptive comparison using existing harmonized governorate metrics, QA, Land/Water tables, and the 29-month national raw-derived summary. No HDF5, production CSV, GeoPackage, or raster was modified.",
        "",
        "## Matched governorate comparisons",
        "",
        "| 2024 month | Reference | Median governorate mean-radiance change | Governorates up/down | Median governorate p95 change | QA0 share event/reference | Known-land share event/reference |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for item in metadata["paired_comparisons"]:
        lines.append(
            f"| {item['event_month']} | {item['reference_month']} | {item['median_governorate_mean_change_pct']:.1f}% | "
            f"{item['governorates_mean_up']}/{item['governorates_mean_down']} | "
            f"{item['median_governorate_p95_change_pct']:.1f}% | "
            f"{item['qa_q0_pct_event']:.3f}% / {item['qa_q0_pct_reference']:.3f}% | "
            f"{item['known_land_pct_event']:.3f}% / {item['known_land_pct_reference']:.3f}% |"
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
        "No causal attribution, pixel-level impact, snow-free comparison, or production correction is claimed.",
    ]
    OUTPUTS["md"].write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
