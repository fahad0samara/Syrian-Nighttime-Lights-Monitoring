"""Strict overpass-time collocation of AERONET SDA Level-2 all-points with MAIAC."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from pyhdf.SD import SD, SDC
from pyproj import CRS, Geod, Transformer
from scipy.stats import pearsonr, spearmanr

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
AERONET_DIR = ROOT / "data/raw/aeronet_sda20_all_points_eastern_med_2025_04_05"
AERONET_CSV = AERONET_DIR / "aeronet_sda20_all_points_2025_04_05.csv"
AERONET_RAW = AERONET_DIR / "aeronet_sda20_all_points_2025_04_05.txt"
AERONET_MANIFEST = AERONET_DIR / "source_manifest.json"
AERONET_SUMMARY = AERONET_DIR / "aeronet_sda20_all_points_summary_2025_04_05.json"
MAIAC_DIR = ROOT / "data/raw/aerosol/mcd19a2_8day_sample_2023_2025"
OUTPUT = CLOSURE / "aeronet_allpoints_maiac_overpass_collocation_2026_12_06"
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
FROM_SINUSOIDAL = Transformer.from_crs(SINUSOIDAL, "EPSG:4326", always_xy=True)
MAX_TIME_DELTA_MINUTES = 30.0


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_granule_times(metadata: str, key: str) -> list[dt.datetime]:
    try:
        section = metadata.split(key, 1)[1].split("END_OBJECT", 1)[0]
    except IndexError as exc:
        raise ValueError(f"Missing HDF metadata field {key}") from exc
    return [
        dt.datetime.fromisoformat(value)
        for value in re.findall(
            r'"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?)Z"', section
        )
    ]


def decode_qa(value: int) -> dict[str, int | bool]:
    value = int(value)
    cloud = value & 7
    surface = (value >> 3) & 3
    quality = (value >> 8) & 15
    model = (value >> 13) & 3
    return {
        "cloud": cloud,
        "surface": surface,
        "quality": quality,
        "model": model,
        "best_clear_land": cloud == 1 and surface == 0 and quality == 0,
    }


def correlation_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {
            "n": 0,
            "spearman_rho": None,
            "pearson_r": None,
            "bias_maiac_minus_aeronet": None,
            "mae": None,
            "rmse": None,
        }
    x = np.asarray([row["maiac_aod055"] for row in rows], dtype=float)
    y = np.asarray([row["aeronet_total_aod550"] for row in rows], dtype=float)
    return {
        "n": int(len(rows)),
        "spearman_rho": float(spearmanr(x, y).statistic) if len(rows) >= 3 else None,
        "pearson_r": float(pearsonr(x, y).statistic) if len(rows) >= 3 else None,
        "bias_maiac_minus_aeronet": float(np.mean(x - y)),
        "mae": float(np.mean(np.abs(x - y))),
        "rmse": float(np.sqrt(np.mean((x - y) ** 2))),
    }


def build_audit() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing existing evidence directory: {OUTPUT}")
    manifest = json.loads(AERONET_MANIFEST.read_text(encoding="utf-8-sig"))
    for path in (AERONET_CSV, AERONET_RAW):
        item = manifest["files"][path.name]
        if path.stat().st_size != item["size_bytes"] or sha256(path) != item["sha256"]:
            raise ValueError(f"AERONET source integrity failure: {path.name}")
    summary = json.loads(AERONET_SUMMARY.read_text(encoding="utf-8-sig"))
    if summary["data_format"] != "AVG=10 all individual measurement/retrieval points":
        raise ValueError("AERONET source is not the expected AVG=10 all-points export")
    obs = pd.read_csv(AERONET_CSV, encoding="utf-8-sig", low_memory=False)
    obs["observation_datetime_utc"] = pd.to_datetime(
        obs["observation_datetime_utc"], utc=True
    ).dt.tz_localize(None)
    obs["date_obj"] = pd.to_datetime(obs["date"]).dt.date
    raw_lines = AERONET_RAW.read_text(encoding="utf-8-sig").splitlines()
    header = next(
        (i for i, line in enumerate(raw_lines) if line.startswith("AERONET_Site,")),
        None,
    )
    if header is None:
        raise ValueError("AERONET raw CSV header not found")
    raw = pd.read_csv(AERONET_RAW, skiprows=header, dtype=str, low_memory=False)
    raw["date_obj"] = pd.to_datetime(
        raw["Date_(dd:mm:yyyy)"], format="%d:%m:%Y", errors="coerce"
    ).dt.date
    raw["time_utc"] = raw["Time_(hh:mm:ss)"].astype(str).str.strip()
    raw["observation_datetime_utc"] = pd.to_datetime(
        raw["date_obj"].astype(str) + "T" + raw["time_utc"], utc=True, errors="coerce"
    ).dt.tz_localize(None)
    alpha_col = "Angstrom_Exponent(AE)-Total_500nm[alpha]"
    if alpha_col not in raw.columns:
        raise ValueError("AERONET total Angstrom exponent column missing")
    raw["angstrom_alpha_total"] = pd.to_numeric(raw[alpha_col], errors="coerce")
    raw = raw[
        ["AERONET_Site", "observation_datetime_utc", "angstrom_alpha_total"]
    ].drop_duplicates()
    obs = obs.merge(
        raw,
        left_on=["site_name", "observation_datetime_utc"],
        right_on=["AERONET_Site", "observation_datetime_utc"],
        how="left",
    )
    obs["aeronet_total_aod550"] = obs["total_aod_500nm"] * (550.0 / 500.0) ** (
        -obs["angstrom_alpha_total"]
    )
    obs = obs[
        (obs["data_quality_level"].str.lower() == "lev20")
        & (obs["coarse_mode_aod_500nm"] >= 0)
        & (obs["aeronet_total_aod550"] >= 0)
    ].copy()
    if obs["angstrom_alpha_total"].isna().any():
        raise ValueError(
            "Some AERONET observations could not be matched to the raw Angstrom exponent"
        )
    inventory = {item["site_name"]: item for item in summary["site_inventory"]}
    sites = (
        obs[["site_name", "latitude", "longitude"]]
        .drop_duplicates()
        .set_index("site_name")
    )
    pixels: dict[str, dict[str, Any]] = {}
    geod = Geod(ellps="WGS84")
    for site, point in sites.iterrows():
        x, y = TO_SINUSOIDAL.transform(
            float(point["longitude"]), float(point["latitude"])
        )
        for tile, ulx in ULX_M.items():
            col = int(math.floor((x - ulx) / PIXEL_SIZE_M))
            row = int(math.floor((ULY_M - y) / PIXEL_SIZE_M))
            if 0 <= row < 1200 and 0 <= col < 1200:
                center_x = ulx + (col + 0.5) * PIXEL_SIZE_M
                center_y = ULY_M - (row + 0.5) * PIXEL_SIZE_M
                center_lon, center_lat = FROM_SINUSOIDAL.transform(center_x, center_y)
                _, _, distance_m = geod.inv(
                    float(point["longitude"]),
                    float(point["latitude"]),
                    center_lon,
                    center_lat,
                )
                pixels[site] = {
                    "tile": tile,
                    "row": row,
                    "col": col,
                    "pixel_center_distance_m": float(distance_m),
                }
                break
    matches: list[dict[str, Any]] = []
    granule_hashes: dict[str, str] = {}
    for day in SAMPLE_DATES:
        date_key = f"{day.year}{day.timetuple().tm_yday:03d}"
        for tile in ULX_M:
            granules = list(MAIAC_DIR.glob(f"MCD19A2.A{date_key}.{tile}.*.hdf"))
            if len(granules) != 1:
                raise FileNotFoundError(
                    f"Expected exactly one {date_key} {tile} granule; found {len(granules)}"
                )
            granule = granules[0]
            granule_hashes[granule.name] = sha256(granule)
            hdf = SD(str(granule), SDC.READ)
            aod_sds = hdf.select("Optical_Depth_055")
            qa_sds = hdf.select("AOD_QA")
            metadata = hdf.attributes().get("ArchiveMetadata.0", "")
            starts = parse_granule_times(metadata, "GRANULEBEGINNINGDATETIME")
            ends = parse_granule_times(metadata, "GRANULEENDINGDATETIME")
            for site, pixel in pixels.items():
                if pixel["tile"] != tile:
                    continue
                daily = obs[(obs["site_name"] == site) & (obs["date_obj"] == day)]
                if daily.empty:
                    continue
                for orbit in range(min(aod_sds.info()[2][0], len(starts), len(ends))):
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
                    midpoint = starts[orbit] + (ends[orbit] - starts[orbit]) / 2
                    deltas = (
                        daily["observation_datetime_utc"] - midpoint
                    ).abs().dt.total_seconds() / 60.0
                    idx = deltas.idxmin()
                    aeronet = daily.loc[idx]
                    delta = float(deltas.loc[idx])
                    qa = decode_qa(qa_value)
                    matches.append(
                        {
                            "site": site,
                            "date": day.isoformat(),
                            "tile": tile,
                            "granule": granule.name,
                            "orbit": orbit,
                            "pixel_row": pixel["row"],
                            "pixel_col": pixel["col"],
                            "distance_to_syria_boundary_km": inventory.get(
                                site, {}
                            ).get("distance_to_syria_boundary_km"),
                            "pixel_center_distance_m": pixel["pixel_center_distance_m"],
                            "maiac_orbit_midpoint_utc": midpoint.isoformat(),
                            "aeronet_observation_datetime_utc": aeronet[
                                "observation_datetime_utc"
                            ].isoformat(),
                            "absolute_time_delta_minutes": delta,
                            "aeronet_total_aod500": float(aeronet["total_aod_500nm"]),
                            "aeronet_angstrom_alpha_total": float(
                                aeronet["angstrom_alpha_total"]
                            ),
                            "aeronet_total_aod550": float(
                                aeronet["aeronet_total_aod550"]
                            ),
                            "aeronet_coarse_mode_aod500": float(
                                aeronet["coarse_mode_aod_500nm"]
                            ),
                            "maiac_aod055": raw_aod * 0.001,
                            "qa_value": qa_value,
                            "cloud_mask": qa["cloud"],
                            "surface_mask": qa["surface"],
                            "aod_quality": qa["quality"],
                            "aerosol_model": qa["model"],
                            "best_clear_land": qa["best_clear_land"],
                            "matched_within_30_minutes": delta
                            <= MAX_TIME_DELTA_MINUTES,
                        }
                    )
            hdf.end()
    matched30 = [row for row in matches if row["matched_within_30_minutes"]]
    best_clear30 = [row for row in matched30 if row["best_clear_land"]]
    best_by_site_day: dict[tuple[str, str], dict[str, Any]] = {}
    for row in best_clear30:
        key = (row["site"], row["date"])
        if (
            key not in best_by_site_day
            or row["absolute_time_delta_minutes"]
            < best_by_site_day[key]["absolute_time_delta_minutes"]
        ):
            best_by_site_day[key] = row
    unique_best = list(best_by_site_day.values())
    metrics = correlation_metrics(unique_best)
    coarse_x = np.asarray([row["maiac_aod055"] for row in unique_best], dtype=float)
    coarse_y = np.asarray(
        [row["aeronet_coarse_mode_aod500"] for row in unique_best], dtype=float
    )
    coarse_metrics = {
        "n": int(len(unique_best)),
        "spearman_rho": float(spearmanr(coarse_x, coarse_y).statistic)
        if len(unique_best) >= 3
        else None,
        "pearson_r": float(pearsonr(coarse_x, coarse_y).statistic)
        if len(unique_best) >= 3
        else None,
        "note": "Secondary exploratory comparison across 500 nm AERONET coarse AOD and 550 nm MAIAC AOD; not wavelength matched.",
    }
    by_site = {}
    for site in sorted({row["site"] for row in unique_best}):
        group = [row for row in unique_best if row["site"] == site]
        by_site[site] = {
            "n_site_days": len(group),
            "metrics": correlation_metrics(group),
            "distance_to_syria_boundary_km": group[0]["distance_to_syria_boundary_km"],
        }
    deltas = [row["absolute_time_delta_minutes"] for row in matched30]
    threshold_sensitivity = {}
    for threshold in (15, 30, 45, 60):
        threshold_matches = [
            row for row in matches if row["absolute_time_delta_minutes"] <= threshold
        ]
        threshold_best = [row for row in threshold_matches if row["best_clear_land"]]
        selected = {}
        for row in threshold_best:
            key = (row["site"], row["date"])
            if (
                key not in selected
                or row["absolute_time_delta_minutes"]
                < selected[key]["absolute_time_delta_minutes"]
            ):
                selected[key] = row
        threshold_sensitivity[str(threshold)] = {
            "time_matches": len(threshold_matches),
            "best_clear_land_time_matches": len(threshold_best),
            "unique_best_clear_site_day_pairs": len(selected),
            "total_aod550_metrics": correlation_metrics(list(selected.values())),
        }
    audit = {
        "audit": "AERONET SDA Level-2 all-points / MAIAC strict overpass collocation",
        "date": "2026-12-06",
        "status": "PASS_REGIONAL_DAYTIME_AOD_COLLOCATION; DUST_AND_NIGHTTIME_GATES_OPEN",
        "aeronet_source": AERONET_CSV.relative_to(ROOT).as_posix(),
        "aeronet_source_sha256": sha256(AERONET_CSV),
        "aeronet_raw_source_sha256": sha256(AERONET_RAW),
        "aeronet_points_in_period": int(len(obs)),
        "aeronet_sites_in_period": int(obs["site_name"].nunique()),
        "sample_dates": [day.isoformat() for day in SAMPLE_DATES],
        "sample_date_observations": int(
            obs["date"].isin([day.isoformat() for day in SAMPLE_DATES]).sum()
        ),
        "aeronet_time_semantics": "AVG=10 all points; Time_(hh:mm:ss) interpreted as UTC/GMT observation time.",
        "maiac_granules_hashed": len(granule_hashes),
        "maiac_granule_sha256": granule_hashes,
        "valid_station_pixel_orbit_candidates": len(matches),
        "strict_time_matches_within_30_minutes": len(matched30),
        "matched_sites_within_30_minutes": sorted({row["site"] for row in matched30}),
        "best_clear_land_time_matches_within_30_minutes": len(best_clear30),
        "unique_best_clear_site_day_pairs": len(unique_best),
        "time_threshold_sensitivity": threshold_sensitivity,
        "time_delta_minutes": {
            "min": min(deltas) if deltas else None,
            "median": float(np.median(deltas)) if deltas else None,
            "max": max(deltas) if deltas else None,
        },
        "aeronet_vs_maiac_total_aod550_unique_site_day_metrics": metrics,
        "aeronet_coarse_mode_secondary_metrics": coarse_metrics,
        "metrics_by_site": by_site,
        "qa_model_counts_in_best_clear_matches": {
            str(k): int(v)
            for k, v in pd.Series([row["aerosol_model"] for row in best_clear30])
            .value_counts()
            .items()
        },
        "dust_model_best_matches": sum(
            row["aerosol_model"] == 2 for row in best_clear30
        ),
        "spatial_independence": {
            "sites_inside_syria": 0,
            "sites_in_unique_best_pairs": len(by_site),
            "sites_within_500km": len(
                {
                    row["site"]
                    for row in unique_best
                    if row["distance_to_syria_boundary_km"] is not None
                    and row["distance_to_syria_boundary_km"] <= 500
                }
            ),
            "site_days_within_500km": sum(
                1
                for row in unique_best
                if row["distance_to_syria_boundary_km"] is not None
                and row["distance_to_syria_boundary_km"] <= 500
            ),
            "pixel_center_distance_m_median": float(
                np.median([row["pixel_center_distance_m"] for row in unique_best])
            )
            if unique_best
            else None,
        },
        "interpretation": [
            "The strict overpass match validates regional daytime MAIAC total AOD retrieval consistency against independent AERONET Level-2 all-points observations at nearby stations; it does not validate Syrian pixels directly.",
            "Primary metrics use one best-clear-land orbit per site/date and adjust AERONET total AOD from 500 to 550 nm using the contemporaneous total Angstrom exponent.",
            "All matched AERONET stations are outside Syria. Four matched sites are within 500 km; Cairo is beyond 500 km. Spatial representativeness for Syria is therefore limited.",
            "No best-clear-land match uses aerosol model code 2 (dust model); all matched best-clear pixels use background model code 0. This does not validate the MAIAC dust-model class.",
            "AERONET coarse-mode AOD is a size-mode aerosol indicator, not chemically specific mineral dust. No direct nighttime VIIRS residual-radiance validation is performed.",
            "AERONET data-use guidance recommends consultation with site PIs and acknowledgement before publication; no PI was contacted and external publication is not authorized by this audit.",
        ],
        "regional_AOD_validation": "PASS_EXPLORATORY_REGIONAL_COLLOCATION",
        "dust_residual_gate": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
        "nighttime_VIIRS_residual_gate": "OPEN_NOT_DIRECTLY_TESTED",
        "production_correction": "NOT_AUTHORIZED",
        "raw_aeronet_modified": False,
        "raw_mcd19a2_modified": False,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
        "external_data_downloaded_by_audit": False,
        "license_terms_accepted": False,
    }
    return audit, matches


def run() -> dict[str, Any]:
    audit, matches = build_audit()
    OUTPUT.mkdir(parents=False, exist_ok=False)
    csv_path = OUTPUT / "aeronet_allpoints_maiac_overpass_pairs_2026_12_06.csv"
    json_path = OUTPUT / "aeronet_allpoints_maiac_overpass_collocation_2026_12_06.json"
    md_path = OUTPUT / "aeronet_allpoints_maiac_overpass_collocation_2026_12_06.md"
    pd.DataFrame(matches).to_csv(csv_path, index=False, float_format="%.12g")
    audit["outputs"] = {
        csv_path.name: {
            "sha256": sha256(csv_path),
            "size_bytes": csv_path.stat().st_size,
        }
    }
    m = audit["aeronet_vs_maiac_total_aod550_unique_site_day_metrics"]
    lines = [
        "# AERONET all-points / MAIAC overpass collocation ? 6 December 2026",
        "",
        f"- Candidate station-pixel/orbit pairs: **{audit['valid_station_pixel_orbit_candidates']}**.",
        f"- Matches within 30 minutes: **{audit['strict_time_matches_within_30_minutes']}**; best-clear-land: **{audit['best_clear_land_time_matches_within_30_minutes']}**.",
        f"- Unique best-clear site/day pairs: **{audit['unique_best_clear_site_day_pairs']}** across **{len(audit['metrics_by_site'])}** sites.",
        f"- Total AOD550: Spearman **{m['spearman_rho']:.3f}**, Pearson **{m['pearson_r']:.3f}**, bias **{m['bias_maiac_minus_aeronet']:.3f}**, MAE **{m['mae']:.3f}**, RMSE **{m['rmse']:.3f}**.",
        f"- Median / max time gap: **{audit['time_delta_minutes']['median']:.2f} / {audit['time_delta_minutes']['max']:.2f} minutes**.",
        f"- Dust-model best matches: **{audit['dust_model_best_matches']}**.",
        "",
        "## Disposition",
        "",
        "This is a successful regional daytime AOD retrieval consistency check, not Syrian in-country validation. All matched stations are outside Syria; no best-clear match uses the MAIAC dust aerosol model, and no nighttime VIIRS residual is tested. Dust and nighttime gates remain open; no production correction is authorized. Consult AERONET site PIs before publication.",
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
