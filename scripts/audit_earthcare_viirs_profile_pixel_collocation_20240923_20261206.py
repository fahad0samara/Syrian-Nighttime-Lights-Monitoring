from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

import geopandas as gpd
import h5py
import numpy as np
import pandas as pd
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely import contains_xy

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
EARTHCARE_DIR = CLOSURE / "earthcare_atlid_syria_pilot_20240923_20261206"
VIIRS_DIR = CLOSURE / "viirs_daily_collocation_20240923_20261206"
OUTPUT = CLOSURE / "earthcare_viirs_profile_pixel_collocation_20240923_v3_20261206"
BOUNDARY = ROOT / "data/processed/boundaries/syria_adm.gpkg"
ATL_AER = (
    EARTHCARE_DIR / "ECA_EXBA_ATL_AER_2A_20240923T225504Z_20250906T200747Z_01836B.h5"
)
DATA_ROOT = "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"
TRANSFORMER = Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True)


def attr_text(value: object) -> str:
    if isinstance(value, (bytes, np.bytes_)):
        return value.decode("utf-8", errors="replace")
    return str(value)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_from_seconds_since_2000(seconds: float) -> dt.datetime:
    return dt.datetime(2000, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(
        seconds=float(seconds)
    )


def viirs_time_from_decimal_hours(
    hours: float, acquisition_date: dt.date
) -> dt.datetime:
    """Convert VIIRS UTC_Time decimal hours to an aware UTC datetime."""
    midnight = dt.datetime.combine(acquisition_date, dt.time(), tzinfo=dt.timezone.utc)
    return midnight + dt.timedelta(hours=float(hours))


def decode_cloud_mask(raw: np.ndarray | int) -> dict[str, np.ndarray | int]:
    value = np.asarray(raw, dtype=np.uint16)
    return {
        "day_night": value & 1,
        "land_water": (value >> 1) & 7,
        "cloud_mask_quality": (value >> 4) & 3,
        "cloud_confidence": (value >> 6) & 3,
        "shadow": (value >> 8) & 1,
        "cirrus": (value >> 9) & 1,
        "snow_ice": (value >> 10) & 1,
    }


def find_file(product: str, tile: str) -> Path:
    matches = sorted(VIIRS_DIR.glob(f"{product}.A2024267.{tile}.002.*.h5"))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected exactly one {product} {tile} file; got {len(matches)}"
        )
    return matches[0]


def verify_input(path: Path) -> dict[str, object]:
    sidecar = Path(str(path) + ".metadata.json")
    if not sidecar.is_file():
        raise FileNotFoundError(f"Missing integrity sidecar: {sidecar}")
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
    return {
        "filename": path.name,
        "bytes": actual_size,
        "sha256": actual_hash,
        "sidecar_verified": True,
    }


