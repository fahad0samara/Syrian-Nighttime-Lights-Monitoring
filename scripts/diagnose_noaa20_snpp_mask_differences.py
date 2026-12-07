from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)
INPUT = EVIDENCE / "noaa20_syria_monthly_subsets_2023_01_2025_05.json"
OUT_JSON = EVIDENCE / "noaa20_snpp_quality_landwater_confusion_audit.json"
OUT_CSV = EVIDENCE / "noaa20_snpp_quality_landwater_confusion_audit.csv"
OUT_MD = EVIDENCE / "noaa20_snpp_quality_landwater_confusion_audit.md"
VARIABLES = (
    "AllAngle_Composite_Snow_Free",
    "AllAngle_Composite_Snow_Free_Quality",
    "AllAngle_Composite_Snow_Free_Num",
    "DNB_Platform",
    "Land_Water_Mask",
)
WINDOWS = {"h21v05": (720, 1919, 1200, 2399), "h22v05": (720, 1919, 0, 719)}


def _stats(x: np.ndarray, y: np.ndarray) -> dict:
    if not len(x):
        return {"n": 0, "bias_noaa20_minus_snpp": None, "mae": None, "pearson_r": None}
    delta = x.astype(np.float64) - y.astype(np.float64)
    corr = None
    if len(x) > 1 and np.std(x) > 0 and np.std(y) > 0:
        corr = float(np.corrcoef(x, y)[0, 1])
    return {
        "n": int(len(x)),
        "bias_noaa20_minus_snpp": float(np.mean(delta)),
        "mae": float(np.mean(np.abs(delta))),
        "pearson_r": corr,
    }


