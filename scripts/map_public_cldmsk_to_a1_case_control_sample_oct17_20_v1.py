from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import h5py
import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/new_study_2026"
OUT = ROOT / "outputs/new_study_2026"
SAMPLE = OUT / "A1_L1B_CASE_CONTROL_GEOMETRY_MATCHES_OCT17_20_V1.csv"
ACQUISITION = (
    RAW
    / "public_cldmsk_l2_oct17_20/PUBLIC_CLDMSK_ACQUISITION_MANIFEST_OCT17_20_V1.json"
)
GEO_ROOT = RAW / "upstream_geolocation_swaths"
DETAIL_CSV = OUT / "A1_PUBLIC_CLDMSK_CASE_CONTROL_PIXEL_MATCHES_OCT17_20_V1.csv"
PAIR_CSV = OUT / "A1_PUBLIC_CLDMSK_CASE_CONTROL_PAIR_COMPARISON_OCT17_20_V1.csv"
JSON_OUT = OUT / "A1_PUBLIC_CLDMSK_CASE_CONTROL_ANALYSIS_OCT17_20_V1.json"
MAX_DISTANCE_M = 1000.0
EARTH_RADIUS_M = 6_371_008.8
SURFACE_LABELS = {0: "water", 1: "coastal_or_shallow_water", 2: "desert", 3: "land"}


def decode_text(value) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if hasattr(value, "item"):
        value = value.item()
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="replace")
    return str(value)


def unit_xyz(latitude: np.ndarray, longitude: np.ndarray) -> np.ndarray:
    lat = np.deg2rad(latitude.astype(np.float64))
    lon = np.deg2rad(longitude.astype(np.float64))
    cos_lat = np.cos(lat)
    return np.column_stack((cos_lat * np.cos(lon), cos_lat * np.sin(lon), np.sin(lat)))


def exact_mcnemar(case_values: list, control_values: list) -> dict:
    pairs = [
        (a, b)
        for a, b in zip(case_values, control_values)
        if a is not None and b is not None
    ]
    case_only = sum(a == 1 and b == 0 for a, b in pairs)
    control_only = sum(a == 0 and b == 1 for a, b in pairs)
    discordant = case_only + control_only
    if discordant == 0:
        p_value = 1.0
    else:
        from scipy.stats import binomtest

        p_value = float(binomtest(min(case_only, control_only), discordant, 0.5).pvalue)
    return {
        "complete_pairs": len(pairs),
        "case_yes_control_no": case_only,
        "case_no_control_yes": control_only,
        "discordant_pairs": discordant,
        "exact_mcnemar_p_two_sided": p_value,
    }


def summarize_records(records: list[dict], field: str) -> dict:
    valid = [row[field] for row in records if row.get(field) is not None]
    counts = defaultdict(int)
    for value in valid:
        counts[str(value)] += 1
    return {
        "n_valid": len(valid),
        "n_total": len(records),
        "prevalence_or_mean": (
            float(np.mean(valid))
            if valid and all(isinstance(v, (int, float, bool)) for v in valid)
            else None
        ),
        "counts": dict(sorted(counts.items())),
    }


