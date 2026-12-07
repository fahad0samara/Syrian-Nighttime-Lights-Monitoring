from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT / "data/readiness/project_closure_2026_11/"
    "mcd19a2_syria_116date_dust_model_screen_2023_2025_20261207"
)
AERONET = (
    ROOT / "data/readiness/project_closure_2026_11/"
    "aeronet_allpoints_maiac_overpass_collocation_2026_12_06/"
    "aeronet_allpoints_maiac_overpass_pairs_2026_12_06.csv"
)
OUT = (
    ROOT / "data/readiness/project_closure_2026_11/"
    "mcd19a2_syria_116date_dust_event_concentration_20261207"
)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing existing evidence directory: {OUT}")
    daily = read_csv(SOURCE / "mcd19a2_syria_daily_dust_model_screen_116_dates.csv")
    governorates = read_csv(
        SOURCE / "mcd19a2_syria_governorate_dust_model_screen_1624_rows.csv"
    )
    for row in daily:
        for key in (
            "dust_model_best_records",
            "dust_model_valid_records",
            "strict_clear_land_best_records",
            "aod_qa_valid_records",
        ):
            row[key] = int(row[key])
    for row in governorates:
        for key in (
            "dust_model_best_records",
            "dust_model_valid_records",
            "strict_clear_land_best_records",
        ):
            row[key] = int(row[key])
    total_dust = sum(row["dust_model_best_records"] for row in daily)
    total_strict = sum(row["strict_clear_land_best_records"] for row in daily)
    top_dates = sorted(
        daily, key=lambda row: row["dust_model_best_records"], reverse=True
    )
    top_date_rows = []
    for rank, row in enumerate(top_dates, start=1):
        count = row["dust_model_best_records"]
        top_date_rows.append(
            {
                "rank": rank,
                "date": row["date"],
                "dust_model_best_records": count,
                "share_of_all_dust_model_best_pct": 100 * count / total_dust
                if total_dust
                else 0,
                "share_of_strict_best_records_pct": 100
                * count
                / row["strict_clear_land_best_records"]
                if row["strict_clear_land_best_records"]
                else None,
                "dust_model_valid_records": row["dust_model_valid_records"],
            }
        )

    monthly = defaultdict(
        lambda: {
            "periods": 0,
            "dust_best": 0,
            "dust_valid": 0,
            "strict": 0,
            "dates_with_dust": 0,
        }
    )
    for row in daily:
        month = row["date"][:7]
        agg = monthly[month]
        agg["periods"] += 1
        agg["dust_best"] += row["dust_model_best_records"]
        agg["dust_valid"] += row["dust_model_valid_records"]
        agg["strict"] += row["strict_clear_land_best_records"]
        agg["dates_with_dust"] += int(row["dust_model_best_records"] > 0)
    monthly_rows = []
    for month, agg in sorted(monthly.items()):
        monthly_rows.append(
            {
                "month": month,
                "sampled_8day_periods": agg["periods"],
                "dates_with_dust_model_best": agg["dates_with_dust"],
                "dust_model_best_records": agg["dust_best"],
                "dust_model_valid_records": agg["dust_valid"],
                "strict_clear_land_best_records": agg["strict"],
                "dust_best_share_of_strict_pct": 100 * agg["dust_best"] / agg["strict"]
                if agg["strict"]
                else None,
                "share_of_all_dust_model_best_pct": 100 * agg["dust_best"] / total_dust
                if total_dust
                else 0,
            }
        )

    by_governorate = defaultdict(
        lambda: {"periods": 0, "dust_best": 0, "dust_valid": 0, "strict": 0}
    )
    for row in governorates:
        agg = by_governorate[row["governorate_en"]]
        agg["periods"] += 1
        agg["dust_best"] += row["dust_model_best_records"]
        agg["dust_valid"] += row["dust_model_valid_records"]
        agg["strict"] += row["strict_clear_land_best_records"]
    governorate_rows = []
    for name, agg in sorted(
        by_governorate.items(), key=lambda item: item[1]["dust_best"], reverse=True
    ):
        governorate_rows.append(
            {
                "governorate": name,
                "sampled_periods": agg["periods"],
                "dust_model_best_records": agg["dust_best"],
                "dust_model_valid_records": agg["dust_valid"],
                "strict_clear_land_best_records": agg["strict"],
                "dust_best_share_of_strict_pct": 100 * agg["dust_best"] / agg["strict"]
                if agg["strict"]
                else None,
                "share_of_all_dust_model_best_pct": 100 * agg["dust_best"] / total_dust
                if total_dust
                else 0,
            }
        )

    event_date = "2025-04-07"
    event_orbit_path = (
        SOURCE / "mcd19a2_sample_2025_04_07_syria_orbit_governorates_v1.csv"
    )
    event_orbits = read_csv(event_orbit_path)
    orbit_totals = defaultdict(int)
    for row in event_orbits:
        orbit_totals[row["orbit_timestamp"]] += int(row["dust_model_best_records"])
    event_orbit_rows = [
        {"orbit_timestamp": timestamp, "dust_model_best_records": count}
        for timestamp, count in sorted(
            orbit_totals.items(), key=lambda item: item[1], reverse=True
        )
    ]
    event_dust = next(
        row["dust_model_best_records"] for row in daily if row["date"] == event_date
    )
    if sum(row["dust_model_best_records"] for row in event_orbit_rows) != event_dust:
        raise ValueError(
            "2025-04-07 orbit totals do not reconcile to the daily summary"
        )
    positive_orbits = [
        row for row in event_orbit_rows if row["dust_model_best_records"] > 0
    ]
    if (
        len(positive_orbits) != 1
        or positive_orbits[0]["orbit_timestamp"] != "20250970645T"
    ):
        raise ValueError(
            f"Unexpected 2025-04-07 dust-model orbit concentration: {positive_orbits}"
        )

    aeronet_rows = [row for row in read_csv(AERONET) if row["date"] == event_date]
    strict_aeronet = [
        row
        for row in aeronet_rows
        if row["best_clear_land"] == "True"
        and row["matched_within_30_minutes"] == "True"
    ]
    if len(strict_aeronet) != 1:
        raise ValueError(
            f"Expected one strict AERONET match on {event_date}, found {len(strict_aeronet)}"
        )
    a = strict_aeronet[0]
    if a["site"] != "Tel-Aviv_University" or a["aerosol_model"] != "0":
        raise ValueError("Unexpected near-border AERONET match metadata")

    total_top4 = sum(row["dust_model_best_records"] for row in top_dates[:4])
    top_two_governorates = sum(
        row["dust_model_best_records"] for row in governorate_rows[:2]
    )
    event_governorate_rows = [row for row in governorates if row["date"] == event_date]
    event_governorate_rows.sort(
        key=lambda row: row["dust_model_best_records"], reverse=True
    )

    OUT.mkdir(parents=False, exist_ok=False)
    top_path = OUT / "mcd19a2_dust_model_top_116_dates.csv"
    month_path = OUT / "mcd19a2_dust_model_monthly_29_months.csv"
    gov_path = OUT / "mcd19a2_dust_model_governorate_totals_14.csv"
    orbit_path = OUT / "mcd19a2_dust_model_2025_04_07_orbit_concentration.csv"
    write_csv(top_path, top_date_rows)
    write_csv(month_path, monthly_rows)
    write_csv(gov_path, governorate_rows)
    write_csv(orbit_path, event_orbit_rows)

    result = {
        "status": "PASS_EVENT_CONCENTRATION_RECONCILED; DUST_CAUSALITY_NOT_ESTABLISHED",
        "source_screen": "mcd19a2_syria_116date_dust_model_screen_2023_2025_20261207",
        "total_dust_model_best_records": total_dust,
        "total_strict_clear_land_best_records": total_strict,
        "concentration": {
            "top_date": event_date,
            "top_date_records": event_dust,
            "top_date_share_pct": 100 * event_dust / total_dust,
            "top_four_dates": [
                {"date": row["date"], "records": row["dust_model_best_records"]}
                for row in top_dates[:4]
            ],
            "top_four_records": total_top4,
            "top_four_share_pct": 100 * total_top4 / total_dust,
            "top_two_governorates": [
                {
                    "governorate": row["governorate"],
                    "records": int(row["dust_model_best_records"]),
                }
                for row in governorate_rows[:2]
            ],
            "top_two_governorate_records": top_two_governorates,
            "top_two_governorate_share_pct": 100 * top_two_governorates / total_dust,
        },
        "2025_04_07_orbit": {
            "positive_orbit_count": len(positive_orbits),
            "positive_orbit_timestamp": positive_orbits[0]["orbit_timestamp"],
            "positive_orbit_records": positive_orbits[0]["dust_model_best_records"],
            "all_event_dust_labels_in_one_orbit": True,
            "governorates_with_dust_labels": [
                {
                    "governorate": row["governorate_en"],
                    "dust_model_best_records": row["dust_model_best_records"],
                }
                for row in event_governorate_rows
                if row["dust_model_best_records"] > 0
            ],
        },
        "aeronet_same_day_near_border_cross_check": {
            "site": a["site"],
            "site_inside_syria": False,
            "distance_to_syria_boundary_km": float(a["distance_to_syria_boundary_km"]),
            "time_delta_minutes": float(a["absolute_time_delta_minutes"]),
            "aeronet_observation_datetime_utc": a["aeronet_observation_datetime_utc"],
            "maiac_orbit_midpoint_utc": a["maiac_orbit_midpoint_utc"],
            "aeronet_total_aod500": float(a["aeronet_total_aod500"]),
            "aeronet_angstrom_alpha_total": float(a["aeronet_angstrom_alpha_total"]),
            "aeronet_total_aod550_adjusted": float(a["aeronet_total_aod550"]),
            "aeronet_coarse_mode_aod500": float(a["aeronet_coarse_mode_aod500"]),
            "maiac_aod055": float(a["maiac_aod055"]),
            "maiac_aerosol_model_code": int(a["aerosol_model"]),
            "maiac_best_clear_land": True,
            "interpretation": "A near-border AERONET observation shows a coarse-mode-dominated aerosol column at the same daytime overpass, but the station is outside Syria and the collocated MAIAC pixel is classified as background model. Coarse-mode AOD is not chemically specific to mineral dust.",
        },
        "limitations": [
            "The 2025-04-07 spike is a single 8-day-product sample start date and all dust labels occur in one daytime orbit.",
            "AERONET cross-check is one station outside Syria, about 100.6 km from the boundary; it is not direct validation of dust labels inside Syria.",
            "AERONET coarse-mode AOD is a particle-size indicator, not chemical proof of mineral dust.",
            "MAIAC aerosol-model bits are algorithmic classifications, not independent dust ground truth.",
            "No nighttime VIIRS residual attribution or causal effect is established.",
        ],
        "disposition": "The expanded screen is highly concentrated in a few periods and governorates. Retain the 2025-04-07 event as a candidate regional coarse-aerosol episode for future independent checking; keep the dust-residual gate open and apply no correction.",
        "production_outputs_modified": False,
        "correction_applied": False,
    }
    note = [
        "# MAIAC dust-model event concentration and near-border cross-check",
        "",
        f"- Total strict best-quality MAIAC dust-model labels across 116 sampled periods: **{total_dust:,}**",
        f"- {event_date} contributes **{event_dust:,} ({100 * event_dust / total_dust:.1f}%)** of all such labels.",
        f"- The four highest dates contribute **{total_top4:,} ({100 * total_top4 / total_dust:.1f}%)**.",
        f"- Rural Damascus and Homs together contribute **{top_two_governorates:,} ({100 * top_two_governorates / total_dust:.1f}%)**.",
        "",
        "## 2025-04-07 event",
        "",
        f"All {event_dust:,} best-quality dust-model labels occur in one orbit ({positive_orbits[0]['orbit_timestamp']}, 06:45 UTC) across the two tiles. The largest governorate counts are Rural Damascus and Homs.",
        "",
        "AERONET has one strict same-day overpass match at Tel Aviv University, 100.6 km from the Syrian boundary, 7.43 minutes from the MAIAC orbit midpoint. AERONET reports total AOD at 550 nm of 0.5485 after wavelength adjustment, coarse-mode AOD at 500 nm of 0.4308, and total Angstrom exponent 0.2105. The matched MAIAC pixel has AOD055 0.290 and aerosol-model code 0 (background), not code 2 (dust).",
        "",
        "This is evidence of a coarse-mode-dominated regional aerosol column near Syria on the same day, not chemical confirmation of mineral dust and not direct validation of the MAIAC dust labels inside Syria. The AERONET station is outside Syria.",
        "",
        "## Decision",
        "",
        "Treat 2025-04-07 as a candidate event for targeted independent checking. Do not use the MAIAC dust-model label as ground truth, do not infer a causal effect on nighttime VIIRS residuals, and do not apply a production correction.",
        "",
    ]
    note_path = OUT / "mcd19a2_dust_event_concentration_note.md"
    note_path.write_text("\n".join(note), encoding="utf-8")
    result["outputs"] = {
        path.name: {"size_bytes": path.stat().st_size, "sha256": sha256(path)}
        for path in (top_path, month_path, gov_path, orbit_path, note_path)
    }
    summary_path = OUT / "mcd19a2_dust_event_concentration_summary.json"
    summary_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
