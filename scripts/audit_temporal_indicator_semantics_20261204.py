from __future__ import annotations

import csv
import json
from pathlib import Path

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data/processed/release_candidate_2026_11"
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
SENSITIVITY = PROCESSED / "qa_lwm_indicator_sensitivity_29_months_2026_12_04"
OUT = CLOSURE


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def number(value: str | None) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def audit() -> dict:
    national = read_csv(PROCESSED / "national_temporal_diagnostics_29_months.csv")
    raw = read_csv(PROCESSED / "national_raw_summary_29_months.csv")
    governorate = read_csv(PROCESSED / "governorate_temporal_diagnostics_406_rows.csv")
    governorate_metrics = read_csv(PROCESSED / "governorate_metrics_harmonized.csv")
    quality = read_csv(CLOSURE / "quality_strata_temporal_stability.csv")
    quality_national = read_csv(CLOSURE / "temporal_quality_national_comparison.csv")
    quality_governorate = read_csv(
        CLOSURE / "temporal_quality_governorate_comparison.csv"
    )
    joint = read_csv(SENSITIVITY / "qa_lwm_indicator_sensitivity.csv")
    pip_meta = json.loads(
        (PROCESSED / "pip_threshold_sensitivity_metadata.json").read_text(
            encoding="utf-8"
        )
    )

    checks: list[dict] = []

    def check(name: str, condition: bool, detail: str) -> None:
        checks.append(
            {"check": name, "status": "PASS" if condition else "FAIL", "detail": detail}
        )

    check(
        "national_temporal_29_months",
        len(national) == 29 and len(raw) == 29,
        f"temporal={len(national)} raw={len(raw)}",
    )
    check(
        "governorate_temporal_406_rows",
        len(governorate) == 406 and len(governorate_metrics) == 406,
        f"temporal={len(governorate)} metrics={len(governorate_metrics)}",
    )

    raw_by_month = {row["month"]: row for row in raw}
    national_scope_ok = True
    pip_denominator_ok = True
    for row in national:
        source = raw_by_month.get(row["month"], {})
        if not source or number(row.get("mean_radiance")) != number(
            source.get("mean_radiance")
        ):
            national_scope_ok = False
        count, valid, pct = (
            number(source.get("pip_lit_gt1_count")),
            number(source.get("valid_pixels")),
            number(row.get("pip_lit_gt1_pct")),
        )
        if (
            count is None
            or valid in (None, 0)
            or pct is None
            or abs(pct - count / valid * 100) > 0.000051
        ):
            pip_denominator_ok = False
    check(
        "national_mean_is_raw_all_valid_series",
        national_scope_ok,
        "National temporal mean matches raw-HDF5 summary; no QA0-only or land-only substitution.",
    )
    check(
        "national_pip_denominator_valid_pixels",
        pip_denominator_ok,
        "PIP >1 percentage recomputes as pip_lit_gt1_count / valid_pixels * 100 for all 29 months.",
    )

    gm_by_key = {(r["month"], r["adm1_pcode"]): r for r in governorate_metrics}
    gov_match = len(gm_by_key) == len(governorate)
    for row in governorate:
        src = gm_by_key.get((row["month"], row["adm1_pcode"]))
        if (
            not src
            or number(row.get("mean_radiance")) != number(src.get("mean_radiance"))
            or number(row.get("p95_radiance")) != number(src.get("p95_radiance"))
        ):
            gov_match = False
            break
    check(
        "governorate_temporal_matches_harmonized_metrics",
        gov_match,
        "Mean and P95 are copied from the unstratified governorate metric table; not QA0-only or land-only values.",
    )

    qa_layers = {r.get("layer") for r in quality}
    qa_columns = {
        "all_valid_mean_radiance",
        "qa0_only_mean_radiance",
        "qa0_only_vs_all_mean_difference_pct",
    }
    qa_separate = qa_layers == {"snow_free", "snow_covered"} and all(
        qa_columns.issubset(r) for r in quality
    )
    check(
        "qa0_and_all_valid_are_separate",
        qa_separate,
        "QA strata table stores all-valid and QA0-only means in distinct columns, with layer labels.",
    )
    check(
        "quality_comparison_keeps_both_series",
        all(
            {"all_valid_mean_radiance", "qa0_only_mean_radiance"}.issubset(r)
            for r in quality_national + quality_governorate
        ),
        "Temporal QA comparison retains separately named all-valid and QA0-only means.",
    )

    lwm_groups = {r.get("lwm_group") for r in joint}
    qa_groups = {r.get("qa_group") for r in joint}
    joint_complete = lwm_groups == {
        "land",
        "water",
        "coastal",
        "unknown",
        "all",
    } and qa_groups == {"qa0", "qa1", "qa2", "qa255", "qa_other", "all"}
    check(
        "qa_lwm_dimensions_remain_separate",
        joint_complete,
        f"Joint table has separate LWM groups {sorted(lwm_groups)} and QA groups {sorted(qa_groups)}.",
    )
    pip_text = pip_meta.get("interpretation", "").lower()
    pip_semantics = "urban" in pip_text and "physical-source attribution" in pip_text
    check(
        "pip_threshold_not_settlement_claim",
        pip_semantics,
        "PIP threshold metadata explicitly disclaims settlement/urban truth and physical-source attribution.",
    )

    failed = [item for item in checks if item["status"] != "PASS"]
    return {
        "audit": "temporal_indicator_population_and_denominator_semantics",
        "date": "2026-12-04",
        "status": "PASS" if not failed else "FAIL",
        "checks": len(checks),
        "passed": len(checks) - len(failed),
        "failed": len(failed),
        "national_temporal_rows": len(national),
        "governorate_temporal_rows": len(governorate),
        "qa_strata_rows": len(quality),
        "joint_qa_lwm_rows": len(joint),
        "metric_population_contract": {
            "national_temporal_mean_p95_positive_count_zero_share": "All valid radiance pixels, unstratified by QA and Land_Water_Mask; all LWM classes in the source footprint remain included where radiance is valid.",
            "governorate_temporal_mean_p95": "Copied from governorate_metrics_harmonized.csv; valid-radiance metric population, not QA0-only or land-only.",
            "qa0_only_mean": "Separate sensitivity series; denominator is QA0 pixels with valid radiance.",
            "all_valid_mean": "Separate baseline series; denominator is all pixels with valid radiance.",
            "lwm_groups": "land=classes 0/1; water=2/3; coastal=5; unknown=unrecognized classes; all=unstratified. Coastal is not silently assigned to land or water.",
            "pip_gt1_pct": "Count of valid radiance pixels with radiance >1.0 nW cm-2 sr-1 divided by the same scope's valid radiance pixels; analytical threshold only, not settlement/electrification truth.",
            "coverage_pct": "valid radiance pixels / footprint pixels * 100.",
            "zero_radiance_pct": "zero-radiance valid pixels / valid radiance pixels * 100.",
            "spatial_assignment": "The raw national summary uses pixel-center raster assignment (all_touched=False); governorate metrics retain their source table's assignment and lineage.",
        },
        "checks_detail": checks,
        "interpretation": "Existing temporal consumers do not substitute QA0-only or land-only values into the primary all-valid series. QA0-only and LWM strata are represented separately in sensitivity tables. The temporal CSVs themselves lack inline population/denominator columns; this sidecar contract is required when consuming them. No chart/dashboard delivery artifact is certified by this audit.",
        "preservation": {
            "raw_hdf5_modified": False,
            "production_outputs_modified": False,
            "historical_temporal_outputs_modified": False,
            "scientific_gate_dispositions_changed": False,
        },
    }


