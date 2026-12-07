from pathlib import Path
import csv
import json
import collections

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution: python scripts/<validator>.py
    from staged_output_set import run_staged_output_set

ROOT = Path(r".")
OUT = ROOT / "data/processed/release_candidate_2026_11"
stems = [
    "governorate_metrics",
    "governorate_quality",
    "governorate_land_water",
    "national_metrics",
    "national_quality",
    "national_land_water",
]


def _build_into(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    results = []
    semantic_checks = {
        "num_zero_population_rows_checked": 0,
        "num_zero_denominator_rows_checked": 0,
        "num_zero_pct_formula_rows_checked": 0,
    }
    registry = json.loads((OUT / "schema_registry.json").read_text(encoding="utf-8"))
    for stem in stems:
        p = OUT / f"{stem}_harmonized.csv"
        with p.open(encoding="utf-8-sig", newline="") as f:
            header = next(csv.reader(f), [])
        duplicates = sorted({name for name in header if header.count(name) > 1})
        if duplicates:
            results.append(
                {
                    "table": stem,
                    "month": "ALL",
                    "status": "DUPLICATE_COLUMNS",
                    "detail": ",".join(duplicates),
                }
            )
        expected = registry.get("tables", {}).get(stem, {}).get("columns", [])
        if header != expected:
            results.append(
                {
                    "table": stem,
                    "month": "ALL",
                    "status": "HEADER_REGISTRY_MISMATCH",
                    "detail": f"csv={len(header)} registry={len(expected)}",
                }
            )
        with p.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        keys = []
        for r in rows:
            src = ROOT / r["source_file"]
            if not src.exists():
                results.append(
                    {
                        "table": stem,
                        "month": r["month"],
                        "status": "MISSING_SOURCE",
                        "detail": r["source_file"],
                    }
                )
                continue
            with src.open(encoding="utf-8-sig", newline="") as f:
                orig = list(csv.DictReader(f))
            source_row = next(
                (
                    x
                    for x in orig
                    if (x.get("adm1_pcode") == r.get("adm1_pcode"))
                    if "adm1_pcode" in x
                ),
                orig[0] if orig else None,
            )
            if source_row is None:
                results.append(
                    {
                        "table": stem,
                        "month": r["month"],
                        "status": "SOURCE_ROW_MISSING",
                        "detail": r["source_file"],
                    }
                )
                continue
            bad = [k for k, v in source_row.items() if r.get(k, "") != v]
            if bad:
                results.append(
                    {
                        "table": stem,
                        "month": r["month"],
                        "status": "VALUE_MISMATCH",
                        "detail": ",".join(bad),
                    }
                )
            if stem.endswith("quality"):
                semantic_checks["num_zero_population_rows_checked"] += 1
                semantic_checks["num_zero_denominator_rows_checked"] += 1
                expected_population = (
                    "all_included_pixels"
                    if stem == "governorate_quality" and r["month"] <= "2023_05"
                    else "valid_radiance_pixels"
                )
                expected_denominator = ""
                if source_row.get("num_zero_pct", "") != "":
                    expected_denominator = (
                        "total_pixels"
                        if stem == "governorate_quality" and r["month"] <= "2023_05"
                        else "valid_radiance_pixels"
                    )
                if r.get("num_zero_population", "") != expected_population:
                    results.append(
                        {
                            "table": stem,
                            "month": r["month"],
                            "status": "NUM_ZERO_POPULATION_MISMATCH",
                            "detail": f"expected={expected_population}",
                        }
                    )
                if r.get("num_zero_pct_denominator", "") != expected_denominator:
                    results.append(
                        {
                            "table": stem,
                            "month": r["month"],
                            "status": "NUM_ZERO_DENOMINATOR_MISMATCH",
                            "detail": f"expected={expected_denominator}",
                        }
                    )
                if expected_denominator and source_row.get("num_zero_pct", "") != "":
                    semantic_checks["num_zero_pct_formula_rows_checked"] += 1
                    denominator = float(source_row[expected_denominator])
                    count = float(source_row["num_zero_count"])
                    decimals = 2 if r["month"] <= "2023_05" else 4
                    expected_pct = (
                        round(count / denominator * 100.0, decimals)
                        if denominator
                        else 0.0
                    )
                    actual_pct = float(source_row["num_zero_pct"])
                    if abs(actual_pct - expected_pct) > 1e-8:
                        results.append(
                            {
                                "table": stem,
                                "month": r["month"],
                                "status": "NUM_ZERO_PERCENTAGE_FORMULA_MISMATCH",
                                "detail": f"actual={actual_pct} expected={expected_pct} denominator={expected_denominator}",
                            }
                        )
            if stem == "governorate_quality":
                for q in [0, 1, 2, 255]:
                    want = source_row.get(
                        f"q{q}_count_all", source_row.get(f"q{q}_count", "")
                    )
                    if r.get(f"qa_q{q}_all_count", "") != want:
                        results.append(
                            {
                                "table": stem,
                                "month": r["month"],
                                "status": "QA_ALIAS_MISMATCH",
                                "detail": f"q{q}",
                            }
                        )
            if stem.startswith("governorate_"):
                keys.append((r["month"], r.get("adm1_pcode", "")))
            else:
                keys.append((r["month"],))
        results.append(
            {
                "table": stem,
                "month": "ALL",
                "status": "PASS" if len(keys) == len(set(keys)) else "DUPLICATE_KEYS",
                "detail": f"rows={len(rows)} unique_keys={len(set(keys))}",
            }
        )
    # all result summary
    counts = collections.Counter(x["status"] for x in results)
    with (output_dir / "schema_harmonization_validation.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        w = csv.DictWriter(f, fieldnames=["table", "month", "status", "detail"])
        w.writeheader()
        w.writerows(results)
    summary = {
        "status_counts": dict(counts),
        "semantic_checks": semantic_checks,
        "tables": {
            s: sum(1 for r in results if r["table"] == s and r["status"] == "PASS")
            for s in stems
        },
    }
    (output_dir / "schema_harmonization_validation.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(summary)
    for x in results:
        if x["status"] != "PASS":
            print(x)
    if any(x["status"] != "PASS" for x in results):
        raise SystemExit(1)


def main() -> None:
    result = run_staged_output_set(
        OUT,
        "validate_schema_harmonized_tables",
        ["schema_harmonization_validation.csv", "schema_harmonization_validation.json"],
        _build_into,
    )
    print("staged output set", result, flush=True)


if __name__ == "__main__":
    main()
