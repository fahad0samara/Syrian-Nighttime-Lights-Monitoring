from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts import audit_mcd19a2_8day_sample as base  # noqa: E402

RAW = ROOT / "data/raw/aerosol/mcd19a2_8day_sample_2023_2025"
OUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/mcd19a2_syria_116date_dust_model_screen_2023_2025_20261207"
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing existing evidence directory: {OUT}")
    granules: dict[str, dict[str, Path]] = {}
    pattern = re.compile(r"^MCD19A2\.A(\d{7})\.(h20v05|h21v05)\.061\..+\.hdf$")
    for path in RAW.glob("MCD19A2.A*.hdf"):
        match = pattern.match(path.name)
        if not match:
            continue
        key, tile = match.groups()
        if tile in granules.setdefault(key, {}):
            raise ValueError(f"Duplicate granule for {key} {tile}")
        granules[key][tile] = path
    if len(granules) != 116:
        raise ValueError(f"Expected 116 sampled periods, found {len(granules)}")
    expected_tiles = {"h20v05", "h21v05"}
    incomplete = {
        key: sorted(expected_tiles - set(value))
        for key, value in granules.items()
        if set(value) != expected_tiles
    }
    if incomplete:
        raise ValueError(f"Incomplete tile pairs: {incomplete}")
    if sum(len(value) for value in granules.values()) != 232:
        raise ValueError("Expected exactly 232 granules")
    OUT.mkdir(parents=False, exist_ok=False)
    base.RAW = RAW
    base.OUT = OUT
    for key in sorted(granules):
        day = dt.datetime.strptime(key, "%Y%j").date()
        base.DATE = day.isoformat()
        base.DATE_DOY = key
        base.main()

    summaries = sorted(OUT.glob("mcd19a2_sample_*_syria_summary_v1.json"))
    if len(summaries) != 116:
        raise ValueError(f"Expected 116 daily summaries, found {len(summaries)}")
    daily_rows = []
    governorate_rows = []
    for path in summaries:
        data = json.loads(path.read_text(encoding="utf-8"))
        day = data["date"]
        strict = int(data["syria_strict_clear_land_best_records"])
        aod_valid = int(data["syria_aod_qa_valid_records"])
        best = int(data["syria_aod_best_quality_records"])
        dust_valid = int(data["syria_dust_model_valid_records"])
        dust_best = int(data["syria_dust_model_best_records"])
        daily_rows.append(
            {
                "date": day,
                "granules": len(data["granules"]),
                "syria_footprint_pixels": data["syria_footprint_pixels"],
                "syria_pixel_orbit_records": data["syria_pixel_orbit_records"],
                "aod_qa_valid_records": aod_valid,
                "aod_best_quality_records": best,
                "strict_clear_land_best_records": strict,
                "dust_model_valid_records": dust_valid,
                "dust_model_best_records": dust_best,
                "dust_model_valid_share_of_aod_valid_pct": 100 * dust_valid / aod_valid
                if aod_valid
                else None,
                "dust_model_best_share_of_strict_pct": 100 * dust_best / strict
                if strict
                else None,
                "background_model_best_records": data[
                    "syria_background_model_best_records"
                ],
                "smoke_model_best_records": data["syria_smoke_model_best_records"],
                "glint_flagged_best_quality_records": data[
                    "syria_glint_flagged_best_quality_records"
                ],
                "source_granule_sha256": ";".join(
                    item["sha256"] for item in data["granules"]
                ),
            }
        )
        gov_path = (
            OUT / f"mcd19a2_sample_{day.replace('-', '_')}_syria_governorates_v1.csv"
        )
        with gov_path.open(encoding="utf-8-sig", newline="") as stream:
            governorate_rows.extend(csv.DictReader(stream))

    daily_rows.sort(key=lambda row: row["date"])
    governorate_rows.sort(key=lambda row: (row["date"], row["adm1_pcode"]))
    daily_path = OUT / "mcd19a2_syria_daily_dust_model_screen_116_dates.csv"
    gov_path = OUT / "mcd19a2_syria_governorate_dust_model_screen_1624_rows.csv"
    with daily_path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(daily_rows[0]))
        writer.writeheader()
        writer.writerows(daily_rows)
    with gov_path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(governorate_rows[0]))
        writer.writeheader()
        writer.writerows(governorate_rows)

    totals = {
        key: sum(int(row[key] or 0) for row in daily_rows)
        for key in (
            "syria_pixel_orbit_records",
            "aod_qa_valid_records",
            "aod_best_quality_records",
            "strict_clear_land_best_records",
            "dust_model_valid_records",
            "dust_model_best_records",
            "background_model_best_records",
            "smoke_model_best_records",
            "glint_flagged_best_quality_records",
        )
    }
    summary = {
        "audit": "Read-only 116-period MCD19A2 C6.1 aerosol/dust-model screen over Syria",
        "date": "2026-12-07",
        "status": "PASS_116_PERIOD_232_GRANULE_SCREEN; DUST_CAUSALITY_NOT_ESTABLISHED",
        "sampling": {
            "period": ["2023-01-07", "2025-05-28"],
            "rule": "Four sampled 8-day composite start dates per month (days 7, 14, 21, 28), through May 2025",
            "sampled_periods": len(daily_rows),
            "granules": sum(row["granules"] for row in daily_rows),
            "tiles": ["h20v05", "h21v05"],
            "governorate_date_rows": len(governorate_rows),
            "product_temporal_semantics": "MCD19A2 is an 8-day aerosol product with per-orbit observations; sampled start dates are not daily continuous coverage.",
        },
        "totals": totals,
        "dates_with_any_dust_model_valid_records": sum(
            row["dust_model_valid_records"] > 0 for row in daily_rows
        ),
        "dates_with_any_dust_model_best_records": sum(
            row["dust_model_best_records"] > 0 for row in daily_rows
        ),
        "dates_with_strict_clear_land_best_records": sum(
            row["strict_clear_land_best_records"] > 0 for row in daily_rows
        ),
        "maximum_daily_dust_model_best_records": max(
            row["dust_model_best_records"] for row in daily_rows
        ),
        "median_daily_dust_model_best_share_of_strict_pct": __import__(
            "statistics"
        ).median(row["dust_model_best_share_of_strict_pct"] or 0 for row in daily_rows),
        "evidence_files": {
            daily_path.name: {
                "size_bytes": daily_path.stat().st_size,
                "sha256": sha256(daily_path),
            },
            gov_path.name: {
                "size_bytes": gov_path.stat().st_size,
                "sha256": sha256(gov_path),
            },
        },
        "limitations": [
            "MCD19A2 aerosol model bits are algorithmic regional aerosol-model classifications, not independent mineral-dust ground truth.",
            "The four monthly samples are 8-day product start dates, not daily coverage.",
            "MAIAC is a daytime aerosol retrieval; it does not directly measure the aerosol optical path at the nighttime VIIRS observation.",
            "No collocated, independently verified dust-specific reference is available inside Syria in the local archive.",
            "AERONET near-border and regional overpass checks validate total AOD consistency, not the MAIAC dust class or nighttime VIIRS residual attribution.",
            "No causal estimate of dust impact on NOAA-20 minus Suomi-NPP radiance is made.",
        ],
        "disposition": "Retain as a broader descriptive dust-model screen only. Keep the independent dust-residual validation gate open and do not apply a production correction.",
        "raw_files_modified": False,
        "production_outputs_modified": False,
        "correction_applied": False,
    }
    summary_path = OUT / "mcd19a2_syria_116date_dust_model_screen_summary.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    readme = [
        "# Syria MCD19A2 116-period dust-model screen",
        "",
        f"- Sampled 8-day periods: **{len(daily_rows)}**",
        f"- Granules: **{sum(row['granules'] for row in daily_rows)}**",
        f"- Governorate-period rows: **{len(governorate_rows)}**",
        f"- Dust-model valid pixel-orbit records: **{totals['dust_model_valid_records']:,}**",
        f"- Dust-model best-quality pixel-orbit records: **{totals['dust_model_best_records']:,}**",
        "",
        "This is a descriptive screen of MAIAC algorithm classifications. It is not independent confirmation of mineral dust and does not establish a causal effect on nighttime VIIRS platform residuals.",
        "",
        "No raw aerosol granules or production outputs were modified. No correction was applied.",
        "",
    ]
    readme_path = OUT / "README.md"
    readme_path.write_text("\n".join(readme), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": summary["status"],
                "sampled_periods": len(daily_rows),
                "granules": sum(row["granules"] for row in daily_rows),
                "governorate_date_rows": len(governorate_rows),
                "totals": totals,
                "dates_with_dust_model_best": summary[
                    "dates_with_any_dust_model_best_records"
                ],
                "output_directory": str(OUT.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