def render_markdown(summary: dict) -> str:
    lines = [
        "# Temporal indicator population and denominator semantics audit",
        "",
        f"- Date: {summary['date']}",
        f"- Status: **{summary['status']}** ({summary['passed']}/{summary['checks']} checks passed)",
        f"- National temporal rows: {summary['national_temporal_rows']}",
        f"- Governorate temporal rows: {summary['governorate_temporal_rows']}",
        f"- QA strata rows: {summary['qa_strata_rows']}",
        f"- Joint QA ? LWM rows: {summary['joint_qa_lwm_rows']}",
        "",
        "## Population contract",
        "",
    ]
    for key, value in summary["metric_population_contract"].items():
        lines.append(f"- **{key}:** {value}")
    lines += ["", "## Checks", "", "| Check | Status | Detail |", "|---|---|---|"]
    for item in summary["checks_detail"]:
        lines.append(f"| {item['check']} | {item['status']} | {item['detail']} |")
    lines += [
        "",
        "## Interpretation",
        "",
        summary["interpretation"],
        "",
        "Raw HDF5, historical temporal outputs, and production outputs were not modified. Release status remains PARTIALLY_COMPLETE; this audit does not close calibration, independent snow/dust, or platform-comparability gates.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    summary = audit()
    if summary["status"] != "PASS":
        raise SystemExit(json.dumps(summary, ensure_ascii=False, indent=2))

    def build(stage: Path) -> None:
        (stage / "temporal_indicator_semantics_audit_2026_12_04.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (stage / "temporal_indicator_semantics_audit_2026_12_04.md").write_text(
            render_markdown(summary), encoding="utf-8"
        )

    result = run_staged_output_set(
        OUT,
        "temporal_indicator_semantics_audit_2026_12_04",
        [
            "temporal_indicator_semantics_audit_2026_12_04.json",
            "temporal_indicator_semantics_audit_2026_12_04.md",
        ],
        build,
    )
    print(
        json.dumps({"result": result, "summary": summary}, ensure_ascii=False, indent=2)
    )


if __name__ == "__main__":
    main()