def read_earthcare(geometry) -> tuple[pd.DataFrame, dict[str, object]]:
    with h5py.File(ATL_AER, "r") as source:
        science = source["ScienceData"]
        latitude = np.asarray(science["latitude"][()], dtype=float)
        longitude = np.asarray(science["longitude"][()], dtype=float)
        seconds = np.asarray(science["time"][()], dtype=float)
        classes = np.asarray(science["aerosol_classification"][()])
        heights = np.asarray(science["height"][()], dtype=float)
        quality = np.asarray(science["quality_status"][()])
        extended = np.asarray(science["extended_data_quality_status"][()])
        probability = np.asarray(science["aerosol_classification_prob"][()])
        dust_probability = probability[:, :, 0]
        inside = contains_xy(geometry, longitude, latitude)
        dust_bins = (
            (classes == 1) & np.isfinite(heights) & (heights >= 0) & (heights <= 20_000)
        )
        rows = []
        for index in np.flatnonzero(inside):
            mask = dust_bins[index]
            rows.append(
                {
                    "profile_index": int(index),
                    "earthcare_latitude": float(latitude[index]),
                    "earthcare_longitude": float(longitude[index]),
                    "earthcare_utc": utc_from_seconds_since_2000(seconds[index])
                    .isoformat()
                    .replace("+00:00", "Z"),
                    "dust_profile": bool(mask.any()),
                    "dust_bin_count_0_20km": int(mask.sum()),
                    "dust_quality_status_0_bins": int(
                        ((quality[index] == 0) & mask).sum()
                    ),
                    "dust_extended_quality_status_0_bins": int(
                        ((extended[index] == 0) & mask).sum()
                    ),
                    "dust_probability_median_pct": float(
                        np.median(dust_probability[index][mask])
                    )
                    if mask.any()
                    else np.nan,
                }
            )
    frame = pd.DataFrame(rows)
    if frame.empty:
        raise ValueError("No EarthCARE profiles were found inside Syria")
    bin_mask = (
        (classes == 1)
        & np.isfinite(heights)
        & (heights >= 0)
        & (heights <= 20_000)
        & inside[:, None]
        & np.isfinite(dust_probability)
        & (dust_probability >= 0)
        & (dust_probability <= 100)
    )
    syria_dust_mask = dust_bins & inside[:, None]
    quality_codes, quality_counts = np.unique(
        quality[syria_dust_mask], return_counts=True
    )
    extended_codes, extended_counts = np.unique(
        extended[syria_dust_mask], return_counts=True
    )
    return frame, {
        "profiles_inside_syria": len(frame),
        "profiles_with_dust": int(frame["dust_profile"].sum()),
        "dust_bins_0_20km": int(frame["dust_bin_count_0_20km"].sum()),
        "dust_quality_status_counts": {
            str(int(code)): int(count)
            for code, count in zip(quality_codes, quality_counts, strict=True)
        },
        "dust_extended_quality_status_counts": {
            str(int(code)): int(count)
            for code, count in zip(extended_codes, extended_counts, strict=True)
        },
        "dust_probability_bin_weighted_median_pct": float(
            np.median(dust_probability[bin_mask])
        ),
        "dust_probability_bin_weighted_mean_pct": float(
            np.mean(dust_probability[bin_mask])
        ),
        "median_of_profile_median_probabilities_pct": float(
            frame.loc[frame.dust_profile, "dust_probability_median_pct"].median()
        ),
    }


def build_pixel_tree(
    files: list[Path], geometry, kind: str
) -> tuple[cKDTree, dict[str, np.ndarray]]:
    parts: dict[str, list[np.ndarray]] = {}
    for path in files:
        with h5py.File(path, "r") as source:
            group = source[DATA_ROOT]
            lat = np.asarray(group["lat"][()], dtype=float)
            lon = np.asarray(group["lon"][()], dtype=float)
            lon_grid, lat_grid = np.meshgrid(lon, lat)
            inside = contains_xy(geometry, lon_grid, lat_grid)
            if kind == "A1":
                radiance = np.asarray(
                    group["DNB_At_Sensor_Radiance"][()], dtype=np.float32
                )
                utc_hours = np.asarray(group["UTC_Time"][()], dtype=np.float32)
                qf_dnb = np.asarray(group["QF_DNB"][()], dtype=np.uint16)
                cloud = np.asarray(group["QF_Cloud_Mask"][()], dtype=np.uint16)
                valid = (
                    inside
                    & np.isfinite(radiance)
                    & (radiance >= 0)
                    & np.isfinite(utc_hours)
                    & (utc_hours >= 0)
                    & (utc_hours < 24)
                    & (qf_dnb != 65535)
                    & (cloud != 65535)
                )
                values = {
                    "lat": lat_grid[valid],
                    "lon": lon_grid[valid],
                    "radiance": radiance[valid],
                    "utc_hours": utc_hours[valid],
                    "qf_dnb": qf_dnb[valid],
                    "cloud_raw": cloud[valid],
                    "tile": np.full(int(valid.sum()), path.name.split(".")[2]),
                    "row": np.nonzero(valid)[0].astype(np.int32),
                    "col": np.nonzero(valid)[1].astype(np.int32),
                    "file": np.full(int(valid.sum()), path.name),
                }
            else:
                ntl = np.asarray(group["DNB_BRDF-Corrected_NTL"][()], dtype=np.float32)
                gap = np.asarray(
                    group["Gap_Filled_DNB_BRDF-Corrected_NTL"][()], dtype=np.float32
                )
                quality = np.asarray(
                    group["Mandatory_Quality_Flag"][()], dtype=np.uint8
                )
                snow = np.asarray(group["Snow_Flag"][()], dtype=np.uint8)
                valid = (
                    inside
                    & np.isfinite(ntl)
                    & (ntl >= 0)
                    & (quality != 255)
                    & (snow != 255)
                )
                rows, cols = np.nonzero(valid)
                values = {
                    "lat": lat_grid[valid],
                    "lon": lon_grid[valid],
                    "ntl": ntl[valid],
                    "gap_filled_ntl": gap[valid],
                    "mandatory_qa": quality[valid],
                    "snow_flag": snow[valid],
                    "tile": np.full(int(valid.sum()), path.name.split(".")[2]),
                    "row": rows.astype(np.int32),
                    "col": cols.astype(np.int32),
                    "file": np.full(int(valid.sum()), path.name),
                }
            for key, value in values.items():
                parts.setdefault(key, []).append(value)
    merged = {key: np.concatenate(chunks) for key, chunks in parts.items()}
    x, y = TRANSFORMER.transform(merged["lon"], merged["lat"])
    coordinates = np.column_stack((x, y))
    return cKDTree(coordinates), merged


