from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

import geopandas as gpd
import h5py
import numpy as np
import pandas as pd
from shapely import contains_xy

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
EARTHCARE = CLOSURE / "earthcare_atlid_syria_pilot_2026_12_06"
VIIRS = CLOSURE / "viirs_daily_collocation_20240811_20261206"
OUTPUT = CLOSURE / "earthcare_viirs_profile_collocation_20240811_20261206"
BOUNDARIES = ROOT / "data/processed/boundaries/syria_adm.gpkg"
ATL_AER = EARTHCARE / "ECA_EXBA_ATL_AER_2A_20240811T225622Z_20250904T171025Z_01167B.h5"
VIIRS_FILES = sorted(VIIRS.glob("*.h5"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_from_seconds_since_2000(seconds: float) -> str:
    epoch = dt.datetime(2000, 1, 1, tzinfo=dt.timezone.utc)
    return (
        (epoch + dt.timedelta(seconds=float(seconds)))
        .isoformat()
        .replace("+00:00", "Z")
    )


def dust_bin_mask(classification: np.ndarray, height_m: np.ndarray) -> np.ndarray:
    return (
        (classification == 1)
        & np.isfinite(height_m)
        & (height_m >= 0)
        & (height_m <= 20_000)
    )


def summarize_quality(values: np.ndarray) -> dict[str, int]:
    codes, counts = np.unique(values, return_counts=True)
    return {
        str(int(code)): int(count) for code, count in zip(codes, counts, strict=True)
    }


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite evidence directory: {OUTPUT}")
    if len(VIIRS_FILES) != 8:
        raise ValueError(f"Expected 8 VIIRS HDF5 files, found {len(VIIRS_FILES)}")
    boundary = gpd.read_file(BOUNDARIES, layer="adm0_national").to_crs("EPSG:4326")
    geom = boundary.geometry.union_all()
    with h5py.File(ATL_AER, "r") as src:
        science = src["ScienceData"]
        lat = np.asarray(science["latitude"][()], dtype=float)
        lon = np.asarray(science["longitude"][()], dtype=float)
        seconds = np.asarray(science["time"][()], dtype=float)
        classification = np.asarray(science["aerosol_classification"][()])
        height = np.asarray(science["height"][()], dtype=float)
        quality = np.asarray(science["quality_status"][()])
        extended = np.asarray(science["extended_data_quality_status"][()])
        probability = np.asarray(science["aerosol_classification_prob"][()])[:, :, 0]
        inside = contains_xy(geom, lon, lat)
        dust = dust_bin_mask(classification, height) & inside[:, None]
        profile_rows = []
        for idx in np.flatnonzero(inside):
            mask = dust[idx]
            profile_rows.append(
                {
                    "profile_index": int(idx),
                    "latitude": float(lat[idx]),
                    "longitude": float(lon[idx]),
                    "earthcare_utc": utc_from_seconds_since_2000(seconds[idx]),
                    "dust_bin_count_0_20km": int(mask.sum()),
                    "has_dust_classified_bin": bool(mask.any()),
                    "dust_quality_status_0_count": int(
                        ((quality[idx] == 0) & mask).sum()
                    ),
                    "dust_extended_quality_status_0_count": int(
                        ((extended[idx] == 0) & mask).sum()
                    ),
                    "dust_probability_median_pct": float(
                        np.median(probability[idx][mask])
                    )
                    if mask.any()
                    else None,
                }
            )
    frame = pd.DataFrame(profile_rows)
    dust_profiles = frame["has_dust_classified_bin"].to_numpy(dtype=bool)
    dust_bins = dust
    profile_summary = {
        "profiles_inside_syria": int(len(frame)),
        "profiles_with_dust": int(dust_profiles.sum()),
        "dust_bins_0_20km": int(dust_bins.sum()),
        "dust_quality_status_counts": summarize_quality(quality[dust_bins]),
        "dust_extended_data_quality_status_counts": summarize_quality(
            extended[dust_bins]
        ),
        "dust_probability_median_pct": float(np.median(probability[dust_bins])),
    }
    if profile_summary != {
        "profiles_inside_syria": 277,
        "profiles_with_dust": 37,
        "dust_bins_0_20km": 287,
        "dust_quality_status_counts": {"0": 287},
        "dust_extended_data_quality_status_counts": {"0": 287},
        "dust_probability_median_pct": profile_summary["dust_probability_median_pct"],
    }:
        raise ValueError(
            f"ATL_AER revalidation differs from prior profile audit: {profile_summary}"
        )

    file_integrity = []
    for path in [ATL_AER, *VIIRS_FILES]:
        sidecar = Path(str(path) + ".metadata.json")
        if not sidecar.is_file():
            raise FileNotFoundError(f"Missing integrity sidecar: {sidecar.name}")
        metadata = json.loads(sidecar.read_text(encoding="utf-8"))
        actual_hash = sha256(path)
        actual_size = path.stat().st_size
        expected_hash = metadata.get("sha256")
        expected_size = metadata.get("bytes", metadata.get("size_bytes"))
        if expected_hash and actual_hash != expected_hash:
            raise ValueError(f"SHA-256 mismatch: {path.name}")
        if expected_size is not None and actual_size != int(expected_size):
            raise ValueError(f"Size mismatch: {path.name}")
        with path.open("rb") as stream:
            if stream.read(8) != bytes.fromhex("894844460d0a1a0a"):
                raise ValueError(f"Invalid HDF5 signature: {path.name}")
        file_integrity.append(
            {
                "filename": path.name,
                "bytes": actual_size,
                "sha256": actual_hash,
                "sidecar_verified": True,
            }
        )

    OUTPUT.mkdir(parents=False, exist_ok=False)
    csv_path = OUTPUT / "earthcare_atlid_profiles_inside_syria_20240811.csv"
    frame.to_csv(csv_path, index=False, float_format="%.9g")
    report = {
        "audit": "EarthCARE ATL_AER / VIIRS 2024-08-11 profile collocation evidence",
        "audit_date_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "status": "PASS_EARTHCARE_PROFILE_REVALIDATION_WITH_AGGREGATE_VIIRS_MATCHUP",
        "earthcare_product": ATL_AER.name,
        "earthcare_product_semantics_from_embedded_hdf5_attributes": {
            "aerosol_classification": "1 = Dust; 2 = Sea_salt; 3 = Continental_Pollution; 4 = Smoke; 5 = Dusty_smoke; 6 = Dusty_mix; 7 = Ice",
            "quality_status": "0 = Good: Nominal",
            "extended_data_quality_status": "0 = Good: Nominal",
            "classification_probability_band_0": "Dust probability, percent units (10-2)",
        },
        "earthcare_profile_revalidation": profile_summary,
        "viirs_matchup_aggregate_from_read_only_analysis": {
            "spatial_distance_median": 166.8,
            "spatial_distance_p95": 247.7,
            "snpp_a1_abs_time_delta_median_minutes": 11.1,
            "noaa20_a1_abs_time_delta_median_minutes": 34.5,
            "snpp_profiles_within_5_10_15_min": [0, 0, 277],
            "noaa20_profiles_within_5_10_15_min": [0, 0, 0],
            "dust_profiles_within_15_min_snpp": 37,
            "a1_noaa20_minus_snpp_median_dust": -0.1164,
            "a1_noaa20_minus_snpp_median_non_dust": -0.0999,
            "a2_noaa20_minus_snpp_median_dust": -0.1282,
            "a2_noaa20_minus_snpp_median_non_dust": -0.1060,
            "units_radiance": "nW/cm2/sr",
            "reproducibility_note": "VIIRS nearest-neighbour join was performed read-only during the preceding analysis; its per-profile joined table was not retained. The CSV in this evidence bundle revalidates and exposes the 277 EarthCARE profiles, not the omitted per-profile VIIRS joins.",
        },
        "interpretation": {
            "strict_simultaneous_collocation": False,
            "causal_inference": False,
            "dust_causality_established": False,
            "production_data_modified": False,
            "production_correction_applied": False,
            "limitations": [
                "Spatial proximity is strong, but temporal offsets differ substantially by platform.",
                "SNPP A1 nearest-pixel times are within 15 minutes; NOAA-20 A1 is not within 15 minutes for any matched profile.",
                "A2 is a daily corrected/gap-filled product, not an instantaneous observation.",
                "ATL_AER dust classification is an algorithmic retrieval, not independent ground truth.",
                "Per-profile VIIRS joins were not retained; aggregate VIIRS metrics are transcribed from the preceding read-only analysis and are not recomputed by this script.",
            ],
        },
        "input_integrity": file_integrity,
        "source_files_modified": False,
        "production_data_modified": False,
    }
    json_path = OUTPUT / "earthcare_viirs_profile_collocation_20240811_20261206.json"
    md_path = OUTPUT / "README.md"
    json_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    md_path.write_text(
        "# EarthCARE–VIIRS profile matchup: 11 August 2024\n\n"
        "This read-only evidence bundle revalidates the 277 ATL_AER profiles inside Syria and the 37 profiles / 287 bins classified as dust. Embedded HDF5 attributes define `aerosol_classification=1` as Dust, `quality_status=0` as nominal good quality, and `extended_data_quality_status=0` as good.\n\n"
        "The prior nearest-pixel analysis found a median spatial distance of 166.8 m (p95 247.7 m). SNPP A1 median absolute time offset was 11.1 minutes; NOAA-20 was 34.5 minutes. Consequently this is not a strict simultaneous two-platform matchup. A2 is daily corrected/gap-filled data.\n\n"
        "Important reproducibility boundary: this bundle retains the EarthCARE profile-level CSV and aggregate VIIRS metrics from the preceding read-only analysis, but the per-profile VIIRS nearest-neighbour join table was not retained and is not recreated here. Aggregate radiance contrasts are descriptive only. No dust causality, correction factor, or production change is supported.\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "output": str(OUTPUT),
                "summary": profile_summary,
                "integrity_files": len(file_integrity),
                "csv_rows": len(frame),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
