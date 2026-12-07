from pathlib import Path
import csv
import json
import collections

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution: python scripts/<builder>.py
    from staged_output_set import run_staged_output_set

ROOT = Path(r".")
SRC = ROOT / "data/processed/spatial_pilot"
OUT = ROOT / "data/processed/release_candidate_2026_11"


def _build_into(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    tables = [
        "governorate_metrics",
        "governorate_quality",
        "governorate_land_water",
        "national_metrics",
        "national_quality",
        "national_land_water",
    ]
    registry = {
        "release": "2026-11 schema-harmonized tables",
        "source_tree": "data/processed/spatial_pilot",
        "missing_value_policy": "Absent historical fields remain empty/null; never imputed as zero. Original values are copied as strings without numeric transformations.",
        "tables": {},
    }
    for stem in tables:
        schema_months = collections.OrderedDict()
        source_rows = []
        for d in sorted(SRC.iterdir()):
            if not d.is_dir() or len(d.name) != 7 or d.name[4] != "_":
                continue
            m = d.name
            p = d / f"{stem}_{m}.csv"
            if not p.exists():
                continue
            with p.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                cols = tuple(reader.fieldnames or [])
                rows = list(reader)
            if not cols:
                continue
            if cols not in schema_months:
                schema_months[cols] = []
            schema_months[cols].append(m)
            sid = f"{stem}_S{list(schema_months.keys()).index(cols) + 1:02d}"
            for r in rows:
                source_rows.append(
                    {
                        "month": m,
                        "source_file": str(p.relative_to(ROOT)),
                        "source_schema_id": sid,
                        "data": r,
                    }
                )
        if not source_rows:
            registry["tables"][stem] = {"availability": "NO_SOURCE_FILES"}
            continue
        union = []
        for cols in schema_months:
            for c in cols:
                if c not in union:
                    union.append(c)
        metadata = ["month", "source_file", "source_schema_id"]
        extra = []
        if stem.endswith("quality"):
            extra = ["num_zero_population", "num_zero_pct_denominator"]
        if stem == "governorate_quality":
            extra += [
                "qa_q0_all_count",
                "qa_q1_all_count",
                "qa_q2_all_count",
                "qa_q255_all_count",
                "qa_q0_valid_radiance_count",
                "qa_q1_valid_radiance_count",
                "qa_q2_valid_radiance_count",
            ]
        outcols = list(
            dict.fromkeys(metadata + union + [c for c in extra if c not in union])
        )
        dest = output_dir / f"{stem}_harmonized.csv"
        with dest.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=outcols)
            w.writeheader()
            for item in source_rows:
                row = {k: "" for k in outcols}
                row.update(
                    {
                        "month": item["month"],
                        "source_file": item["source_file"],
                        "source_schema_id": item["source_schema_id"],
                    }
                )
                row.update(item["data"])
                if stem.endswith("quality"):
                    # Historical production changed the Num=0 population in June 2023
                    # without changing the source column name or header schema.
                    if item["month"] <= "2023_05":
                        row["num_zero_population"] = "all_included_pixels"
                        row["num_zero_pct_denominator"] = "total_pixels"
                    else:
                        row["num_zero_population"] = "valid_radiance_pixels"
                        row["num_zero_pct_denominator"] = (
                            "valid_radiance_pixels"
                            if item["month"] <= "2023_07"
                            else ""
                        )
                if stem == "governorate_quality":
                    d = item["data"]
                    for q in [0, 1, 2, 255]:
                        src = d.get(f"q{q}_count_all", d.get(f"q{q}_count", ""))
                        row[f"qa_q{q}_all_count"] = src
                        if q in [0, 1, 2]:
                            row[f"qa_q{q}_valid_radiance_count"] = d.get(
                                f"q{q}_count_valid_rad", ""
                            )
                w.writerow(row)
        registry["tables"][stem] = {
            "output": str(dest.relative_to(ROOT)),
            "rows": len(source_rows),
            "union_column_count": len(union),
            "columns": outcols,
            "schemas": [
                {
                    "schema_id": f"{stem}_S{i:02d}",
                    "months": months,
                    "column_count": len(cols),
                    "columns": list(cols),
                }
                for i, (cols, months) in enumerate(schema_months.items(), 1)
            ],
        }
        print(
            stem,
            "rows",
            len(source_rows),
            "schemas",
            len(schema_months),
            "columns",
            len(outcols),
            flush=True,
        )
    registry["qa_num_semantics"] = {
        "QA": {"0": "Good", "1": "Poor", "2": "Gap-Filled", "255": "Fill"},
        "Num": "Observation count used in the temporal radiance composite; not a cloud-free observation count.",
        "rule": "QA=1 is Poor quality; Num is a separate observation count with no deterministic QA threshold mapping. QA=1 with Num>3 is a descriptive cross-tab, not a conflict.",
    }
    registry["metric_semantics"] = {
        "governorate_metrics.valid_coverage_pct": "valid_pixels / total_pixels * 100",
        "governorate_metrics.zero_radiance_pct": "zero_radiance_count / valid_pixels * 100",
        "governorate_metrics.pip_lit_gt1_pct": "pip_lit_gt1_count / valid_pixels * 100; present only in April-May 2025 core outputs and uses the analytical threshold radiance > 1.0 nW cm-2 sr-1",
        "governorate_quality.q0_pct_all/q1_pct_all/q2_pct_all/q255_pct_all": "Corresponding QA class count / total_pixels * 100",
        "governorate_quality.q0_pct_valid_rad/q1_pct_valid_rad/q2_pct_valid_rad": "Corresponding QA class count among valid-radiance pixels / valid_radiance_pixels * 100",
        "governorate_quality.num_mean/num_median/num_min/num_max": "Calculated on Num values selected by the valid-radiance mask; Num is not a cloud-free observation count",
        "governorate_quality.num_fill_count": "Count of Num fill code 65535 over all included footprint pixels",
        "governorate_land_water.*_pct": "Corresponding mask-class count / total_pixels * 100; class 5 source label Coastal is reported separately, but extended physical meaning is unconfirmed",
        "governorate_quality.num_zero_count": {
            "2023_01_to_2023_05": "Count of Num==0 over all included footprint pixels; includes pixels without valid radiance.",
            "2023_06_to_2025_05": "Count of Num==0 among valid-radiance pixels only.",
            "comparability": "Do not compare the raw count across the May/June 2023 boundary without recomputing both periods on a common population.",
        },
        "governorate_quality.num_zero_pct": {
            "2023_01_to_2023_05": "num_zero_count / total_pixels * 100",
            "2023_06_to_2023_07": "num_zero_count / valid_radiance_pixels * 100",
            "2023_08_onward": "Not present in source outputs; blank means unavailable, not zero.",
            "comparability": "The percentage changes denominator between May and June 2023 and must not be treated as one continuous series.",
        },
        "governorate_quality.num_zero_population": "Explicit lineage field identifying the population used for Num==0 count.",
        "governorate_quality.num_zero_pct_denominator": "Explicit lineage field identifying the denominator used for num_zero_pct; blank where the source percentage is absent.",
    }
    registry["land_water_semantics"] = {
        "0": "Land & Desert",
        "1": "Land no Desert",
        "2": "Inland Water",
        "3": "Sea Water",
        "5": "Source attribute label Coastal; extended physical interpretation is unconfirmed. Retained separately; do not infer a universal land/water assignment or masking rule from the label alone.",
        "255": "Fill",
    }
    registry["coverage"] = {
        "governorate_tables": "January 2023–May 2025",
        "national_metrics": "January 2024–May 2025",
        "national_quality": "June 2024–May 2025",
        "national_land_water": "June 2024–May 2025",
    }
    (output_dir / "schema_registry.json").write_text(
        json.dumps(registry, indent=2), encoding="utf-8"
    )
    readme = """# Schema-harmonized monthly tables — release candidate 2026-11

    This folder contains additive, non-destructive schema-harmonized CSV copies assembled from data/processed/spatial_pilot/.

    - Original source CSVs are unchanged.
    - source_schema_id identifies the exact source header layout.
    - source_file records lineage.
    - Missing historical columns are blank/null, never imputed as zero.
    - Numeric values are copied as their original CSV text; no recalculation or coercion is performed.
    - QA aliases in governorate_quality_harmonized.csv normalize only the all-pixel QA count naming (q*_count_all vs q*_count). Valid-radiance QA counts are preserved separately and remain null where the source schema did not provide them.
    - QA and Num are not interchangeable. Num is not a cloud-free observation count.
    - Land_Water_Mask class 5 carries the source attribute label Coastal; extended physical interpretation is unconfirmed. It is reported separately, without inferring a universal land/water assignment or masking rule.

    See schema_registry.json for exact schema versions, months, columns and availability.
    These tables harmonize file structure only; they do not certify that every indicator is scientifically comparable or ministry-ready.
    """
    (output_dir / "README.md").write_text(readme, encoding="utf-8")
    print("registry written", output_dir / "schema_registry.json", flush=True)


def main() -> None:
    result = run_staged_output_set(
        OUT,
        "build_schema_harmonized_tables",
        [
            "governorate_metrics_harmonized.csv",
            "governorate_quality_harmonized.csv",
            "governorate_land_water_harmonized.csv",
            "national_metrics_harmonized.csv",
            "national_quality_harmonized.csv",
            "national_land_water_harmonized.csv",
            "schema_registry.json",
            "README.md",
        ],
        _build_into,
    )
    print("staged output set", result, flush=True)


if __name__ == "__main__":
    main()
