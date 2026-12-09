"""Audit exact L1B DNB/geolocation swath pair integrity for 17?20 October 2026."""

from __future__ import annotations

import json
import re
from pathlib import Path

import h5py
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/new_study_2026"
RAW = ROOT / "data/raw/new_study_2026"
GEO_MANIFEST = (
    RAW
    / "upstream_geolocation_swaths/UPSTREAM_DNB_GEOLOCATION_ACQUISITION_MANIFEST_OCT17_20.json"
)
L1B_MANIFEST = (
    RAW
    / "upstream_l1b_dnb_swaths/UPSTREAM_L1B_DNB_SWATH_ACQUISITION_MANIFEST_OCT17_20.json"
)
SELECTED = OUT / "A1_UPSTREAM_DNB_GEOLOCATION_SWATHS_USED_IN_SYRIA_OCT17_20.json"
A1_ROOT = RAW / "upstream_a1_daily"
JSON_OUT = OUT / "A1_L1B_GEOLOCATION_PAIR_INTEGRITY_OCT17_20.json"
MD_OUT = OUT / "A1_L1B_GEOLOCATION_PAIR_INTEGRITY_OCT17_20.md"
TIME_FIELDS = ("ev_mid_time", "scan_start_time", "scan_end_time")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def h5_basename_pointer(value: object) -> list[str]:
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    return [part.rsplit("/", 1)[-1] for part in str(value).split(":") if part]


def paired_l1b_name(geo_name: str) -> tuple[str, str, str]:
    match = re.match(r"^(VJ103DNB|VNP03DNB)\.A(\d{7})\.(\d{4})\.", geo_name)
    if not match:
        raise ValueError(f"Unrecognized geolocation granule name: {geo_name}")
    geo_product, day, hhmm = match.groups()
    l1b_product = "VJ102DNB" if geo_product == "VJ103DNB" else "VNP02DNB"
    return l1b_product, day, hhmm


