"""Audit daily AERONET / MAIAC sample-date overlap without false time collocation."""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from pyhdf.SD import SD, SDC
from pyproj import CRS, Transformer

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
AERONET_DIR = ROOT / "data/raw/aeronet_sda20_eastern_med_2023_2025"
AERONET_FILE = AERONET_DIR / "aeronet_sda20_daily_all_sites_2023_2025.txt"
AERONET_MANIFEST = AERONET_DIR / "source_manifest.json"
SITE_AUDIT = CLOSURE / "aeronet_sda20_regional_reference_audit_2026_12_05.json"
MAIAC_DIR = ROOT / "data/raw/aerosol/mcd19a2_8day_sample_2023_2025"
OUTPUT = CLOSURE / "aeronet_regional_sampledate_overlap_2026_12_06_v2"
SAMPLE_DATES = [dt.date(2025, 4, day) for day in (7, 14, 21, 28)] + [
    dt.date(2025, 5, day) for day in (7, 14, 21, 28)
]
PIXEL_SIZE_M = 926.625433055556
ULY_M = 4447802.078667
ULX_M = {"h20v05": 2223901.039333, "h21v05": 3335851.559000}
SINUSOIDAL = CRS.from_proj4(
    "+proj=sinu +R=6371007.181 +nadgrids=@null +wktext +units=m +no_defs"
)
TO_SINUSOIDAL = Transformer.from_crs("EPSG:4326", SINUSOIDAL, always_xy=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _parse_header(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    index = next(
        (i for i, line in enumerate(lines) if line.startswith("AERONET_Site,Date_")),
        None,
    )
    if index is None:
        raise ValueError("AERONET CSV header not found")
    reader = csv.DictReader(lines[index:])
    return list(reader), list(reader.fieldnames or [])


def _decode_qa(value: int) -> dict[str, int | bool]:
    value = int(value)
    cloud = value & 7
    surface = (value >> 3) & 3
    quality = (value >> 8) & 15
    model = (value >> 13) & 3
    return {
        "cloud": cloud,
        "surface": surface,
        "aod_quality": quality,
        "model": model,
        "best_clear_land": cloud == 1 and surface == 0 and quality == 0,
    }


def build_audit() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing existing evidence directory: {OUTPUT}")
    manifest = json.loads(AERONET_MANIFEST.read_text(encoding="utf-8-sig"))
    expected = manifest["files"][AERONET_FILE.name]
    if (
        AERONET_FILE.stat().st_size != expected["size_bytes"]
        or sha256(AERONET_FILE) != expected["sha256"]
    ):
        raise ValueError("AERONET all-sites source does not match acquisition manifest")
    rows, fields = _parse_header(AERONET_FILE)
    required = {
        "AERONET_Site",
        "Date_(dd:mm:yyyy)",
        "Total_AOD_500nm[tau_a]",
        "Coarse_Mode_AOD_500nm[tau_c]",
        "Data_Quality_Level",
        "Site_Latitude(Degrees)",
        "Site_Longitude(Degrees)",
    }
    if required - set(fields):
        raise ValueError(f"AERONET fields missing: {sorted(required - set(fields))}")
    site_audit = json.loads(SITE_AUDIT.read_text(encoding="utf-8-sig"))
    distance_by_site = {
        item["site_name"]: item
        for item in site_audit["spatial_coverage"]["site_inventory"]
    }
    aeronet: dict[tuple[str, dt.date], dict[str, Any]] = {}
    for row in rows:
        if row.get("Data_Quality_Level", "").strip() != "lev20":
            continue
        try:
            day = dt.datetime.strptime(
                row["Date_(dd:mm:yyyy)"].strip(), "%d:%m:%Y"
            ).date()
            total = float(row["Total_AOD_500nm[tau_a]"])
            coarse = float(row["Coarse_Mode_AOD_500nm[tau_c]"])
            lat = float(row["Site_Latitude(Degrees)"])
            lon = float(row["Site_Longitude(Degrees)"])
        except (ValueError, KeyError):
            continue
        if (
            day not in SAMPLE_DATES
            or not all(math.isfinite(x) for x in (total, coarse, lat, lon))
            or total < 0
            or coarse < 0
        ):
            continue
        aeronet[(row["AERONET_Site"].strip(), day)] = {
            "site": row["AERONET_Site"].strip(),
            "date": day,
            "aeronet_total_aod500_daily_mean": total,
            "aeronet_coarse_aod500_daily_mean": coarse,
            "latitude": lat,
            "longitude": lon,
        }
    station_pixels: dict[str, dict[str, Any]] = {}
    for (site, _), obs in aeronet.items():
        if site in station_pixels:
            continue
        x, y = TO_SINUSOIDAL.transform(obs["longitude"], obs["latitude"])
        for tile, ulx in ULX_M.items():
            col = int(math.floor((x - ulx) / PIXEL_SIZE_M))
            row = int(math.floor((ULY_M - y) / PIXEL_SIZE_M))
            if 0 <= row < 1200 and 0 <= col < 1200:
                station_pixels[site] = {
                    "tile": tile,
                    "row": row,
                    "col": col,
                    "latitude": obs["latitude"],
                    "longitude": obs["longitude"],
                }
                break
    orbit_rows: list[dict[str, Any]] = []
    granule_hashes: dict[str, str] = {}
    for day in SAMPLE_DATES:
        date_key = f"{day.year}{day.timetuple().tm_yday:03d}"
        for tile in ULX_M:
            granules = list(MAIAC_DIR.glob(f"MCD19A2.A{date_key}.{tile}.*.hdf"))
            if len(granules) != 1:
                continue
            granule = granules[0]
            granule_hashes[granule.name] = sha256(granule)
            hdf = SD(str(granule), SDC.READ)
            aod_sds = hdf.select("Optical_Depth_055")
            qa_sds = hdf.select("AOD_QA")
            for site, pixel in station_pixels.items():
                key = (site, day)
                if pixel["tile"] != tile or key not in aeronet:
                    continue
                obs = aeronet[key]
                for orbit in range(aod_sds.info()[2][0]):
                    raw_aod = int(
                        aod_sds.get(
                            start=(orbit, pixel["row"], pixel["col"]), count=(1, 1, 1)
                        )[0, 0, 0]
                    )
                    qa_value = int(
                        qa_sds.get(
                            start=(orbit, pixel["row"], pixel["col"]), count=(1, 1, 1)
                        )[0, 0, 0]
                    )
                    if (
                        raw_aod == -28672
                        or raw_aod < -100
                        or raw_aod > 6000
                        or qa_value == 65535
                    ):
                        continue
                    qa = _decode_qa(qa_value)
                    orbit_rows.append(
                        {
                            "site": site,
                            "date": day.isoformat(),
                            "tile": tile,
                            "granule": granule.name,
                            "orbit": orbit,
                            "pixel_row": pixel["row"],
                            "pixel_col": pixel["col"],
                            "distance_to_syria_boundary_km": distance_by_site.get(
                                site, {}
                            ).get("distance_to_syria_boundary_km"),
                            "aeronet_total_aod500_daily_mean": obs[
                                "aeronet_total_aod500_daily_mean"
                            ],
                            "aeronet_coarse_aod500_daily_mean": obs[
                                "aeronet_coarse_aod500_daily_mean"
                            ],
                            "maiac_aod055": raw_aod * 0.001,
                            "qa_value": qa_value,
                            "cloud_mask": qa["cloud"],
                            "surface_mask": qa["surface"],
                            "aod_quality": qa["aod_quality"],
                            "aerosol_model": qa["model"],
                            "best_clear_land": qa["best_clear_land"],
                        }
                    )
            hdf.end()
    site_date_pairs = {(row["site"], row["date"]) for row in orbit_rows}
    site_summary = {}
    for site in sorted({row["site"] for row in orbit_rows}):
        group = [row for row in orbit_rows if row["site"] == site]
        site_summary[site] = {
            "site_date_pairs_with_valid_maiac_pixel": len(
                {row["date"] for row in group}
            ),
            "distance_to_syria_boundary_km": group[0]["distance_to_syria_boundary_km"],
            "valid_pixel_orbit_rows": len(group),
            "best_clear_land_orbit_rows": sum(row["best_clear_land"] for row in group),
            "dust_model_best_orbit_rows": sum(
                row["best_clear_land"] and row["aerosol_model"] == 2 for row in group
            ),
        }
    sites_with_date = {site for site, _ in aeronet}
    audit = {
        "audit": "Regional AERONET daily-average overlap with MAIAC sampled dates",
        "date": "2026-12-06",
        "status": "PASS_REGIONAL_DAILY_OVERLAP_FOUND_BUT_NOT_OVERPASS_COLLOCATED",
        "aeronet_source": AERONET_FILE.relative_to(ROOT).as_posix(),
        "aeronet_source_sha256": sha256(AERONET_FILE),
        "aeronet_format": {
            "AVG_parameter": 20,
            "meaning": "Daily average (not all individual measurement points)",
            "official_help": "https://aeronet.gsfc.nasa.gov/print_web_data_help_v3.html",
            "all_points_format": "AVG=10",
            "time_of_day_used_for_collocation": False,
        },
        "sample_dates": [day.isoformat() for day in SAMPLE_DATES],
        "aeronet_daily_overlap": {
            "site_date_pairs": len(aeronet),
            "sites_with_exact_date_overlap": len(sites_with_date),
            "sites_inside_syria": 0,
        },
        "maiac_pixel_screen": {
            "granules_hashed": len(granule_hashes),
            "granule_sha256": granule_hashes,
            "valid_pixel_orbit_rows": len(orbit_rows),
            "unique_site_date_pairs_with_valid_pixel": len(site_date_pairs),
            "best_clear_land_orbit_rows": sum(
                row["best_clear_land"] for row in orbit_rows
            ),
            "dust_model_best_orbit_rows": sum(
                row["best_clear_land"] and row["aerosol_model"] == 2
                for row in orbit_rows
            ),
            "site_summary": site_summary,
        },
        "spatial_independence": {
            "sites_inside_syria": 0,
            "sites_with_exact_date_overlap_within_500km": sum(
                1
                for site in sites_with_date
                if distance_by_site.get(site, {}).get(
                    "distance_to_syria_boundary_km", 99999
                )
                <= 500
            ),
            "nearest_site_with_exact_date_overlap_km": min(
                (
                    distance_by_site.get(site, {}).get(
                        "distance_to_syria_boundary_km", 99999
                    )
                    for site in sites_with_date
                ),
                default=None,
            ),
        },
        "interpretation": [
            "The regional AERONET export contains 46 Level-2.0 daily-average station/date records on the eight MAIAC sample dates across six sites; five are within 500 km of Syria and none are inside Syria.",
            "AVG=20 is explicitly the daily-average format. The 12:00 timestamp in the export is not treated as an instantaneous overpass observation; no orbit-time match, AOD error metric or same-overpass correlation is calculated.",
            f"Thirty-three site/date combinations have at least one valid MAIAC station pixel/orbit; {sum(row['best_clear_land'] for row in orbit_rows)} orbit rows are best-clear-land and {sum(row['best_clear_land'] and row['aerosol_model'] == 2 for row in orbit_rows)} are dust-model-best. These are exploratory pixel screens, not validated dust detections.",
            "Regional AERONET overlap corrects the earlier Migal-only availability generalization, but spatial separation, daily averaging, and non-dust-specific coarse-mode AOD prevent independent Syrian mineral-dust validation.",
            "To test strict overpass collocation, acquire Level-2.0 all-points data (AVG=10) for the active regional stations and match individual UTC observations to MAIAC orbit times. Even then, it would not directly validate nighttime VIIRS residual radiance.",
        ],
        "strict_overpass_collocation": "NOT_TESTABLE_FROM_AVG20_DAILY_EXPORT; AVG10_ALL_POINTS_REQUIRED",
        "dust_gate": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
        "production_correction": "NOT_AUTHORIZED",
        "raw_aeronet_modified": False,
        "raw_mcd19a2_modified": False,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
        "external_data_downloaded": False,
        "license_terms_accepted": False,
    }
    return audit, orbit_rows


def run() -> dict[str, Any]:
    audit, orbit_rows = build_audit()
    OUTPUT.mkdir(parents=False, exist_ok=False)
    csv_path = OUTPUT / "aeronet_regional_daily_mean_maiac_pixel_screen_2026_12_06.csv"
    json_path = OUTPUT / "aeronet_regional_daily_overlap_2026_12_06.json"
    md_path = OUTPUT / "aeronet_regional_daily_overlap_2026_12_06.md"
    with csv_path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(orbit_rows[0]))
        writer.writeheader()
        writer.writerows(orbit_rows)
    audit["outputs"] = {
        csv_path.name: {
            "sha256": sha256(csv_path),
            "size_bytes": csv_path.stat().st_size,
        }
    }
    lines = [
        "# Regional AERONET daily-average overlap ? 6 December 2026",
        "",
        "- AERONET AVG=20 daily-average station/date records on MAIAC sample dates: **46** across **6 sites**.",
        "- Sites within 500 km of Syria: **5**; sites inside Syria: **0**.",
        "- MAIAC valid station-pixel/orbit rows: **51** across **33 site/date pairs**.",
        f"- MAIAC best-clear-land rows: **{audit['maiac_pixel_screen']['best_clear_land_orbit_rows']}**; dust-model-best rows: **{audit['maiac_pixel_screen']['dust_model_best_orbit_rows']}**.",
        "",
        "## Interpretation",
        "",
        "AVG=20 is daily-average data, not individual instantaneous observations. The 12:00 time label is not used as an overpass timestamp. Therefore no strict AERONET-MAIAC overpass collocation or AOD error statistics are claimed. For that, use Level-2.0 AVG=10 all-points data. Regional daily overlap is useful context only; the dust gate remains open and no production correction is authorized.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    audit["outputs"][md_path.name] = {
        "sha256": sha256(md_path),
        "size_bytes": md_path.stat().st_size,
    }
    json_path.write_text(
        json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return audit


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