def nearest_records(
    frame: pd.DataFrame,
    tree: cKDTree,
    pixels: dict[str, np.ndarray],
    kind: str,
    platform: str,
) -> pd.DataFrame:
    x, y = TRANSFORMER.transform(
        frame["earthcare_longitude"].to_numpy(), frame["earthcare_latitude"].to_numpy()
    )
    query_points = np.column_stack((x, y))
    if kind == "A1":
        distance_all, index_all = tree.query(query_points, k=100)
        distance = distance_all[:, 0]
        index = index_all[:, 0]
    else:
        distance, index = tree.query(query_points, k=1)
        distance_all = index_all = None
    selected = {key: values[index] for key, values in pixels.items()}
    prefix = f"{platform.lower()}_{kind.lower()}"
    out = pd.DataFrame(index=frame.index)
    out[f"{prefix}_distance_m"] = distance
    out[f"{prefix}_latitude"] = selected["lat"]
    out[f"{prefix}_longitude"] = selected["lon"]
    out[f"{prefix}_tile"] = selected["tile"]
    out[f"{prefix}_row"] = selected["row"]
    out[f"{prefix}_col"] = selected["col"]
    out[f"{prefix}_source_file"] = selected["file"]
    if kind == "A1":
        hours = selected["utc_hours"].astype(float)
        acquisition_date = dt.date(2024, 9, 23)
        viirs_times = [
            viirs_time_from_decimal_hours(value, acquisition_date) for value in hours
        ]
        earth_times = pd.to_datetime(frame["earthcare_utc"], utc=True)
        viirs_series = pd.to_datetime(viirs_times, utc=True)
        delta = (viirs_series - earth_times).dt.total_seconds() / 60.0
        decoded = decode_cloud_mask(selected["cloud_raw"])
        out[f"{prefix}_radiance"] = selected["radiance"]
        out[f"{prefix}_utc"] = [
            value.isoformat().replace("+00:00", "Z") for value in viirs_times
        ]
        out[f"{prefix}_time_delta_min"] = delta.to_numpy()
        for window_minutes in (15, 60):
            chosen_distance = np.full(len(frame), np.nan, dtype=float)
            chosen_delta = np.full(len(frame), np.nan, dtype=float)
            chosen_utc = np.full(len(frame), None, dtype=object)
            for row_index in range(len(frame)):
                candidate_indices = np.atleast_1d(index_all[row_index])
                candidate_distances = np.atleast_1d(distance_all[row_index])
                candidate_hours = pixels["utc_hours"][candidate_indices].astype(float)
                candidate_times = [
                    viirs_time_from_decimal_hours(value, acquisition_date)
                    for value in candidate_hours
                ]
                earth_time = earth_times.iloc[row_index]
                candidate_deltas = np.array(
                    [
                        (value - earth_time).total_seconds() / 60.0
                        for value in candidate_times
                    ]
                )
                eligible = np.flatnonzero(np.abs(candidate_deltas) <= window_minutes)
                if eligible.size:
                    best = eligible[np.argmin(candidate_distances[eligible])]
                    chosen_distance[row_index] = float(candidate_distances[best])
                    chosen_delta[row_index] = float(candidate_deltas[best])
                    chosen_utc[row_index] = (
                        candidate_times[best].isoformat().replace("+00:00", "Z")
                    )
            out[f"{prefix}_within_{window_minutes}m_distance_m"] = chosen_distance
            out[f"{prefix}_within_{window_minutes}m_time_delta_min"] = chosen_delta
            out[f"{prefix}_within_{window_minutes}m_utc"] = chosen_utc
        out[f"{prefix}_qf_dnb"] = selected["qf_dnb"]
        out[f"{prefix}_cloud_mask_raw"] = selected["cloud_raw"]
        for field, values in decoded.items():
            out[f"{prefix}_{field}"] = values
    else:
        out[f"{prefix}_corrected_ntl"] = selected["ntl"]
        out[f"{prefix}_gap_filled_ntl"] = selected["gap_filled_ntl"]
        out[f"{prefix}_mandatory_quality_flag"] = selected["mandatory_qa"]
        out[f"{prefix}_snow_flag"] = selected["snow_flag"]
    return out


