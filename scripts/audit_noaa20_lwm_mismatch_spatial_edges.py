from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np
from scipy.ndimage import binary_dilation

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)
SOURCE = EVIDENCE / "noaa20_syria_monthly_subsets_2023_01_2025_05.json"
OUT_JSON = EVIDENCE / "noaa20_lwm_mismatch_spatial_edge_audit.json"
OUT_CSV = EVIDENCE / "noaa20_lwm_mismatch_spatial_edge_monthly.csv"
WINDOWS = {"h21v05": (720, 1919, 1200, 2399), "h22v05": (720, 1919, 0, 719)}
LWM = "Land_Water_Mask"


def boundary(mask: np.ndarray) -> np.ndarray:
    valid = np.isin(mask, [0, 1, 2, 3, 5])
    edge = np.zeros(mask.shape, dtype=bool)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            shifted = np.roll(mask, (dy, dx), axis=(0, 1))
            shifted_valid = np.roll(valid, (dy, dx), axis=(0, 1))
            if dy == -1:
                shifted[-1, :] = 255
                shifted_valid[-1, :] = False
            if dy == 1:
                shifted[0, :] = 255
                shifted_valid[0, :] = False
            if dx == -1:
                shifted[:, -1] = 255
                shifted_valid[:, -1] = False
            if dx == 1:
                shifted[:, 0] = 255
                shifted_valid[:, 0] = False
            edge |= valid & shifted_valid & (mask != shifted)
    return edge


def main() -> None:
    if OUT_JSON.exists() or OUT_CSV.exists():
        raise FileExistsError("Refusing to overwrite spatial-edge audit outputs.")
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    monthly = []
    total = Counter()
    transitions = Counter()
    for record in source["acquisition"]["files"]:
        with np.load(ROOT / record["path"], allow_pickle=False) as archive:
            noaa = archive[LWM]
        r0, r1, c0, c1 = WINDOWS[record["tile"]]
        granule = ROOT / "data/raw/rasters" / record["snpp_comparison_granule_id"]
        with h5py.File(granule, "r") as handle:
            snpp = handle[f"HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/{LWM}"][
                r0 : r1 + 1, c0 : c1 + 1
            ]
        valid = np.isin(noaa, [0, 1, 2, 3, 5]) & np.isin(snpp, [0, 1, 2, 3, 5])
        mismatch = valid & (noaa != snpp)
        edge_union = boundary(noaa) | boundary(snpp)
        near = binary_dilation(
            edge_union, structure=np.ones((3, 3), dtype=bool), iterations=1
        )
        near_mismatch = mismatch & near
        interior_mismatch = mismatch & ~near
        row = {
            "month": record["month"],
            "tile": record["tile"],
            "valid_lwm_pairs": int(valid.sum()),
            "mismatch_pixels": int(mismatch.sum()),
            "mismatch_near_8_neighbor_class_boundary": int(near_mismatch.sum()),
            "mismatch_interior_more_than_1_pixel_from_boundary": int(
                interior_mismatch.sum()
            ),
            "near_boundary_fraction_of_mismatches": float(
                near_mismatch.sum() / mismatch.sum()
            )
            if mismatch.any()
            else None,
        }
        monthly.append(row)
        for k, v in row.items():
            if isinstance(v, int):
                total[k] += v
        for (a, b), n in zip(
            *np.unique(
                np.stack((noaa[valid].ravel(), snpp[valid].ravel()), axis=1),
                axis=0,
                return_counts=True,
            )
        ):
            transitions[(int(a), int(b))] += int(n)
    valid_total = total["valid_lwm_pairs"]
    mismatch_total = total["mismatch_pixels"]
    near_total = total["mismatch_near_8_neighbor_class_boundary"]
    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "58 NOAA-20/SNPP tile-month pairs, 29 months, full Syria tile windows; valid LWM codes 0,1,2,3,5 only.",
        "valid_lwm_pixel_month_pairs": valid_total,
        "lwm_mismatch_pixels": mismatch_total,
        "lwm_mismatch_fraction": mismatch_total / valid_total if valid_total else None,
        "mismatch_within_one_pixel_of_either_sensor_8_neighbor_class_boundary": near_total,
        "mismatch_boundary_proximity_fraction": near_total / mismatch_total
        if mismatch_total
        else None,
        "mismatch_more_than_one_pixel_from_either_sensor_boundary": total[
            "mismatch_interior_more_than_1_pixel_from_boundary"
        ],
        "transition_counts": {
            f"{a}>{b}": n for (a, b), n in sorted(transitions.items())
        },
        "boundary_definition": "An edge pixel has at least one valid 8-neighbour with a different LWM class in either product. Near-boundary mismatch means within one 8-neighbour dilation of the union of both edge maps; tile-array borders are not wrapped.",
        "interpretation": "This is a spatial diagnostic of mask disagreement, not a validation of either platform's mask. Near-boundary concentration is consistent with classification-edge placement differences; interior disagreement suggests a broader mask/processing difference. It does not identify which mask is correct.",
        "production_outputs_modified": False,
        "platform_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
    }
    with OUT_JSON.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write("\n")
    with OUT_CSV.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(monthly[0]))
        w.writeheader()
        w.writerows(monthly)
    print(
        json.dumps(
            {
                k: result[k]
                for k in [
                    "valid_lwm_pixel_month_pairs",
                    "lwm_mismatch_pixels",
                    "lwm_mismatch_fraction",
                    "mismatch_within_one_pixel_of_either_sensor_8_neighbor_class_boundary",
                    "mismatch_boundary_proximity_fraction",
                    "mismatch_more_than_one_pixel_from_either_sensor_boundary",
                    "transition_counts",
                ]
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
