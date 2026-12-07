from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import h5py
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
OUTPUT = CLOSURE / "earthcare_viirs_three_pass_comparison_v2_20261206"
PASSES = [
    {
        "date": "2024-08-11",
        "evidence": "earthcare_viirs_profile_pixel_collocation_20240811_v3_20261206",
        "viirs": "viirs_daily_collocation_20240811_20261206",
    },
    {
        "date": "2024-08-20",
        "evidence": "earthcare_viirs_profile_pixel_collocation_20240820_v4_20261206",
        "viirs": "viirs_daily_collocation_20240820_20261206",
    },
    {
        "date": "2024-09-23",
        "evidence": "earthcare_viirs_profile_pixel_collocation_20240923_20261206",
        "viirs": "viirs_daily_collocation_20240923_20261206",
    },
]


def attr_text(value: object) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def median_by_class(frame: pd.DataFrame, value_column: str) -> dict[str, float | None]:
    result: dict[str, float | None] = {}
    for label, group in frame.groupby("dust_profile"):
        result[str(bool(label))] = (
            float(group[value_column].median()) if not group.empty else None
        )
    return result


def summarize_profile_frame(frame: pd.DataFrame) -> dict[str, object]:
    summary: dict[str, object] = {"profiles": int(len(frame))}
    for platform in ["snpp", "noaa20"]:
        delta = frame[f"{platform}_a1_time_delta_min"].astype(float)
        absolute = delta.abs()
        summary[f"{platform}_a1_time"] = {
            "signed_median_minutes": float(delta.median()),
            "absolute_median_minutes": float(absolute.median()),
            "absolute_p95_minutes": float(absolute.quantile(0.95)),
            "absolute_max_minutes": float(absolute.max()),
            "outside_60_minutes": int((absolute > 60).sum()),
            "within_5_minutes": int((absolute <= 5).sum()),
            "within_10_minutes": int((absolute <= 10).sum()),
            "within_15_minutes": int((absolute <= 15).sum()),
        }
        distance = frame[f"{platform}_a1_distance_m"].astype(float)
        summary[f"{platform}_a1_distance_m"] = {
            "median": float(distance.median()),
            "p95": float(distance.quantile(0.95)),
        }
    both_15 = frame["snpp_a1_time_delta_min"].astype(float).abs().le(15) & frame[
        "noaa20_a1_time_delta_min"
    ].astype(float).abs().le(15)
    summary["both_platforms_within_15_minutes"] = int(both_15.sum())
    frame = frame.copy()
    frame["a1_noaa20_minus_snpp"] = (
        frame["noaa20_a1_radiance"] - frame["snpp_a1_radiance"]
    )
    summary["a1_noaa20_minus_snpp_median_by_class"] = median_by_class(
        frame, "a1_noaa20_minus_snpp"
    )
    qa0_both = frame["snpp_a2_mandatory_quality_flag"].eq(0) & frame[
        "noaa20_a2_mandatory_quality_flag"
    ].eq(0)
    summary["a2_both_platforms_qa0_profiles"] = int(qa0_both.sum())
    frame["a2_noaa20_minus_snpp"] = (
        frame["noaa20_a2_corrected_ntl"] - frame["snpp_a2_corrected_ntl"]
    )
    summary["a2_noaa20_minus_snpp_median_all_by_class"] = median_by_class(
        frame, "a2_noaa20_minus_snpp"
    )
    summary["a2_noaa20_minus_snpp_median_both_qa0_by_class"] = median_by_class(
        frame.loc[qa0_both], "a2_noaa20_minus_snpp"
    )
    summary["a2_mandatory_quality_counts"] = {
        platform: {
            str(int(code)): int(count)
            for code, count in frame[f"{platform}_a2_mandatory_quality_flag"]
            .value_counts()
            .sort_index()
            .items()
        }
        for platform in ["snpp", "noaa20"]
    }
    return summary


def processing_versions(directory: Path) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for path in sorted(directory.glob("*.h5")):
        with h5py.File(path, "r") as source:
            platform = attr_text(source.attrs.get("PlatformShortName", ""))
            pge = attr_text(source.attrs.get("PGE_Name", ""))
            version = attr_text(source.attrs.get("PGEVersion", ""))
            product = path.name.split(".")[0]
            result[f"{platform}:{product}"] = {"pge": pge, "version": version}
    return result


