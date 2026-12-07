from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"
QA_CSV = BASE / "qa_landwater_population_29_months.csv"
NATIONAL_CSV = (
    ROOT
    / "data"
    / "processed"
    / "release_candidate_2026_11"
    / "national_raw_summary_29_months.csv"
)
OUT_JSON = BASE / "landwater_class5_semantics_validation.json"
OUT_GOV = BASE / "landwater_class5_by_governorate_29_months.csv"


def read_csv(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def main() -> None:
    if OUT_JSON.exists() or OUT_GOV.exists():
        raise SystemExit(
            "Refusing to overwrite Land_Water_Mask class-5 validation evidence."
        )

    qa_rows = read_csv(QA_CSV)
    national_rows = read_csv(NATIONAL_CSV)
    if len(qa_rows) != 406 or len(national_rows) != 29:
        raise RuntimeError(
            f"Expected 406 governorate-month and 29 national-month rows; got {len(qa_rows)} and {len(national_rows)}."
        )

    national_map = {row["month"]: row for row in national_rows}
    monthly = defaultdict(
        lambda: {
            "footprint_pixels": 0,
            "land01_all_pixels": 0,
            "water23_all_pixels": 0,
            "coastal5_all_pixels": 0,
            "unknown_lwm_all_pixels": 0,
            "qa0_valid_radiance": 0,
            "qa0_valid_land01": 0,
            "qa0_valid_water23": 0,
            "qa0_valid_coastal5": 0,
            "qa0_valid_unknown_lwm": 0,
        }
    )
    governorates = defaultdict(
        lambda: {
            "adm1_pcode": "",
            "governorate_en": "",
            "months": 0,
            "footprint_pixels": 0,
            "coastal5_all_pixels": 0,
            "qa0_valid_coastal5": 0,
        }
    )
    errors = []

    for row in qa_rows:
        month = row["month"]
        pcode = row["adm1_pcode"]
        values = {
            key: int(row[key])
            for key in (
                "footprint_pixels",
                "land01_all_pixels",
                "water23_all_pixels",
                "coastal5_all_pixels",
                "unknown_lwm_all_pixels",
                "qa0_valid_radiance",
                "qa0_valid_land01",
                "qa0_valid_water23",
                "qa0_valid_coastal5",
                "qa0_valid_unknown_lwm",
            )
        }
        partition = (
            values["land01_all_pixels"]
            + values["water23_all_pixels"]
            + values["coastal5_all_pixels"]
            + values["unknown_lwm_all_pixels"]
        )
        if partition != values["footprint_pixels"]:
            errors.append(
                f"{month}/{pcode}: LWM partition {partition} != footprint {values['footprint_pixels']}"
            )
        qa0_partition = (
            values["qa0_valid_land01"]
            + values["qa0_valid_water23"]
            + values["qa0_valid_coastal5"]
            + values["qa0_valid_unknown_lwm"]
        )
        if qa0_partition != values["qa0_valid_radiance"]:
            errors.append(
                f"{month}/{pcode}: QA0 surface partition {qa0_partition} != QA0 valid radiance {values['qa0_valid_radiance']}"
            )

        for key, value in values.items():
            monthly[month][key] += value
        gov = governorates[pcode]
        gov["adm1_pcode"] = pcode
        gov["governorate_en"] = row["governorate_en"]
        gov["months"] += 1
        gov["footprint_pixels"] += values["footprint_pixels"]
        gov["coastal5_all_pixels"] += values["coastal5_all_pixels"]
        gov["qa0_valid_coastal5"] += values["qa0_valid_coastal5"]

    monthly_checks = []
    for month, sums in sorted(monthly.items()):
        national = national_map.get(month)
        if national is None:
            errors.append(f"{month}: missing national raw-summary row")
            continue
        checks = {
            "footprint_pixels": sums["footprint_pixels"]
            == int(national["footprint_pixels"]),
            "land01_all_pixels": sums["land01_all_pixels"]
            == (
                int(national["lwm_class_0_land_desert_count"])
                + int(national["lwm_class_1_land_no_desert_count"])
            ),
            "water23_all_pixels": sums["water23_all_pixels"]
            == (
                int(national["lwm_class_2_inland_water_count"])
                + int(national["lwm_class_3_sea_water_count"])
            ),
            "coastal5_all_pixels": sums["coastal5_all_pixels"]
            == int(national["lwm_class_5_coastal_count"]),
            "unknown_lwm_all_pixels": sums["unknown_lwm_all_pixels"]
            == (
                int(national["lwm_class_255_fill_count"])
                + int(national["lwm_unrecognized_count"])
            ),
        }
        for field, passed in checks.items():
            if not passed:
                errors.append(f"{month}: national reconciliation failed for {field}")
        monthly_checks.append(
            {
                "month": month,
                "coastal5_all_pixels": sums["coastal5_all_pixels"],
                "coastal5_share_of_footprint_pct": 100
                * sums["coastal5_all_pixels"]
                / sums["footprint_pixels"],
                "checks": checks,
            }
        )

    gov_rows = []
    for gov in sorted(governorates.values(), key=lambda item: item["adm1_pcode"]):
        gov_rows.append(
            {
                **gov,
                "coastal5_share_of_footprint_pct": (
                    100 * gov["coastal5_all_pixels"] / gov["footprint_pixels"]
                    if gov["footprint_pixels"]
                    else None
                ),
                "qa0_coastal5_share_of_qa0_valid_pct": (
                    100
                    * gov["qa0_valid_coastal5"]
                    / sum(
                        int(row["qa0_valid_radiance"])
                        for row in qa_rows
                        if row["adm1_pcode"] == gov["adm1_pcode"]
                    )
                    if gov["months"]
                    else None
                ),
            }
        )
    with OUT_GOV.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(gov_rows[0]))
        writer.writeheader()
        writer.writerows(gov_rows)

    total_footprint = sum(item["footprint_pixels"] for item in monthly.values())
    total_coastal = sum(item["coastal5_all_pixels"] for item in monthly.values())
    total_land = sum(item["land01_all_pixels"] for item in monthly.values())
    total_water = sum(item["water23_all_pixels"] for item in monthly.values())
    total_unknown = sum(item["unknown_lwm_all_pixels"] for item in monthly.values())
    result = {
        "audit": "VNP46A3 C2.0 Land_Water_Mask class-5 semantics and reconciliation",
        "official_class_5_meaning": "Coastal",
        "official_source": "NASA Black Marble Collection 2.0 User Guide, Land_Water_Mask Description",
        "period": [qa_rows[0]["month"], qa_rows[-1]["month"]],
        "months": len(monthly),
        "governorates": len(governorates),
        "governorate_month_rows": len(qa_rows),
        "total_footprint_pixel_months": total_footprint,
        "class5_coastal_pixel_months": total_coastal,
        "class5_share_of_footprint_pct": 100 * total_coastal / total_footprint,
        "land01_pixel_months": total_land,
        "water23_pixel_months": total_water,
        "unknown_including_fill_pixel_months": total_unknown,
        "class5_treatment": "Preserved as a separate coastal class; excluded from land (0/1) and water (2/3) populations; included as a known documented surface class, not as unknown.",
        "partition_checks": {
            "governorate_month_surface_partition_errors": sum(
                "LWM partition" in error for error in errors
            ),
            "governorate_month_qa0_partition_errors": sum(
                "QA0 surface partition" in error for error in errors
            ),
            "national_month_reconciliation_checks": len(monthly_checks) * 5,
            "national_month_reconciliation_errors": sum(
                not passed
                for month in monthly_checks
                for passed in month["checks"].values()
            ),
        },
        "monthly_class5": monthly_checks,
        "errors": errors,
        "error_count": len(errors),
        "passed": not errors,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
        "outputs": [
            str(OUT_JSON.relative_to(ROOT)),
            str(OUT_GOV.relative_to(ROOT)),
        ],
    }
    OUT_JSON.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "passed": result["passed"],
                "months": result["months"],
                "governorate_month_rows": result["governorate_month_rows"],
                "class5_coastal_pixel_months": total_coastal,
                "class5_share_of_footprint_pct": result[
                    "class5_share_of_footprint_pct"
                ],
                "error_count": result["error_count"],
                "outputs": result["outputs"],
            },
            indent=2,
        )
    )
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
