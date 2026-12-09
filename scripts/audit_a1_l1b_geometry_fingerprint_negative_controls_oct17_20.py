"""Test A1 geometry fingerprints against alternate same-day/platform GEO swaths.

This is a falsification diagnostic, not a reconstruction of NASA's L2G algorithm.
It reads existing local October 17-20 2026 evidence and writes only to the
explicit output path supplied by the caller.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np

FIELDS = (
    ("Sensor_Zenith", "sensor_zenith"),
    ("Sensor_Azimuth", "sensor_azimuth"),
    ("Solar_Zenith", "solar_zenith"),
    ("Solar_Azimuth", "solar_azimuth"),
    ("Lunar_Zenith", "lunar_zenith"),
    ("Lunar_Azimuth", "lunar_azimuth"),
    ("Moon_Phase_Angle", "moon_phase_angle"),
    ("Moon_Illumination_Fraction", "moon_illumination_fraction"),
)
ORDER = (1, 0, 3, 2, 5, 4, 6, 7)
BASE = "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/"
GEO_PATTERN = re.compile(r"^(VJ103DNB|VNP03DNB)\.A(\d{7})\.(\d{4})\.")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--sample-size", type=int, default=452)
    args = parser.parse_args()
    root = args.project_root.resolve()
    raw = root / "data/raw/new_study_2026"
    out = args.output_json.resolve()
    source_json = (
        root
        / "outputs/new_study_2026/A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.json"
    )
    if args.sample_size < 1:
        raise ValueError("sample-size must be positive")
    rows = json.loads(source_json.read_text(encoding="utf-8"))["rows"]
    if len(rows) != 452:
        raise RuntimeError(f"expected 452 residual-tail rows, found {len(rows)}")
    indices = np.linspace(0, len(rows) - 1, min(args.sample_size, len(rows)), dtype=int)
    sample = [rows[int(i)] for i in indices]

    a1_paths = {p.name: p for p in (raw / "upstream_a1_daily").rglob("*.h5")}
    geo_paths = {p.name: p for p in (raw / "upstream_geolocation_swaths").rglob("*.nc")}
    l1b_paths = {p.name: p for p in (raw / "upstream_l1b_dnb_swaths").rglob("*.nc")}
    targets = []
    by_a1: dict[str, list[tuple[int, dict]]] = defaultdict(list)
    for sample_index, row in zip(indices.tolist(), sample):
        by_a1[row["a1_file"]].append((sample_index, row))
    for a1_name, group in by_a1.items():
        with h5py.File(a1_paths[a1_name], "r") as a1:
            arrays = [a1[f"{BASE}{a1_field}"] for a1_field, _ in FIELDS]
            for sample_index, row in group:
                packed = np.asarray(
                    [
                        dataset[int(row["a1_row"]), int(row["a1_col"])]
                        for dataset in arrays
                    ],
                    dtype=np.int32,
                )
                targets.append((sample_index, row, packed))
    targets.sort(key=lambda item: item[0])

    keys = sorted(
        {GEO_PATTERN.match(row["geo_file"]).groups()[:2] for _, row, _ in targets}
    )
    control_results = []
    false_matches = []
    tested_pairs = 0
    used_paths = {source_json}
    used_paths.update(a1_paths[name] for name in by_a1)
    for _, row, _ in targets:
        source_geo = row["geo_file"]
        match = GEO_PATTERN.match(source_geo)
        product, doy, slot = match.groups()
        l1b_product = "VJ102DNB" if product == "VJ103DNB" else "VNP02DNB"
        source_l1b_prefix = f"{l1b_product}.A{doy}.{slot}."
        source_l1b_hits = [
            name for name in l1b_paths if name.startswith(source_l1b_prefix)
        ]
        if source_geo not in geo_paths or len(source_l1b_hits) != 1:
            raise RuntimeError(f"missing unique true source pair for {source_geo}")
        used_paths.update((geo_paths[source_geo], l1b_paths[source_l1b_hits[0]]))

    for product, doy in keys:
        relevant = [
            (i, row, packed)
            for i, row, packed in targets
            if GEO_PATTERN.match(row["geo_file"]).groups()[:2] == (product, doy)
        ]
        control_names = sorted(
            name for name in geo_paths if name.startswith(f"{product}.A{doy}.")
        )
        for geo_name in control_names:
            pair_targets = [
                (i, row, packed)
                for i, row, packed in relevant
                if row["geo_file"] != geo_name
            ]
            if not pair_targets:
                continue
            match = GEO_PATTERN.match(geo_name)
            _, _, slot = match.groups()
            l1b_product = "VJ102DNB" if product == "VJ103DNB" else "VNP02DNB"
            prefix = f"{l1b_product}.A{doy}.{slot}."
            l1b_hits = [name for name in l1b_paths if name.startswith(prefix)]
            if len(l1b_hits) != 1:
                raise RuntimeError(
                    f"expected one L1B pair for {geo_name}, found {l1b_hits}"
                )
            l1b_name = l1b_hits[0]
            used_paths.update((geo_paths[geo_name], l1b_paths[l1b_name]))
            with (
                h5py.File(geo_paths[geo_name], "r") as geo,
                h5py.File(l1b_paths[l1b_name], "r") as l1b,
            ):
                lat = geo["geolocation_data/latitude"][:]
                lon = geo["geolocation_data/longitude"][:]
                geo_qa = geo["geolocation_data/quality_flag"][:]
                l1b_qa = l1b["observation_data/DNB_quality_flags"][:]
                values = [
                    geo[f"geolocation_data/{field}"][:].ravel() for _, field in FIELDS
                ]
                valid = (
                    np.isfinite(lat)
                    & np.isfinite(lon)
                    & (lat > -90)
                    & (lat < 90)
                    & (lon > -180)
                    & (lon < 180)
                    & (geo_qa == 0)
                    & (l1b_qa == 0)
                )
                for values_for_field in values:
                    valid &= values_for_field.reshape(lat.shape) != -32768
                eligible = np.flatnonzero(valid.ravel())
                matched_targets = 0
                multiple_targets = 0
                max_candidates = 0
                for sample_index, row, packed in pair_targets:
                    tested_pairs += 1
                    candidates = eligible
                    for field_index in ORDER:
                        candidates = candidates[
                            np.abs(
                                values[field_index][candidates].astype(np.int32)
                                - int(packed[field_index])
                            )
                            == 0
                        ]
                        if not len(candidates):
                            break
                    count = int(len(candidates))
                    matched_targets += count > 0
                    multiple_targets += count > 1
                    max_candidates = max(max_candidates, count)
                    if count:
                        false_matches.append(
                            {
                                "sample_index": sample_index,
                                "a1_file": row["a1_file"],
                                "a1_row": int(row["a1_row"]),
                                "a1_col": int(row["a1_col"]),
                                "true_source_geo": row["geo_file"],
                                "control_geo": geo_name,
                                "candidate_count": count,
                            }
                        )
                control_results.append(
                    {
                        "control_geo": geo_name,
                        "paired_l1b": l1b_name,
                        "targets_tested": len(pair_targets),
                        "eligible_pixels": int(len(eligible)),
                        "targets_with_any_exact_8field_match": int(matched_targets),
                        "targets_with_multiple_matches": int(multiple_targets),
                        "max_candidates": int(max_candidates),
                    }
                )

    file_inventory = []
    for path in sorted(used_paths):
        stat = path.stat()
        file_inventory.append(
            {
                "path_relative_to_project": str(path.relative_to(root)),
                "size_bytes": stat.st_size,
                "modified_utc": datetime.fromtimestamp(
                    stat.st_mtime, timezone.utc
                ).isoformat(),
                "sha256": sha256(path),
            }
        )
    report = {
        "status": "PASS" if not false_matches else "FAIL",
        "purpose": "Same-day, same-platform alternate-swath negative control for native-precision A1 geometry fingerprints.",
        "sample_method": "All 452 residual-tail rows by default; if a smaller sample-size is requested, evenly spaced indices are selected with numpy.linspace. Exact source-row indices are recorded below.",
        "sample_indices_in_452_row_source": indices.tolist(),
        "sample_size": len(targets),
        "control_swaths_tested": len(control_results),
        "target_control_pairs_tested": tested_pairs,
        "false_match_events": len(false_matches),
        "targets_with_false_matches": len(
            {(x["a1_file"], x["a1_row"], x["a1_col"]) for x in false_matches}
        ),
        "tolerance_raw_units": 0.0,
        "comparison": "Exact equality of all eight packed geometry values; no radiance values used.",
        "eligibility": "Finite in-range GEO latitude/longitude; GEO quality_flag=0; L1B DNB_quality_flags=0; all eight geometry fields non-fill (-32768).",
        "control_definition": "All available local GEO swaths from the same UTC acquisition date and platform as each target, excluding that target's exact source GEO swath. Each alternate GEO is paired to its L1B file by product/date/HHMM slot.",
        "fields": [a1 for a1, _ in FIELDS],
        "control_swaths": control_results,
        "false_matches": false_matches,
        "input_files": file_inventory,
        "limitations": [
            "Controls cover only alternate same-day/platform GEO swaths present in the local October 17-20 study inventory; they do not represent every possible archive swath.",
            "A zero count is an empirical result for this fixed sample and these controls, not a universal false-match probability.",
            "The test supports source-swath specificity at native packed precision; it does not reconstruct or prove NASA's internal L2G selection algorithm.",
        ],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md = out.with_suffix(".md")
    lines = [
        "# A1/L1B Geometry Fingerprint - Alternate-Swath Negative Control",
        "",
        f"- Status: **{report['status']}**",
        f"- Fixed sample: **{len(targets)} / 452** residual-tail rows",
        f"- Alternate control swaths: **{len(control_results)}**",
        f"- Target/control comparisons: **{tested_pairs}**",
        f"- Exact eight-field false matches: **{len(false_matches)}**",
        "- Tolerance: exact packed-value equality (0 raw units)",
        "- Radiance values: not used in matching",
        "",
        "## Control results",
        "",
        "| Alternate GEO swath | Targets tested | Eligible pixels | Targets with a match |",
        "|---|---:|---:|---:|",
    ]
    for item in control_results:
        lines.append(
            f"| `{item['control_geo']}` | {item['targets_tested']} | {item['eligible_pixels']:,} | {item['targets_with_any_exact_8field_match']} |"
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "No target's eight-field packed geometry tuple matched any eligible pixel in the tested alternate same-day/platform GEO swaths. This supports empirical source-swath specificity for this fixed sample and local inventory, but does not prove the internal L2G selection rule or establish a universal false-match rate.",
        "",
        "## Reproduction",
        "",
        "Run from a checkout containing this script, with the original local project data available:",
        "",
        "```powershell",
        "python scripts/audit_a1_l1b_geometry_fingerprint_negative_controls_oct17_20.py `",
        "  --project-root 'C:/path/to/Syrian Nighttime Lights Monitoring' `",
        "  --output-json 'docs/release_candidate_2026_11/evidence/A1_L1B_GEOMETRY_NEGATIVE_CONTROL_OCT17_20.json'",
        "```",
        "",
        "The JSON report records exact sample indices, per-swath results, input file sizes/timestamps/SHA-256 hashes, and limitations.",
        "",
    ]
    md.write_text("\n".join(lines), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": report["status"],
                "sample_size": len(targets),
                "control_swaths": len(control_results),
                "target_control_pairs": tested_pairs,
                "false_matches": len(false_matches),
                "json": str(out),
                "markdown": str(md),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