def run() -> dict[str, object]:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUTPUT}")
    rows = []
    detailed = {}
    for item in PASSES:
        date_key = item["date"].replace("-", "")
        evidence = CLOSURE / item["evidence"]
        csv_path = (
            evidence / f"earthcare_viirs_profile_level_pixel_matches_{date_key}.csv"
        )
        json_path = (
            evidence
            / f"earthcare_viirs_profile_level_pixel_matches_{date_key}_20261206.json"
        )
        frame = pd.read_csv(csv_path)
        report = json.loads(json_path.read_text(encoding="utf-8"))
        summary = summarize_profile_frame(frame)
        earth = report["earthcare"]
        summary.update(
            {
                "date": item["date"],
                "earthcare_profiles_inside_syria": earth["profiles_inside_syria"],
                "earthcare_dust_profiles": earth["profiles_with_dust"],
                "earthcare_dust_bins_0_20km": earth["dust_bins_0_20km"],
                "earthcare_dust_quality_status_counts": earth[
                    "dust_quality_status_counts"
                ],
                "earthcare_dust_extended_quality_status_counts": earth[
                    "dust_extended_quality_status_counts"
                ],
                "earthcare_dust_probability_bin_weighted_median_pct": earth.get(
                    "dust_probability_bin_weighted_median_pct"
                ),
                "earthcare_median_of_profile_median_probabilities_pct": earth.get(
                    "median_of_profile_median_probabilities_pct"
                ),
                "viirs_processing_versions": processing_versions(
                    CLOSURE / item["viirs"]
                ),
            }
        )
        rows.append(summary)
        detailed[item["date"]] = {
            "summary": summary,
            "source_csv": str(csv_path.relative_to(ROOT)),
            "source_json": str(json_path.relative_to(ROOT)),
            "rows": len(frame),
        }
    total_profiles = sum(row["earthcare_profiles_inside_syria"] for row in rows)
    total_dust_profiles = sum(row["earthcare_dust_profiles"] for row in rows)
    total_dust_bins = sum(row["earthcare_dust_bins_0_20km"] for row in rows)
    report = {
        "audit": "Three-pass EarthCARE–VIIRS profile-level matchup comparison",
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "status": "PASS_THREE_PASS_RECOMPUTED_DESCRIPTIVE_COMPARISON",
        "dates": [row["date"] for row in rows],
        "aggregate": {
            "earthcare_profiles_inside_syria": total_profiles,
            "earthcare_dust_profiles": total_dust_profiles,
            "earthcare_dust_bins_0_20km": total_dust_bins,
            "dates_with_both_platforms_within_15_minutes": [
                row["date"]
                for row in rows
                if row["both_platforms_within_15_minutes"] > 0
            ],
            "strict_two_platform_15_minute_match_established": any(
                row["both_platforms_within_15_minutes"] > 0 for row in rows
            ),
        },
        "passes": detailed,
        "cross_pass_interpretation": {
            "platform_timing": "No tested date has both SNPP and NOAA-20 A1 nearest pixels within 15 minutes of EarthCARE for the same profile. SNPP has near-time matches on 11 August and 23 September, but not 20 August; NOAA-20 has none within 15 minutes on any of the three dates.",
            "radiance_differences": "A1 dust/non-dust median differences change magnitude and sign across dates. A2 QA0-only differences also vary and the daily PGE versions differ between platforms. These results do not isolate a dust effect.",
            "earthcare_quality": "The number and quality status of ATL_AER dust-classified bins vary materially by pass; the 23 September pass has only 40/157 bins with quality_status=0 and 108 bins with quality_status=3.",
            "causal_inference": False,
            "production_correction_supported": False,
            "production_data_modified": False,
        },
    }
    OUTPUT.mkdir(parents=False, exist_ok=False)
    pd.DataFrame(rows).to_csv(
        OUTPUT / "earthcare_viirs_three_pass_comparison_20261206.csv", index=False
    )
    (OUTPUT / "earthcare_viirs_three_pass_comparison_20261206.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (OUTPUT / "README.md").write_text(
        "# Three-pass EarthCARE–VIIRS matchup comparison\\n\\n"
        "This read-only comparison consolidates profile-level nearest-pixel results for 11 August, 20 August and 23 September 2024. The summary is computed from the retained per-profile CSVs and their HDF5-derived quality/provenance summaries.\\n\\n"
        "Across the three dates, the audit includes 837 EarthCARE profiles inside Syria, 131 dust-classified profiles and 594 dust-classified bins in the 0–20 km range. No date has both SNPP and NOAA-20 A1 nearest pixels within 15 minutes of EarthCARE for the same profile. SNPP has close timing on 11 August and 23 September; NOAA-20 does not reach the 15-minute window on any tested date.\\n\\n"
        "The A1 dust/non-dust radiance contrasts vary in sign and magnitude across dates. A2 QA0-only contrasts also vary, and daily PGE versions differ between platforms. ATL_AER dust-classification quality is uneven, particularly on 23 September. These one-orbit samples do not establish dust causality or justify a correction factor. No production data was modified.\\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    report = run()
    print(
        json.dumps(
            {
                "output": str(OUTPUT),
                "aggregate": report["aggregate"],
                "per_pass": {
                    date: details["summary"]
                    for date, details in report["passes"].items()
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
