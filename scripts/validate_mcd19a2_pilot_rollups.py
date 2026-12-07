from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"
GOV = BASE / "mcd19a2_pilot_2024_08_13_syria_governorates_v3.csv"
ORBIT = BASE / "mcd19a2_pilot_2024_08_13_syria_orbit_governorates_v3.csv"
SUMMARY = BASE / "mcd19a2_pilot_2024_08_13_syria_summary_v3.json"
OUTPUT = BASE / "mcd19a2_pilot_2024_08_13_syria_rollup_validation.json"

COUNT_FIELDS = (
    "aod_qa_valid_records",
    "aod_best_quality_records",
    "glint_flagged_best_quality_records",
    "strict_clear_land_best_records",
    "strict_file_attribute_range_records",
    "dust_model_valid_records",
    "smoke_model_valid_records",
    "background_model_valid_records",
    "dust_model_best_quality_records",
    "dust_model_best_records",
    "smoke_model_best_records",
    "background_model_best_records",
)
SUMMARY_FIELDS = {
    "aod_qa_valid_records": "syria_aod_qa_valid_records",
    "aod_best_quality_records": "syria_aod_best_quality_records",
    "glint_flagged_best_quality_records": "syria_glint_flagged_best_quality_records",
    "strict_clear_land_best_records": "syria_strict_clear_land_best_records",
    "strict_file_attribute_range_records": "syria_strict_file_attribute_range_records",
    "dust_model_valid_records": "syria_dust_model_valid_records",
    "smoke_model_valid_records": "syria_smoke_model_valid_records",
    "background_model_valid_records": "syria_background_model_valid_records",
    "dust_model_best_quality_records": "syria_dust_model_best_quality_records",
    "dust_model_best_records": "syria_dust_model_best_records",
    "smoke_model_best_records": "syria_smoke_model_best_records",
    "background_model_best_records": "syria_background_model_best_records",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    if OUTPUT.exists():
        raise SystemExit("Refusing to overwrite existing rollup-validation evidence.")
    for path in (GOV, ORBIT, SUMMARY):
        if not path.is_file():
            raise SystemExit(f"Required pilot input is missing: {path}")

    gov_rows = list(csv.DictReader(GOV.open(encoding="utf-8-sig", newline="")))
    orbit_rows = list(csv.DictReader(ORBIT.open(encoding="utf-8-sig", newline="")))
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    errors = []
    pcode_set = {row["adm1_pcode"] for row in gov_rows}
    if len(gov_rows) != 14:
        errors.append(f"Expected 14 governorates, found {len(gov_rows)}")
    if len(pcode_set) != len(gov_rows):
        errors.append("Duplicate governorate pcode in governorate rollup")
    if len(orbit_rows) != 72:
        errors.append(f"Expected 72 orbit/governorate rows, found {len(orbit_rows)}")

    for gov in gov_rows:
        pcode = gov["adm1_pcode"]
        related = [row for row in orbit_rows if row["adm1_pcode"] == pcode]
        if not related:
            errors.append(f"{pcode}: no orbit rows")
            continue
        expected_pixel_orbits = int(gov["pixel_orbit_records"])
        actual_pixel_orbits = sum(int(row["footprint_pixels"]) for row in related)
        if expected_pixel_orbits != actual_pixel_orbits:
            errors.append(
                f"{pcode}: pixel_orbit_records {expected_pixel_orbits} != orbit footprint sum {actual_pixel_orbits}"
            )
        for field in COUNT_FIELDS:
            expected = int(gov[field])
            actual = sum(int(row[field]) for row in related)
            if expected != actual:
                errors.append(f"{pcode}: {field} {expected} != orbit sum {actual}")

    summary_checks = {}
    for gov_field, summary_field in SUMMARY_FIELDS.items():
        gov_total = sum(int(row[gov_field]) for row in gov_rows)
        summary_total = int(summary[summary_field])
        summary_checks[summary_field] = {
            "governorate_total": gov_total,
            "summary_total": summary_total,
            "match": gov_total == summary_total,
        }
        if gov_total != summary_total:
            errors.append(
                f"{summary_field}: governorate sum {gov_total} != summary {summary_total}"
            )

    result = {
        "audit": "MCD19A2 v3 governorate/orbit rollup reconciliation",
        "date": summary["date"],
        "governorate_rows": len(gov_rows),
        "orbit_governorate_rows": len(orbit_rows),
        "count_fields_checked": list(COUNT_FIELDS),
        "pixel_orbit_footprint_reconciled": not any(
            "pixel_orbit_records" in error for error in errors
        ),
        "summary_checks": summary_checks,
        "error_count": len(errors),
        "errors": errors,
        "passed": not errors,
        "input_sha256": {
            "governorates_csv": sha256(GOV),
            "orbit_governorates_csv": sha256(ORBIT),
            "summary_json": sha256(SUMMARY),
        },
        "raw_aerosol_files_modified": False,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
    }
    OUTPUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "passed": result["passed"],
                "governorates": result["governorate_rows"],
                "orbit_rows": result["orbit_governorate_rows"],
                "count_fields_checked": len(COUNT_FIELDS),
                "errors": result["error_count"],
                "output": str(OUTPUT.relative_to(ROOT)),
            },
            indent=2,
        )
    )
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