def main() -> None:
    manifest = json.loads(ACQUISITION.read_text(encoding="utf-8"))
    by_l1b = {item["l1b_file"]: item for item in manifest["files"]}
    geo_index = {path.name: path for path in GEO_ROOT.rglob("*.nc")}
    with SAMPLE.open(encoding="utf-8-sig", newline="") as stream:
        samples = list(csv.DictReader(stream))
    if len(samples) != 904:
        raise RuntimeError(
            f"expected 904 geometry-matched case/control rows, got {len(samples)}"
        )

    coords_by_geo = defaultdict(list)
    for row in samples:
        if row["l1b_file"] not in by_l1b:
            raise RuntimeError(
                "no downloaded public CLDMSK file for " + row["l1b_file"]
            )
        for kind, rr, cc in (
            (
                "geometry_selected",
                row["geometry_selected_raw_row"],
                row["geometry_selected_raw_col"],
            ),
            (
                "nearest_center",
                row["nearest_center_raw_row"],
                row["nearest_center_raw_col"],
            ),
        ):
            if rr in ("", "None") or cc in ("", "None"):
                raise RuntimeError(
                    f"missing source pixel coordinates: {row['sample_id']} {kind}"
                )
            coords_by_geo[row["geo_file"]].append(
                {
                    "sample_id": row["sample_id"],
                    "case_control": row["case_control"],
                    "matched_case_id": int(row["matched_case_id"]),
                    "pixel_kind": kind,
                    "geo_file": row["geo_file"],
                    "l1b_file": row["l1b_file"],
                    "cldmsk": by_l1b[row["l1b_file"]],
                    "raw_row": int(rr),
                    "raw_col": int(cc),
                }
            )

    query_groups = defaultdict(list)
    for geo_name, points in coords_by_geo.items():
        geo_path = geo_index[geo_name]
        with h5py.File(geo_path, "r") as geo:
            lat = geo["geolocation_data/latitude"]
            lon = geo["geolocation_data/longitude"]
            for point in points:
                rr, cc = point["raw_row"], point["raw_col"]
                point["source_latitude"] = float(lat[rr, cc])
                point["source_longitude"] = float(lon[rr, cc])
                if not np.isfinite(point["source_latitude"]) or not np.isfinite(
                    point["source_longitude"]
                ):
                    raise RuntimeError(
                        "non-finite source geolocation for " + point["sample_id"]
                    )
                query_groups[point["cldmsk"]["file"]].append(point)

    details = []
    product_metadata = []
    integer_mask_mismatches = 0
    for filename, points in sorted(query_groups.items()):
        first = points[0]["cldmsk"]
        path = (
            RAW
            / "public_cldmsk_l2_oct17_20"
            / first["product"]
            / first["year"]
            / first["doy"]
            / filename
        )
        with h5py.File(path, "r") as h:
            lat = h["geolocation_data/latitude"][:]
            lon = h["geolocation_data/longitude"][:]
            valid = (
                np.isfinite(lat)
                & np.isfinite(lon)
                & (lat >= 30.0)
                & (lat <= 39.0)
                & (lon >= 32.0)
                & (lon <= 46.0)
            )
            flat = np.flatnonzero(valid.ravel())
            if not len(flat):
                raise RuntimeError(
                    "no valid geolocation points in Syria search window: " + filename
                )
            lat_valid = lat.ravel()[flat]
            lon_valid = lon.ravel()[flat]
            tree = cKDTree(unit_xyz(lat_valid, lon_valid))
            qlat = np.asarray([p["source_latitude"] for p in points], dtype=np.float64)
            qlon = np.asarray([p["source_longitude"] for p in points], dtype=np.float64)
            chord, nearest = tree.query(unit_xyz(qlat, qlon), k=1)
            distance_m = (
                2.0 * EARTH_RADIUS_M * np.arcsin(np.clip(chord / 2.0, 0.0, 1.0))
            )
            flat_index = flat[nearest]
            ncols = lat.shape[1]
            rows = flat_index // ncols
            cols = flat_index % ncols

            cloud_mask = h["geophysical_data/Cloud_Mask"]
            byte0_grid = cloud_mask[0, :, :]
            byte1_grid = cloud_mask[1, :, :]
            integer_grid = h["geophysical_data/Integer_Cloud_Mask"][:]
            clear_grid = h["geophysical_data/Clear_Sky_Confidence"][:]
            byte0 = byte0_grid[rows, cols]
            byte1 = byte1_grid[rows, cols]
            integer = integer_grid[rows, cols]
            clear_conf = clear_grid[rows, cols]
            product_version = decode_text(h.attrs.get("product_version", ""))
            platform = decode_text(h.attrs.get("platform", ""))
            input_files = decode_text(h.attrs.get("input_files", ""))
            lut_version = decode_text(h.attrs.get("l1_lut_version", ""))
            product_metadata.append(
                {
                    "file": filename,
                    "platform": platform,
                    "product_version": product_version,
                    "l1_lut_version": lut_version,
                    "input_files": input_files,
                    "geolocation_shape": list(lat.shape),
                    "cloud_mask_shape": list(h["geophysical_data/Cloud_Mask"].shape),
                }
            )

            for i, point in enumerate(points):
                b0, b1 = int(byte0[i]), int(byte1[i])
                status = b0 & 1
                confidence = (b0 >> 1) & 3 if status else None
                if status and int(integer[i]) != confidence:
                    integer_mask_mismatches += 1
                if not status and int(integer[i]) != -1:
                    integer_mask_mismatches += 1
                snow_ice_yes = bool(((b0 >> 5) & 1) == 0) if status else None
                ancillary_snow_yes = bool(((b1 >> 2) & 1) == 0) if status else None
                adjacency_yes = bool(((b1 >> 4) & 1) == 0) if status else None
                confidence_value = float(clear_conf[i])
                if not np.isfinite(confidence_value) or not (
                    0.0 <= confidence_value <= 1.0
                ):
                    confidence_value = None
                details.append(
                    {
                        "sample_id": point["sample_id"],
                        "case_control": point["case_control"],
                        "matched_case_id": point["matched_case_id"],
                        "pixel_kind": point["pixel_kind"],
                        "l1b_file": point["l1b_file"],
                        "geo_file": point["geo_file"],
                        "cldmsk_file": filename,
                        "cldmsk_product": first["product"],
                        "platform": platform,
                        "product_version": product_version,
                        "l1_lut_version": lut_version,
                        "source_latitude": point["source_latitude"],
                        "source_longitude": point["source_longitude"],
                        "cldmsk_row": int(rows[i]),
                        "cldmsk_col": int(cols[i]),
                        "cldmsk_latitude": float(lat[rows[i], cols[i]]),
                        "cldmsk_longitude": float(lon[rows[i], cols[i]]),
                        "geolocation_distance_m": float(distance_m[i]),
                        "within_1km_geolocation_match": bool(
                            distance_m[i] <= MAX_DISTANCE_M
                        ),
                        "cloud_mask_byte0": b0,
                        "cloud_mask_byte1": b1,
                        "cloud_mask_determined": bool(status),
                        "cloud_confidence_code": confidence,
                        "integer_cloud_mask": int(integer[i]),
                        "clear_sky_confidence": confidence_value,
                        "day_flag": ((b0 >> 3) & 1) if status else None,
                        "sunglint_yes": bool(((b0 >> 4) & 1) == 0) if status else None,
                        "snow_ice_background_yes": snow_ice_yes,
                        "surface_type_code": ((b0 >> 6) & 3) if status else None,
                        "surface_type": SURFACE_LABELS.get((b0 >> 6) & 3)
                        if status
                        else None,
                        "thin_cirrus_solar_yes": bool(((b1 >> 1) & 1) == 0)
                        if status
                        else None,
                        "ancillary_snow_map_yes": ancillary_snow_yes,
                        "thin_cirrus_infrared_yes": bool(((b1 >> 3) & 1) == 0)
                        if status
                        else None,
                        "cloud_adjacency_yes": adjacency_yes,
                        "ocean_ir_threshold_cloud_yes": bool(((b1 >> 5) & 1) == 0)
                        if status
                        else None,
                    }
                )

    detail_by_key = {(row["sample_id"], row["pixel_kind"]): row for row in details}
    pairs = []
    for sample in samples:
        selected = detail_by_key[(sample["sample_id"], "geometry_selected")]
        nearest = detail_by_key[(sample["sample_id"], "nearest_center")]
        pairs.append(
            {
                **sample,
                "selected_cldmsk_distance_m": selected["geolocation_distance_m"],
                "selected_cloud_mask_determined": selected["cloud_mask_determined"],
                "selected_cloud_confidence_code": selected["cloud_confidence_code"],
                "selected_clear": (
                    selected["cloud_confidence_code"] >= 2
                    if selected["cloud_confidence_code"] is not None
                    else None
                ),
                "selected_snow_ice_background_yes": selected["snow_ice_background_yes"],
                "selected_ancillary_snow_map_yes": selected["ancillary_snow_map_yes"],
                "selected_cloud_adjacency_yes": selected["cloud_adjacency_yes"],
                "selected_surface_type": selected["surface_type"],
                "selected_clear_sky_confidence": selected["clear_sky_confidence"],
                "nearest_center_cldmsk_distance_m": nearest["geolocation_distance_m"],
                "nearest_center_cloud_confidence_code": nearest[
                    "cloud_confidence_code"
                ],
                "nearest_center_clear": (
                    nearest["cloud_confidence_code"] >= 2
                    if nearest["cloud_confidence_code"] is not None
                    else None
                ),
                "nearest_center_snow_ice_background_yes": nearest[
                    "snow_ice_background_yes"
                ],
                "nearest_center_ancillary_snow_map_yes": nearest[
                    "ancillary_snow_map_yes"
                ],
                "nearest_center_cloud_adjacency_yes": nearest["cloud_adjacency_yes"],
                "nearest_center_surface_type": nearest["surface_type"],
                "nearest_center_clear_sky_confidence": nearest["clear_sky_confidence"],
                "selected_minus_nearest_center_clear": (
                    int(selected["cloud_confidence_code"] >= 2)
                    - int(nearest["cloud_confidence_code"] >= 2)
                    if selected["cloud_confidence_code"] is not None
                    and nearest["cloud_confidence_code"] is not None
                    else None
                ),
            }
        )

    def group_summary(case_control: str) -> dict:
        group = [r for r in pairs if r["case_control"] == case_control]
        return {
            "n": len(group),
            "selected_cloud_confidence": summarize_records(
                [{"v": r["selected_cloud_confidence_code"]} for r in group], "v"
            ),
            "selected_clear": summarize_records(
                [{"v": r["selected_clear"]} for r in group], "v"
            ),
            "selected_snow_ice_background_yes": summarize_records(
                [{"v": r["selected_snow_ice_background_yes"]} for r in group], "v"
            ),
            "selected_ancillary_snow_map_yes": summarize_records(
                [{"v": r["selected_ancillary_snow_map_yes"]} for r in group], "v"
            ),
            "selected_cloud_adjacency_yes": summarize_records(
                [{"v": r["selected_cloud_adjacency_yes"]} for r in group], "v"
            ),
            "selected_clear_sky_confidence": summarize_records(
                [{"v": r["selected_clear_sky_confidence"]} for r in group], "v"
            ),
            "selected_geolocation_distance_m": summarize_records(
                [{"v": r["selected_cldmsk_distance_m"]} for r in group], "v"
            ),
            "nearest_center_clear": summarize_records(
                [{"v": r["nearest_center_clear"]} for r in group], "v"
            ),
        }

    cases = {int(r["matched_case_id"]): r for r in pairs if r["case_control"] == "case"}
    controls = {
        int(r["matched_case_id"]): r for r in pairs if r["case_control"] == "control"
    }
    matched_case_ids = sorted(set(cases) & set(controls))
    case_control_stats = {}
    for field in (
        "selected_clear",
        "selected_snow_ice_background_yes",
        "selected_ancillary_snow_map_yes",
        "selected_cloud_adjacency_yes",
    ):
        case_control_stats[field] = exact_mcnemar(
            [cases[i][field] for i in matched_case_ids],
            [controls[i][field] for i in matched_case_ids],
        )

    within_sample_stats = {}
    for group_name in ("case", "control"):
        group = [r for r in pairs if r["case_control"] == group_name]
        within_sample_stats[group_name] = {}
        for selected_field, nearest_field in (
            ("selected_clear", "nearest_center_clear"),
            (
                "selected_snow_ice_background_yes",
                "nearest_center_snow_ice_background_yes",
            ),
            (
                "selected_ancillary_snow_map_yes",
                "nearest_center_ancillary_snow_map_yes",
            ),
            ("selected_cloud_adjacency_yes", "nearest_center_cloud_adjacency_yes"),
        ):
            within_sample_stats[group_name][selected_field] = exact_mcnemar(
                [r[selected_field] for r in group],
                [r[nearest_field] for r in group],
            )

    detail_fields = list(details[0])
    with DETAIL_CSV.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=detail_fields)
        writer.writeheader()
        writer.writerows(details)
    pair_fields = list(pairs[0])
    with PAIR_CSV.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=pair_fields)
        writer.writeheader()
        writer.writerows(pairs)

    payload = {
        "period": "2026-10-17_to_2026-10-20",
        "status": "COMPLETED_PUBLIC_CLDMSK_PIXEL_COLLOCATION",
        "input_scope": "452 cases + 452 matched controls; each sample mapped at geometry-selected source pixel and nearest-centre comparison pixel.",
        "cldmsk_product_note": "Public CLDMSK Collection 2 product; its input_files metadata show VNP02MOD/VNP03MOD or VJ102MOD/VJ103MOD inputs. It is an independent cloud-mask product, not the A1-declared VNP35_L2/VJ135_L2 source mask.",
        "maximum_accepted_geolocation_distance_m": MAX_DISTANCE_M,
        "sample_rows": len(samples),
        "detail_pixel_rows": len(details),
        "within_1km_geolocation_matches": sum(
            row["within_1km_geolocation_match"] for row in details
        ),
        "integer_cloud_mask_bit_decode_mismatches": integer_mask_mismatches,
        "product_metadata": product_metadata,
        "case_summary": group_summary("case"),
        "control_summary": group_summary("control"),
        "matched_case_control_tests": case_control_stats,
        "selected_vs_nearest_center_tests": within_sample_stats,
        "interpretation_limits": [
            "The public CLDMSK product is not the VNP35_L2/VJ135_L2 product named by the A1 InputPointer. It is an independent comparison layer.",
            "Geolocation matching uses nearest spherical distance between the DNB source pixel and CLDMSK 750 m pixel centres; distances are reported and matches beyond 1 km are flagged.",
            "The 452 controls are matched within the same A1 granule, L1B source swath and broad A1 radiance bin, with nearest-centre residual <=0.1 nW/(cm²·sr) and at least 1 km separation from their case.",
            "Snow/ice and ancillary snow flags are descriptive cloud-mask flags, not independent proof of surface snow; they do not measure dust.",
            "No cloud-mask correction or production-data modification was made.",
        ],
        "outputs": {
            "pixel_detail_csv": str(DETAIL_CSV.relative_to(ROOT)),
            "case_control_pair_csv": str(PAIR_CSV.relative_to(ROOT)),
        },
    }
    JSON_OUT.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "status": payload["status"],
                "sample_rows": len(samples),
                "detail_rows": len(details),
                "within_1km": payload["within_1km_geolocation_matches"],
                "integer_mask_mismatches": integer_mask_mismatches,
                "case_summary": payload["case_summary"],
                "control_summary": payload["control_summary"],
                "matched_tests": case_control_stats,
                "within_sample_tests": within_sample_stats,
                "outputs": payload["outputs"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