def summarize(frame: pd.DataFrame) -> dict[str, object]:
    summary: dict[str, object] = {"profile_count": len(frame)}
    for platform in ["snpp", "noaa20"]:
        signed_delta = frame[f"{platform}_a1_time_delta_min"]
        delta = signed_delta.abs()
        summary[f"{platform}_a1_time_delta_minutes"] = {
            "signed_median": float(signed_delta.median()),
            "absolute_median": float(delta.median()),
            "absolute_p95": float(delta.quantile(0.95)),
            "within_5_min": int((delta <= 5).sum()),
            "within_10_min": int((delta <= 10).sum()),
            "within_15_min": int((delta <= 15).sum()),
        }
        for kind in ["a1", "a2"]:
            distance = frame[f"{platform}_{kind}_distance_m"]
            summary[f"{platform}_{kind}_distance_m"] = {
                "median": float(distance.median()),
                "p95": float(distance.quantile(0.95)),
            }
        for window_minutes in (15, 60):
            time_distance = frame[f"{platform}_a1_within_{window_minutes}m_distance_m"]
            time_delta = frame[f"{platform}_a1_within_{window_minutes}m_time_delta_min"]
            matched = time_distance.notna()
            summary[f"{platform}_a1_within_{window_minutes}m_spatiotemporal_match"] = {
                "profiles_matched": int(matched.sum()),
                "profiles_total": len(frame),
                "distance_median": float(time_distance[matched].median())
                if matched.any()
                else None,
                "distance_p95": float(time_distance[matched].quantile(0.95))
                if matched.any()
                else None,
                "signed_time_delta_median_minutes": float(time_delta[matched].median())
                if matched.any()
                else None,
            }
        summary[f"{platform}_a1_confident_clear_profile_count"] = int(
            (
                (frame[f"{platform}_a1_qf_dnb"] == 0)
                & (frame[f"{platform}_a1_cloud_confidence"] == 0)
                & (frame[f"{platform}_a1_day_night"] == 0)
            ).sum()
        )
        summary[f"{platform}_a1_flag_counts"] = {
            field: {
                str(int(code)): int(count)
                for code, count in frame[f"{platform}_a1_{field}"]
                .value_counts()
                .sort_index()
                .items()
            }
            for field in [
                "qf_dnb",
                "cloud_mask_quality",
                "cloud_confidence",
                "day_night",
                "land_water",
            ]
        }
    a1_clear_both = (
        (frame["snpp_a1_qf_dnb"] == 0)
        & (frame["noaa20_a1_qf_dnb"] == 0)
        & (frame["snpp_a1_cloud_confidence"] == 0)
        & (frame["noaa20_a1_cloud_confidence"] == 0)
        & (frame["snpp_a1_day_night"] == 0)
        & (frame["noaa20_a1_day_night"] == 0)
    )
    summary["a1_both_platforms_confident_clear_profile_count"] = int(
        a1_clear_both.sum()
    )
    summary["a1_noaa20_minus_snpp_median_by_earthcare_class_both_confident_clear"] = {
        str(bool(label)): float(
            group["noaa20_a1_radiance"].sub(group["snpp_a1_radiance"]).median()
        )
        for label, group in frame.loc[a1_clear_both].groupby("dust_profile")
    }
    summary["a1_noaa20_minus_snpp_median_by_earthcare_class"] = {
        str(bool(label)): float(
            group["noaa20_a1_radiance"].sub(group["snpp_a1_radiance"]).median()
        )
        for label, group in frame.groupby("dust_profile")
    }
    qa0_both = (frame["snpp_a2_mandatory_quality_flag"] == 0) & (
        frame["noaa20_a2_mandatory_quality_flag"] == 0
    )
    summary["a2_both_platforms_qa0_profile_count"] = int(qa0_both.sum())
    summary["a2_noaa20_minus_snpp_median_by_earthcare_class_both_qa0"] = {
        str(bool(label)): float(
            group["noaa20_a2_corrected_ntl"]
            .sub(group["snpp_a2_corrected_ntl"])
            .median()
        )
        for label, group in frame.loc[qa0_both].groupby("dust_profile")
    }
    summary["a2_noaa20_minus_snpp_median_by_earthcare_class"] = {
        str(bool(label)): float(
            group["noaa20_a2_corrected_ntl"]
            .sub(group["snpp_a2_corrected_ntl"])
            .median()
        )
        for label, group in frame.groupby("dust_profile")
    }
    summary["a2_mandatory_qa_counts"] = {
        platform: {
            str(int(code)): int(count)
            for code, count in frame[f"{platform}_a2_mandatory_quality_flag"]
            .value_counts()
            .sort_index()
            .items()
        }
        for platform in ["snpp", "noaa20"]
    }
    summary["a2_snow_flag_counts"] = {
        platform: {
            str(int(code)): int(count)
            for code, count in frame[f"{platform}_a2_snow_flag"]
            .value_counts()
            .sort_index()
            .items()
        }
        for platform in ["snpp", "noaa20"]
    }
    return summary


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite: {OUTPUT}")
    boundary = gpd.read_file(BOUNDARY, layer="adm0_national").to_crs("EPSG:4326")
    geometry = boundary.geometry.union_all()
    inputs = [ATL_AER]
    for product in ["VNP46A1", "VJ146A1", "VNP46A2", "VJ146A2"]:
        inputs.extend(find_file(product, tile) for tile in ["h21v05", "h22v05"])
    integrity = [verify_input(path) for path in inputs]
    frame, earthcare_summary = read_earthcare(geometry)
    for platform, product in [("snpp", "VNP46A1"), ("noaa20", "VJ146A1")]:
        files = [find_file(product, tile) for tile in ["h21v05", "h22v05"]]
        tree, pixels = build_pixel_tree(files, geometry, "A1")
        frame = pd.concat(
            [frame, nearest_records(frame, tree, pixels, "A1", platform)], axis=1
        )
    for platform, product in [("snpp", "VNP46A2"), ("noaa20", "VJ146A2")]:
        files = [find_file(product, tile) for tile in ["h21v05", "h22v05"]]
        tree, pixels = build_pixel_tree(files, geometry, "A2")
        frame = pd.concat(
            [frame, nearest_records(frame, tree, pixels, "A2", platform)], axis=1
        )
    # Persist the actual joins, including per-profile pixel indices and per-pixel observation times.
    OUTPUT.mkdir(parents=False, exist_ok=False)
    csv_path = OUTPUT / "earthcare_viirs_profile_level_pixel_matches_20240923.csv"
    frame.to_csv(csv_path, index=False, float_format="%.9g")
    viirs_processing_metadata = []
    for path in sorted(VIIRS_DIR.glob("*.h5")):
        with h5py.File(path, "r") as source:
            viirs_processing_metadata.append(
                {
                    "filename": path.name,
                    "platform": attr_text(source.attrs.get("PlatformShortName", "")),
                    "pge_name": attr_text(source.attrs.get("PGE_Name", "")),
                    "pge_version": attr_text(source.attrs.get("PGEVersion", "")),
                    "production_time": attr_text(
                        source.attrs.get("ProductionTime", "")
                    ),
                }
            )
    report = {
        "audit": "EarthCARE ATL_AER to VIIRS A1/A2 profile-level nearest-pixel matchup",
        "date": "2024-09-23",
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "status": "PASS_PROFILE_LEVEL_NEAREST_PIXEL_MATCHES_RECOMPUTED",
        "earthcare": earthcare_summary,
        "viirs_profile_level_summary": summarize(frame),
        "viirs_processing_metadata": viirs_processing_metadata,
        "reconciliation_note": "All A1 per-pixel UTC_Time values are retained in the profile-level CSV; the summary below is recomputed for this orbit and date. A2 platform differences are also summarized for the subset where both platforms have Mandatory_Quality_Flag=0.",
        "method": {
            "spatial_crs": "EPSG:6933",
            "distance_metric": "Euclidean distance in EPSG:6933 metres",
            "pixel_selection": "Nearest valid pixel centre within Syria national polygon; A1 additionally requires valid per-pixel UTC_Time and non-fill QF_DNB/cloud mask; no cloud-quality threshold was imposed. A1 time-aware sensitivity searches the 100 nearest spatial candidates for alternatives within +/-15 and +/-60 minutes.",
            "a1_time": "2024-09-23 UTC midnight plus per-pixel UTC_Time decimal hours; signed delta is VIIRS pixel time minus EarthCARE profile time.",
            "a2_time": "Not present as an instantaneous observation timestamp in A2; no A2 observation time is inferred.",
            "a2_value": "DNB_BRDF-Corrected_NTL (not gap-filled); gap-filled value also retained separately.",
            "qa": "Raw QF_DNB and QF_Cloud_Mask retained; cloud-mask fields decoded per embedded bit definitions. A2 Mandatory_Quality_Flag and Snow_Flag retained.",
        },
        "interpretation": {
            "strict_simultaneous_collocation": False,
            "causal_inference": False,
            "dust_causality_established": False,
            "production_data_modified": False,
            "production_correction_applied": False,
            "limitations": [
                "Nearest-pixel spatial matching does not guarantee identical sensor footprints.",
                "NOAA-20 and Suomi-NPP observation times differ; all platform contrasts are descriptive and temporally confounded.",
                "A2 is a daily corrected/gap-filled product, not an instantaneous observation.",
                "ATL_AER class 1 is an algorithmic dust classification, not independent ground truth.",
                "Only one date and one EarthCARE orbit are evaluated; this cannot establish the 29-month platform bias cause.",
            ],
        },
        "input_integrity": integrity,
        "output_rows": len(frame),
        "production_data_modified": False,
    }
    json_path = (
        OUTPUT / "earthcare_viirs_profile_level_pixel_matches_20240923_20261206.json"
    )
    json_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (OUTPUT / "README.md").write_text(
        "# EarthCARE-VIIRS profile-level nearest-pixel matchup - 23 September 2024\n\n"
        "This evidence bundle recomputes a nearest valid VIIRS pixel for every ATL_AER profile inside the Syria national boundary. The CSV retains per-profile EarthCARE coordinates/time/classification, each platform's A1 pixel coordinates, tile/row/column, radiance, per-pixel UTC time, signed time offset, QF_DNB, raw cloud mask and decoded cloud flags, plus A2 corrected and gap-filled NTL, mandatory QA and snow flag.\n\n"
        "Spatial distances are computed in EPSG:6933. A1 observation time is read from the pixel-level UTC_Time layer. A2 is daily corrected/gap-filled and has no instantaneous per-pixel observation time; no such time is assigned. Nearest pixels are selected within the Syria national polygon without imposing a strict cloud-quality threshold; raw QA is preserved.\n\n"
        "A time-aware sensitivity search checks the 100 nearest spatial candidates for alternatives within +/-15 and +/-60 minutes; coverage is reported separately from the nearest-spatial-pixel result.\n\n"
        "This is a one-date, one-orbit exploratory matchup. The platforms have different observation times and different daily PGE versions (A1 PGE554: Suomi-NPP 2.0.14 vs NOAA-20 2.0.13; A2 PGE555: Suomi-NPP 2.0.5 vs NOAA-20 2.0.4), so radiance contrasts are descriptive and temporally/algorithmically confounded. ATL_AER dust is an algorithmic retrieval, not independent ground truth. No causal dust attribution, correction factor, or production modification is supported.\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "output": str(OUTPUT),
                "earthcare": earthcare_summary,
                "viirs": summarize(frame),
                "rows": len(frame),
                "integrity_inputs": len(integrity),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