def main() -> None:
    geo_manifest = load(GEO_MANIFEST)
    l1b_manifest = load(L1B_MANIFEST)
    selection = load(SELECTED)
    if geo_manifest["status"] != "COMPLETE_VERIFIED":
        raise RuntimeError("geolocation acquisition is not COMPLETE_VERIFIED")
    if l1b_manifest["status"] != "COMPLETE_VERIFIED":
        raise RuntimeError("L1B acquisition is not COMPLETE_VERIFIED")
    geo_rows = {row["file"]: row for row in geo_manifest["files"]}
    l1b_rows = [row for row in l1b_manifest["files"] if row.get("status") == "VERIFIED"]
    if len(geo_rows) != 17 or len(l1b_rows) != 39:
        raise RuntimeError("unexpected acquisition manifest counts")

    a1_files = sorted(
        path
        for path in A1_ROOT.rglob("*.h5")
        if any(f"A2026{doy}" in path.name for doy in ("290", "291", "292", "293"))
    )
    if len(a1_files) != 16:
        raise RuntimeError(
            f"expected 16 A1 daily HDF5 files for 17?20 October, got {len(a1_files)}"
        )

    a1_pointer_index: dict[str, list[str]] = {}
    a1_index_audit = []
    for path in a1_files:
        with h5py.File(path, "r") as handle:
            pointers = h5_basename_pointer(handle.attrs.get("InputPointer_DNB", b""))
            granule = handle["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/Granule"][:]
            used = np.unique(granule)
            allowed = set(range(len(pointers))) | {255}
            invalid = [int(value) for value in used if int(value) not in allowed]
            counts = {
                str(int(value)): int(np.count_nonzero(granule == value))
                for value in used
            }
            for pointer in pointers:
                a1_pointer_index.setdefault(pointer, []).append(path.name)
            a1_index_audit.append(
                {
                    "a1_file": path.name,
                    "input_pointer_count": len(pointers),
                    "granule_index_values": [int(value) for value in used],
                    "invalid_granule_indices": invalid,
                    "granule_pixel_counts": counts,
                    "pointer_indices_valid": not invalid,
                }
            )
    selected_names = sorted(
        row.get("geolocation_swath", row.get("file")) for row in selection["swaths"]
    )
    if len(selected_names) != 17 or len(set(selected_names)) != 17:
        raise RuntimeError("selected geolocation swath list is not 17 unique files")
    unreferenced = [name for name in selected_names if name not in a1_pointer_index]

    l1b_names = [row["file"] for row in l1b_rows]
    pairs = []
    for geo_name in selected_names:
        if geo_name not in geo_rows:
            raise RuntimeError(
                f"selected geolocation file missing from acquisition manifest: {geo_name}"
            )
        l1b_product, day, hhmm = paired_l1b_name(geo_name)
        candidates = [
            name
            for name in l1b_names
            if name.startswith(f"{l1b_product}.A{day}.{hhmm}.")
        ]
        if len(candidates) != 1:
            raise RuntimeError(
                f"{geo_name} has {len(candidates)} matching L1B granules: {candidates}"
            )
        l1b_name = candidates[0]
        geo_path = (
            RAW
            / "upstream_geolocation_swaths"
            / geo_rows[geo_name]["product"]
            / "2026"
            / day[-3:]
            / geo_name
        )
        l1b_path = (
            RAW / "upstream_l1b_dnb_swaths" / l1b_product / "2026" / day[-3:] / l1b_name
        )
        with h5py.File(geo_path, "r") as geo, h5py.File(l1b_path, "r") as l1b:
            lat_shape = tuple(geo["geolocation_data/latitude"].shape)
            lon_shape = tuple(geo["geolocation_data/longitude"].shape)
            radiance_shape = tuple(l1b["observation_data/DNB_observations"].shape)
            quality_shape = tuple(l1b["observation_data/DNB_quality_flags"].shape)
            time_checks = {}
            for field in TIME_FIELDS:
                geo_times = geo[f"scan_line_attributes/{field}"][:]
                l1b_times = l1b[f"scan_line_attributes/{field}"][:]
                exact = geo_times.shape == l1b_times.shape and np.array_equal(
                    geo_times, l1b_times
                )
                time_checks[field] = {
                    "geo_count": int(geo_times.size),
                    "l1b_count": int(l1b_times.size),
                    "exact_equal": bool(exact),
                    "max_abs_delta": float(np.max(np.abs(geo_times - l1b_times)))
                    if geo_times.shape == l1b_times.shape and geo_times.size
                    else None,
                }
            rows = {
                "geo_file": geo_name,
                "l1b_file": l1b_name,
                "platform": geo_rows[geo_name]["product"],
                "date_doy": day,
                "granule_time_utc": hhmm,
                "geo_latitude_shape": lat_shape,
                "geo_longitude_shape": lon_shape,
                "l1b_radiance_shape": radiance_shape,
                "l1b_quality_shape": quality_shape,
                "array_dimensions_match": lat_shape
                == lon_shape
                == radiance_shape
                == quality_shape,
                "scanline_time_checks": time_checks,
                "a1_granules_referencing_geolocation": a1_pointer_index.get(
                    geo_name, []
                ),
            }
            pairs.append(rows)

    dimensions_pass = sum(row["array_dimensions_match"] for row in pairs)
    time_pass = sum(
        all(check["exact_equal"] for check in row["scanline_time_checks"].values())
        for row in pairs
    )
    a1_index_pass = sum(row["pointer_indices_valid"] for row in a1_index_audit)
    if dimensions_pass != 17 or time_pass != 17 or a1_index_pass != 16 or unreferenced:
        raise RuntimeError(
            f"pair audit failed: dimensions={dimensions_pass}/17, "
            f"scanline_times={time_pass}/17, A1_pointer_indices={a1_index_pass}/16, "
            f"unreferenced={unreferenced}"
        )

    result = {
        "audit_date": "2026-12-09",
        "period": "2026-10-17_to_2026-10-20",
        "status": "PASS",
        "selected_geolocation_files": 17,
        "matched_l1b_files": 17,
        "complete_l1b_archive_files": 39,
        "complete_geolocation_archive_files": 17,
        "array_dimensions_match_pairs": dimensions_pass,
        "exact_scanline_time_match_pairs": time_pass,
        "scanline_time_fields": list(TIME_FIELDS),
        "a1_daily_granules_audited": 16,
        "a1_granules_with_valid_pointer_indices": a1_index_pass,
        "selected_geolocation_files_referenced_by_a1": len(selected_names)
        - len(unreferenced),
        "unreferenced_selected_geolocation_files": unreferenced,
        "pair_results": pairs,
        "a1_pointer_index_results": a1_index_audit,
        "interpretation_limit": (
            "This proves one-to-one selected-swath pairing, equal pixel-array dimensions, "
            "and exact scan-line timing between the L1B radiance and geolocation companion. "
            "It does not yet prove the A1 L2G pixel-to-L1B pixel resampling correspondence "
            "or radiometric equality."
        ),
    }
    JSON_OUT.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Exact L1B?geolocation swath-pair integrity audit ? 17?20 October 2026",
        "",
        "**Status: PASS**",
        "",
        f"- Selected geolocation files: {len(selected_names)}/17.",
        f"- Matching L1B radiance swaths: {len(pairs)}/17.",
        f"- Array dimension matches: {dimensions_pass}/17.",
        f"- Exact equality of scan-line mid/start/end times: {time_pass}/17.",
        f"- A1 daily HDF5 granules audited: {len(a1_index_audit)}/16.",
        f"- A1 Granule-index validity: {a1_index_pass}/16.",
        f"- Selected geolocation files referenced by A1 InputPointer_DNB: {len(selected_names) - len(unreferenced)}/17.",
        "",
        "| Platform | Day (DOY) | UTC start | Geolocation swath | L1B radiance swath | Pixel shape | Scan-line times |",
        "|---|---:|---:|---|---|---|---|",
    ]
    for row in pairs:
        lines.append(
            f"| {row['platform']} | {row['date_doy']} | {row['granule_time_utc']} | "
            f"{row['geo_file']} | {row['l1b_file']} | {row['geo_latitude_shape']} | exact |"
        )
    lines += [
        "",
        "## What this establishes",
        "The 17 selected geolocation files are the exact companions for 17 L1B DNB radiance files identified by platform, acquisition date and UTC start. For every pair, latitude, longitude, radiance and quality arrays have identical dimensions. The scan-line mid-time, start-time and end-time arrays are element-for-element identical (maximum absolute difference 0). All 16 A1 daily granules have valid Granule-index values within their InputPointer_DNB lists, and all 17 selected geolocation files occur in those A1 input-pointer lists.",
        "",
        "## What this does not establish",
        "This is a structural and timing identity audit. It does not yet establish which exact raw-swath pixel was selected into each 15-arc-second A1 L2G grid cell, nor that the A1 at-sensor radiance equals the L1B radiance after the product's gridding, filtering and resampling. Those require a separate pixel-level source-to-grid collocation test.",
    ]
    MD_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": result["status"],
                "pairs": len(pairs),
                "dimensions_match": dimensions_pass,
                "scanline_times_exact": time_pass,
                "a1_granules_pointer_indices_valid": a1_index_pass,
                "selected_geolocation_referenced": len(selected_names)
                - len(unreferenced),
                "report": str(MD_OUT.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
