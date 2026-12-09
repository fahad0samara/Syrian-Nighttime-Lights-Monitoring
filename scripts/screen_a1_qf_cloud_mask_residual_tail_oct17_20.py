"""Descriptive A1 QF_Cloud_Mask screen for the V7 nearest-pixel residual-tail sample.

This reads the mask already stored in A1. It is not a substitute for the
upstream VCM product and cannot identify the L2G source-pixel selection rule.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import h5py
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
INPUT = (
    ROOT / "outputs/new_study_2026/A1_L1B_SELECTED_VS_NEAREST_CENTER_OCT17_20_V1.csv"
)
A1_ROOT = ROOT / "data/raw/new_study_2026/upstream_a1_daily"
OUT = ROOT / "outputs/new_study_2026"
DATASET = "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/QF_Cloud_Mask"
FILL = 65535


def main() -> None:
    with INPUT.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    a1_paths = {path.name: path for path in A1_ROOT.rglob("*.h5")}
    cache: dict[str, np.ndarray] = {}
    enriched = []
    missing = []

    for row in rows:
        name = row["a1_file"]
        path = a1_paths.get(name)
        if path is None:
            missing.append({"a1_file": name, "reason": "A1_FILE_NOT_FOUND"})
            continue
        if name not in cache:
            with h5py.File(path, "r") as h5:
                cache[name] = h5[DATASET][:]
        r, c = int(row["a1_row"]), int(row["a1_col"])
        mask = cache[name]
        if not (0 <= r < mask.shape[0] and 0 <= c < mask.shape[1]):
            missing.append(
                {"a1_file": name, "row": r, "col": c, "reason": "INDEX_OUT_OF_RANGE"}
            )
            continue
        value = int(mask[r, c])
        valid = value != FILL
        item = {
            **row,
            "a1_qf_cloud_mask_raw": value,
            "a1_qf_valid": valid,
            "day_night_bit": (value & 1) if valid else None,
            "land_water_class": ((value >> 1) & 7) if valid else None,
            "cloud_mask_quality": ((value >> 4) & 3) if valid else None,
            "cloud_confidence": ((value >> 6) & 3) if valid else None,
            "shadow_detected": ((value >> 8) & 1) if valid else None,
            "cirrus_detected": ((value >> 9) & 1) if valid else None,
            "snow_ice_detected": ((value >> 10) & 1) if valid else None,
        }
        enriched.append(item)

    valid_rows = [x for x in enriched if x["a1_qf_valid"]]
    groups = defaultdict(list)
    for row in valid_rows:
        groups[str(row["cloud_confidence"])].append(
            abs(float(row["v7_nearest_abs_error_nw"]))
        )
    quality_groups = defaultdict(list)
    for row in valid_rows:
        quality_groups[str(row["cloud_mask_quality"])].append(
            abs(float(row["v7_nearest_abs_error_nw"]))
        )

    def summarize(group: dict[str, list[float]]) -> dict:
        return {
            key: {
                "n": len(values),
                "median_abs_error_nw": float(np.median(values)),
                "p90_abs_error_nw": float(np.percentile(values, 90)),
                "max_abs_error_nw": float(np.max(values)),
            }
            for key, values in sorted(group.items())
        }

    output_csv = OUT / "A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.csv"
    fields = list(enriched[0]) if enriched else []
    with output_csv.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(enriched)

    report = {
        "status": "DESCRIPTIVE_A1_OUTPUT_MASK_SCREEN",
        "source_csv": INPUT.name,
        "rows_input": len(rows),
        "rows_enriched": len(enriched),
        "unique_a1_files": len(cache),
        "valid_qf_rows": len(valid_rows),
        "fill_or_missing_qf_rows": len(enriched) - len(valid_rows),
        "missing_rows": missing,
        "cloud_confidence_codebook": {
            "0": "Confident Clear",
            "1": "Probably Clear",
            "2": "Probably Cloudy",
            "3": "Confident Cloudy",
        },
        "cloud_mask_quality_codebook": {
            "0": "Poor",
            "1": "Low",
            "2": "Medium",
            "3": "High",
        },
        "cloud_confidence_error_summary": summarize(groups),
        "cloud_quality_error_summary": summarize(quality_groups),
        "snow_ice_detected_count": sum(x["snow_ice_detected"] == 1 for x in valid_rows),
        "shadow_detected_count": sum(x["shadow_detected"] == 1 for x in valid_rows),
        "cirrus_detected_count": sum(x["cirrus_detected"] == 1 for x in valid_rows),
        "interpretation_limit": (
            "QF_Cloud_Mask is the A1 gridded output mask, not the original VCM pixel "
            "mask consumed by L2G. This selected residual-tail sample has no matched "
            "control sample and cannot establish selection causality."
        ),
    }
    output_json = OUT / "A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.json"
    output_json.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