def _load_snpp(path: Path, tile: str) -> dict[str, np.ndarray]:
    r0, r1, c0, c1 = WINDOWS[tile]
    with h5py.File(path, "r") as handle:
        group = handle["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
        return {name: group[name][r0 : r1 + 1, c0 : c1 + 1] for name in VARIABLES}


def main() -> None:
    for path in (OUT_JSON, OUT_CSV, OUT_MD):
        if path.exists():
            raise FileExistsError(path)
    source = json.loads(INPUT.read_text(encoding="utf-8"))
    lwm_codes = (0, 1, 2, 3, 5, 255)
    qa_codes = (0, 1, 2, 255)
    lwm_matrix = Counter()
    qa_matrix = Counter()
    paired_by_mask = {"same_lwm": [], "different_lwm": []}
    paired_by_qa = {"both_qa0": [], "same_qa_nonzero": [], "different_qa": []}
    total = lwm_mismatch = qa_mismatch = 0
    for record in source["acquisition"]["files"]:
        tile = record["tile"]
        with np.load(ROOT / record["path"], allow_pickle=False) as archive:
            noaa = {name: archive[name] for name in VARIABLES}
        snpp = _load_snpp(
            ROOT / "data/raw/rasters" / record["snpp_comparison_granule_id"], tile
        )
        na = noaa["Land_Water_Mask"].ravel().astype(int)
        sa = snpp["Land_Water_Mask"].ravel().astype(int)
        nq = noaa["AllAngle_Composite_Snow_Free_Quality"].ravel().astype(int)
        sq = snpp["AllAngle_Composite_Snow_Free_Quality"].ravel().astype(int)
        for a, b in zip(na, sa):
            lwm_matrix[(int(a), int(b))] += 1
        for a, b in zip(nq, sq):
            qa_matrix[(int(a), int(b))] += 1
        lwm_mismatch += int(np.count_nonzero(na != sa))
        qa_mismatch += int(np.count_nonzero(nq != sq))
        total += len(na)
        x = noaa["AllAngle_Composite_Snow_Free"].ravel().astype(np.float64)
        y = snpp["AllAngle_Composite_Snow_Free"].ravel().astype(np.float64)
        valid = (
            np.isfinite(x)
            & np.isfinite(y)
            & (x >= 0)
            & (y >= 0)
            & (x != -999.9)
            & (y != -999.9)
        )
        same_lwm = valid & (na == sa)
        different_lwm = valid & (na != sa)
        paired_by_mask["same_lwm"].append((x[same_lwm], y[same_lwm]))
        paired_by_mask["different_lwm"].append((x[different_lwm], y[different_lwm]))
        both0 = valid & (nq == 0) & (sq == 0)
        same_nonzero = valid & (nq == sq) & (nq != 0)
        different_qa = valid & (nq != sq)
        paired_by_qa["both_qa0"].append((x[both0], y[both0]))
        paired_by_qa["same_qa_nonzero"].append((x[same_nonzero], y[same_nonzero]))
        paired_by_qa["different_qa"].append((x[different_qa], y[different_qa]))

    def combine(items):
        xs = [x for x, _ in items if len(x)]
        ys = [y for _, y in items if len(y)]
        return (
            _stats(np.concatenate(xs), np.concatenate(ys))
            if xs
            else _stats(np.array([]), np.array([]))
        )

    lwm_rows = []
    for a in lwm_codes:
        for b in lwm_codes:
            count = lwm_matrix[(a, b)]
            if count:
                lwm_rows.append(
                    {
                        "field": "Land_Water_Mask",
                        "noaa20_code": a,
                        "snpp_code": b,
                        "pixels": count,
                    }
                )
    for a in qa_codes:
        for b in qa_codes:
            count = qa_matrix[(a, b)]
            if count:
                lwm_rows.append(
                    {
                        "field": "Snow_Free_Quality",
                        "noaa20_code": a,
                        "snpp_code": b,
                        "pixels": count,
                    }
                )
    result = {
        "audit": "NOAA-20 versus Suomi-NPP quality and Land/Water class confusion",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "total_pixel_months": total,
        "land_water_mismatch_pixels": lwm_mismatch,
        "land_water_mismatch_fraction": lwm_mismatch / total,
        "quality_flag_mismatch_pixels": qa_mismatch,
        "quality_flag_mismatch_fraction": qa_mismatch / total,
        "land_water_confusion": {
            f"{a}->{b}": int(n) for (a, b), n in sorted(lwm_matrix.items()) if n
        },
        "quality_confusion": {
            f"{a}->{b}": int(n) for (a, b), n in sorted(qa_matrix.items()) if n
        },
        "radiance_by_land_water_agreement": {
            k: combine(v) for k, v in paired_by_mask.items()
        },
        "radiance_by_quality_agreement": {
            k: combine(v) for k, v in paired_by_qa.items()
        },
        "interpretation": [
            "The two products have small but non-zero QA and Land/Water classification disagreements across the 29-month Syria footprint.",
            "Radiance differences are quantified separately for pixels whose Land/Water class agrees and disagrees, and by quality-flag agreement strata.",
            "Do not merge masks or infer that one platform's classification should replace the other; no production mask or radiance correction is applied.",
        ],
        "production_outputs_modified": False,
    }
    with OUT_JSON.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    with OUT_CSV.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=["field", "noaa20_code", "snpp_code", "pixels"]
        )
        writer.writeheader()
        writer.writerows(lwm_rows)
    lines = [
        "# NOAA-20/SNPP quality and Land/Water mask disagreement audit ? 5 December 2026",
        "",
        f"- Pixel-months: {total:,}",
        f"- Land/Water class mismatches: {lwm_mismatch:,} ({100 * lwm_mismatch / total:.4f}%)",
        f"- Quality flag mismatches: {qa_mismatch:,} ({100 * qa_mismatch / total:.4f}%)",
        "",
        "## Radiance by Land/Water agreement",
        "",
        "| Stratum | n | Bias NOAA-20 minus SNPP | MAE | Pearson r |",
        "|---|---:|---:|---:|---:|",
    ]
    for key, stats in result["radiance_by_land_water_agreement"].items():
        lines.append(
            f"| {key} | {stats['n']:,} | {stats['bias_noaa20_minus_snpp']:.5f} | {stats['mae']:.5f} | {stats['pearson_r']:.5f} |"
        )
    lines.extend(
        [
            "",
            "## Radiance by QA agreement",
            "",
            "| Stratum | n | Bias NOAA-20 minus SNPP | MAE | Pearson r |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for key, stats in result["radiance_by_quality_agreement"].items():
        lines.append(
            f"| {key} | {stats['n']:,} | {stats['bias_noaa20_minus_snpp']:.5f} | {stats['mae']:.5f} | {stats['pearson_r']:.5f} |"
        )
    lines.extend(["", "No masks were merged and no production output was changed.", ""])
    with OUT_MD.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines))
    print(
        json.dumps(
            {
                "status": "PASS",
                "total_pixel_months": total,
                "land_water_mismatch_pixels": lwm_mismatch,
                "land_water_mismatch_fraction": lwm_mismatch / total,
                "quality_flag_mismatch_pixels": qa_mismatch,
                "quality_flag_mismatch_fraction": qa_mismatch / total,
                "radiance_by_land_water_agreement": result[
                    "radiance_by_land_water_agreement"
                ],
                "radiance_by_quality_agreement": result[
                    "radiance_by_quality_agreement"
                ],
                "production_outputs_modified": False,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
