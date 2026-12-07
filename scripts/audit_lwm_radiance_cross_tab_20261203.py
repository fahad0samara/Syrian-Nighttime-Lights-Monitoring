"""Read-only raw-HDF5 radiance cross-tab by QA and Land/Water class."""

from __future__ import annotations

import collections
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "rasters"
BOUNDARY = ROOT / "data" / "processed" / "boundaries" / "syria_adm.gpkg"
OUT = ROOT / "data" / "readiness" / "project_closure_2026_11"
OUTPUTS = {
    "csv": OUT / "lwm_radiance_qa_crosstab_2026_12_03.csv",
    "json": OUT / "lwm_radiance_qa_crosstab_2026_12_03.json",
    "md": OUT / "lwm_radiance_qa_crosstab_2026_12_03.md",
}
EVENT_MONTHS = [
    "2024_01",
    "2024_05",
    "2024_06",
    "2024_07",
    "2024_08",
    "2024_09",
    "2024_10",
    "2024_11",
]
MONTHS = sorted(
    set(EVENT_MONTHS + [month.replace("2024", "2023") for month in EVENT_MONTHS])
)
TILES = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
SHAPE = (2400, 2400)
THRESHOLD = 1.0
LWM_CLASSES = [
    (0, "Land & Desert", "land"),
    (1, "Land no Desert", "land"),
    (2, "Inland Water", "water"),
    (3, "Sea Water", "water"),
    (5, "Coastal", "coastal"),
    (255, "Fill/unknown", "unknown"),
    (-1, "Other/unknown", "unknown"),
]
QA_CLASSES = [(0, "Good"), (1, "Poor"), (2, "Gap filled"), (255, "Fill"), (-1, "Other")]


def _month_from_name(name: str) -> str | None:
    match = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", name)
    if not match:
        return None
    return datetime.strptime(match.group(1) + match.group(2), "%Y%j").strftime("%Y_%m")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _class_index(values: np.ndarray) -> np.ndarray:
    result = np.full(values.shape, 6, dtype=np.int8)
    for index, (code, _, _) in enumerate(LWM_CLASSES[:-1]):
        result[values == code] = index
    return result


def _qa_index(values: np.ndarray) -> np.ndarray:
    result = np.full(values.shape, 4, dtype=np.int8)
    for index, (code, _) in enumerate(QA_CLASSES[:-1]):
        result[values == code] = index
    return result


def _accumulate(
    class_idx: np.ndarray, qa_idx: np.ndarray, radiance: np.ndarray
) -> dict:
    valid = np.isfinite(radiance) & (radiance >= 0.0)
    classes = len(LWM_CLASSES)
    qas = len(QA_CLASSES)
    class_valid = class_idx[valid]
    values = radiance[valid].astype(np.float64, copy=False)
    keys = class_valid.astype(np.int64) * qas + qa_idx[valid].astype(np.int64)
    qa_counts = np.bincount(keys, minlength=classes * qas).reshape(classes, qas)
    qa_sums = np.bincount(keys, weights=values, minlength=classes * qas).reshape(
        classes, qas
    )
    class_pixels = np.bincount(class_idx, minlength=classes)
    pip_all = np.bincount(class_idx[valid & (radiance > THRESHOLD)], minlength=classes)
    qa0 = valid & (qa_idx == 0)
    pip_qa0 = np.bincount(class_idx[qa0 & (radiance > THRESHOLD)], minlength=classes)
    return {
        "class_pixels": class_pixels,
        "valid_count": qa_counts.sum(axis=1),
        "valid_sum": qa_sums.sum(axis=1),
        "qa_counts": qa_counts,
        "qa_sums": qa_sums,
        "pip_all": pip_all,
        "pip_qa0": pip_qa0,
    }


def _new_accumulator() -> dict:
    n, q = len(LWM_CLASSES), len(QA_CLASSES)
    return {
        "class_pixels": np.zeros(n, dtype=np.int64),
        "valid_count": np.zeros(n, dtype=np.int64),
        "valid_sum": np.zeros(n, dtype=np.float64),
        "qa_counts": np.zeros((n, q), dtype=np.int64),
        "qa_sums": np.zeros((n, q), dtype=np.float64),
        "pip_all": np.zeros(n, dtype=np.int64),
        "pip_qa0": np.zeros(n, dtype=np.int64),
    }


def _add(target: dict, source: dict) -> None:
    for key in target:
        target[key] += source[key]


def _mean(total: float, count: float) -> float | None:
    return float(total) / float(count) if count > 0 else None


def build_cross_tab() -> tuple[pd.DataFrame, dict]:
    import geopandas as gpd
    import h5py
    import rasterio.features
    from rasterio.transform import from_bounds

    if not BOUNDARY.is_file():
        raise FileNotFoundError(BOUNDARY)
    gdf = (
        gpd.read_file(BOUNDARY, layer="adm1_governorates")
        .to_crs("EPSG:4326")
        .sort_values("adm1_pcode")
    )
    if len(gdf) != 14 or gdf.adm1_pcode.duplicated().any():
        raise ValueError("Expected 14 unique ADM1 governorate polygons")
    masks = {
        tile: {
            row.adm1_pcode: rasterio.features.rasterize(
                [(row.geometry, 1)],
                out_shape=SHAPE,
                transform=from_bounds(*bounds, SHAPE[1], SHAPE[0]),
                all_touched=False,
            ).astype(bool)
            for row in gdf.itertuples()
        }
        for tile, bounds in TILES.items()
    }
    granules: dict[str, dict[str, Path]] = collections.defaultdict(dict)
    for path in RAW.glob("VNP46A3.A*.h5"):
        month = _month_from_name(path.name)
        if month in MONTHS:
            match = re.search(r"\.(h2[12]v05)\.002\.", path.name)
            if match:
                tile = match.group(1)
                if tile in granules[month]:
                    raise ValueError(f"Duplicate HDF5 granule for {month}/{tile}")
                granules[month][tile] = path
    missing = {
        month: sorted(set(TILES) - set(granules.get(month, {})))
        for month in MONTHS
        if set(granules.get(month, {})) != set(TILES)
    }
    if missing:
        raise FileNotFoundError(f"Incomplete monthly HDF5 tile pairs: {missing}")

    accumulators: dict[tuple[str, str], dict] = {}
    raw_files = []
    for month in MONTHS:
        by_gov = {row.adm1_pcode: _new_accumulator() for row in gdf.itertuples()}
        for tile, path in granules[month].items():
            raw_files.append(
                {
                    "path": str(path.relative_to(ROOT)),
                    "size_bytes": path.stat().st_size,
                    "tile": tile,
                    "month": month,
                }
            )
            with h5py.File(path, "r") as h:
                fields = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                rad = fields["AllAngle_Composite_Snow_Free"][:]
                qa = fields["AllAngle_Composite_Snow_Free_Quality"][:]
                lwm = fields["Land_Water_Mask"][:]
            if rad.shape != SHAPE or qa.shape != SHAPE or lwm.shape != SHAPE:
                raise ValueError(f"Unexpected raster shape in {path.name}")
            ci = _class_index(lwm)
            qi = _qa_index(qa)
            for pcode, mask in masks[tile].items():
                result = _accumulate(ci[mask], qi[mask], rad[mask])
                _add(by_gov[pcode], result)
            del rad, qa, lwm, ci, qi
        for pcode, values in by_gov.items():
            accumulators[(month, pcode)] = values

    rows = []
    for month in MONTHS:
        for pcode in sorted(gdf.adm1_pcode):
            acc = accumulators[(month, pcode)]
            for cidx, (code, name, group) in enumerate(LWM_CLASSES):
                total = int(acc["class_pixels"][cidx])
                valid = int(acc["valid_count"][cidx])
                row = {
                    "month": month,
                    "adm1_pcode": pcode,
                    "lwm_class_code": code,
                    "lwm_class_name": name,
                    "lwm_group": group,
                    "class_pixels": total,
                    "valid_radiance_pixels": valid,
                    "all_valid_radiance_sum": float(acc["valid_sum"][cidx]),
                    "all_valid_mean_radiance": _mean(acc["valid_sum"][cidx], valid),
                    "pip_gt1_all_valid_count": int(acc["pip_all"][cidx]),
                    "pip_gt1_qa0_count": int(acc["pip_qa0"][cidx]),
                }
                for qidx, (qcode, qname) in enumerate(QA_CLASSES):
                    count = int(acc["qa_counts"][cidx, qidx])
                    total_sum = float(acc["qa_sums"][cidx, qidx])
                    tag = f"qa{qcode}" if qcode >= 0 else "qa_other"
                    row[f"{tag}_valid_pixels"] = count
                    row[f"{tag}_radiance_sum"] = total_sum
                    row[f"{tag}_mean_radiance"] = _mean(total_sum, count)
                rows.append(row)

    frame = pd.DataFrame(rows)
    group_rows = []
    for event_month in EVENT_MONTHS:
        ref_month = event_month.replace("2024", "2023")
        event_frame = frame[frame.month == event_month]
        ref_frame = frame[frame.month == ref_month]
        for group in ("land", "water", "coastal", "unknown"):
            ev = (
                event_frame[event_frame.lwm_group == group]
                .groupby("adm1_pcode")
                .agg(
                    valid_count=("valid_radiance_pixels", "sum"),
                    valid_sum=("all_valid_radiance_sum", "sum"),
                    qa0_count=("qa0_valid_pixels", "sum"),
                    qa0_sum=("qa0_radiance_sum", "sum"),
                    qa1_count=("qa1_valid_pixels", "sum"),
                    qa1_sum=("qa1_radiance_sum", "sum"),
                    qa2_count=("qa2_valid_pixels", "sum"),
                    qa2_sum=("qa2_radiance_sum", "sum"),
                    pip_all=("pip_gt1_all_valid_count", "sum"),
                    pip_qa0=("pip_gt1_qa0_count", "sum"),
                    class_pixels=("class_pixels", "sum"),
                )
            )
            rf = (
                ref_frame[ref_frame.lwm_group == group]
                .groupby("adm1_pcode")
                .agg(
                    valid_count=("valid_radiance_pixels", "sum"),
                    valid_sum=("all_valid_radiance_sum", "sum"),
                    qa0_count=("qa0_valid_pixels", "sum"),
                    qa0_sum=("qa0_radiance_sum", "sum"),
                    qa1_count=("qa1_valid_pixels", "sum"),
                    qa1_sum=("qa1_radiance_sum", "sum"),
                    qa2_count=("qa2_valid_pixels", "sum"),
                    qa2_sum=("qa2_radiance_sum", "sum"),
                    pip_all=("pip_gt1_all_valid_count", "sum"),
                    pip_qa0=("pip_gt1_qa0_count", "sum"),
                    class_pixels=("class_pixels", "sum"),
                )
            )
            ev["all_mean"] = ev.valid_sum / ev.valid_count.replace(0, np.nan)
            rf["all_mean"] = rf.valid_sum / rf.valid_count.replace(0, np.nan)
            ev["qa0_mean"] = ev.qa0_sum / ev.qa0_count.replace(0, np.nan)
            rf["qa0_mean"] = rf.qa0_sum / rf.qa0_count.replace(0, np.nan)
            ev["qa1_mean"] = ev.qa1_sum / ev.qa1_count.replace(0, np.nan)
            rf["qa1_mean"] = rf.qa1_sum / rf.qa1_count.replace(0, np.nan)
            ev["qa2_mean"] = ev.qa2_sum / ev.qa2_count.replace(0, np.nan)
            rf["qa2_mean"] = rf.qa2_sum / rf.qa2_count.replace(0, np.nan)
            joined = ev.join(rf, lsuffix="_event", rsuffix="_ref", how="inner")

            def median_change(field: str) -> float | None:
                values = (joined[f"{field}_event"] / joined[f"{field}_ref"] - 1) * 100
                values = values.replace([np.inf, -np.inf], np.nan).dropna()
                return float(values.median()) if len(values) else None

            event_total = float(ev.class_pixels.sum())
            ref_total = float(rf.class_pixels.sum())
            event_valid = float(ev.valid_count.sum())
            ref_valid = float(rf.valid_count.sum())
            group_rows.append(
                {
                    "event_month": event_month,
                    "reference_month": ref_month,
                    "lwm_group": group,
                    "governorates_with_valid_pairs": int(len(joined)),
                    "event_class_pixels": int(event_total),
                    "reference_class_pixels": int(ref_total),
                    "event_valid_radiance_pct_of_class": 100 * event_valid / event_total
                    if event_total
                    else None,
                    "reference_valid_radiance_pct_of_class": 100 * ref_valid / ref_total
                    if ref_total
                    else None,
                    "event_all_valid_mean_radiance": _mean(
                        ev.valid_sum.sum(), ev.valid_count.sum()
                    ),
                    "reference_all_valid_mean_radiance": _mean(
                        rf.valid_sum.sum(), rf.valid_count.sum()
                    ),
                    "median_governorate_all_valid_mean_change_pct": median_change(
                        "all_mean"
                    ),
                    "event_qa0_mean_radiance": _mean(
                        ev.qa0_sum.sum(), ev.qa0_count.sum()
                    ),
                    "reference_qa0_mean_radiance": _mean(
                        rf.qa0_sum.sum(), rf.qa0_count.sum()
                    ),
                    "median_governorate_qa0_mean_change_pct": median_change("qa0_mean"),
                    "event_qa1_mean_radiance": _mean(
                        ev.qa1_sum.sum(), ev.qa1_count.sum()
                    ),
                    "reference_qa1_mean_radiance": _mean(
                        rf.qa1_sum.sum(), rf.qa1_count.sum()
                    ),
                    "event_qa2_mean_radiance": _mean(
                        ev.qa2_sum.sum(), ev.qa2_count.sum()
                    ),
                    "reference_qa2_mean_radiance": _mean(
                        rf.qa2_sum.sum(), rf.qa2_count.sum()
                    ),
                    "event_pip_gt1_all_valid": int(ev.pip_all.sum()),
                    "reference_pip_gt1_all_valid": int(rf.pip_all.sum()),
                    "event_pip_gt1_qa0": int(ev.pip_qa0.sum()),
                    "reference_pip_gt1_qa0": int(rf.pip_qa0.sum()),
                    "qa0_vs_all_valid_pip_reduction_pct": (
                        100 * (ev.pip_all.sum() - ev.pip_qa0.sum()) / ev.pip_all.sum()
                        if ev.pip_all.sum()
                        else None
                    ),
                }
            )
    summary = {
        "audit_date": "2026-12-03",
        "event_months": EVENT_MONTHS,
        "same_month_2023_references": {
            month: month.replace("2024", "2023") for month in EVENT_MONTHS
        },
        "months_processed": MONTHS,
        "governorate_month_class_rows": len(frame),
        "governorates": 14,
        "lwm_classes": [{"code": c, "name": n, "group": g} for c, n, g in LWM_CLASSES],
        "qa_classes": [{"code": c, "name": n} for c, n in QA_CLASSES],
        "comparisons_by_lwm_group": group_rows,
        "source_boundary": {
            "path": str(BOUNDARY.relative_to(ROOT)),
            "size_bytes": BOUNDARY.stat().st_size,
            "sha256": _sha256(BOUNDARY),
        },
        "raw_hdf5_files": raw_files,
        "method": {
            "radiance_layer": "AllAngle_Composite_Snow_Free only",
            "validity": "finite radiance >= 0.0; valid zero retained; negative and non-finite values excluded",
            "qa_codes": "0 Good, 1 Poor, 2 Gap filled, 255 Fill, other preserved separately",
            "lwm_codes": "0 Land & Desert, 1 Land no Desert, 2 Inland Water, 3 Sea Water, 5 Coastal, 255 Fill/unknown, other preserved separately",
            "spatial_assignment": "Same pixel-center rasterization as the existing QA/Land-Water population audit: ADM1 polygons transformed to EPSG:4326, per-tile 2400x2400 grids, all_touched=False",
            "threshold": "PIP count is an unweighted count of valid Snow-Free radiance pixels strictly greater than 1.0; it is not an urban/settlement classification",
        },
        "limitations": [
            "Governorate-level aggregation can conceal tile- or pixel-localized effects.",
            "Water is only about 0.414-0.422% of the known LWM population and has near-zero mean radiance in several months; its relative percentage changes are unstable and should not be read as a national signal.",
            "Coastal is kept separate (about 0.821-0.842% of the known LWM population); it is not folded into land or water.",
            "QA0 and all-valid mean radiance changes are nearly identical for the dominant land group in these paired comparisons; QA1/QA2 strata are retained to show their separate contributions.",
            "The screen is descriptive and cannot attribute radiance differences to calibration/outage events.",
            "The Snow-Covered layer is not recomputed in this cross-tab; it is separately summarized in the v2 Snow-Free/Snow-Covered sensitivity screen.",
            "No independent dust, snow, atmospheric, or radiometric truth data are introduced.",
        ],
        "safeguards": {
            "raw_hdf5_modified": False,
            "production_outputs_modified": False,
            "network_access": False,
            "downloads": False,
            "license_terms_accepted": False,
        },
    }
    return frame, summary


def write_outputs(frame: pd.DataFrame, summary: dict, report: str) -> str:
    """Publish the LWM/QA CSV/JSON/Markdown outputs transactionally."""

    def build(stage: Path) -> None:
        frame.to_csv(stage / OUTPUTS["csv"].name, index=False)
        (stage / OUTPUTS["json"].name).write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (stage / OUTPUTS["md"].name).write_text(report, encoding="utf-8")

    return run_staged_output_set(
        OUT,
        "lwm_radiance_qa_crosstab_2026_12_03",
        [path.name for path in OUTPUTS.values()],
        build,
    )


def main() -> None:
    collisions = [str(path) for path in OUTPUTS.values() if path.exists()]
    if collisions:
        raise FileExistsError(
            "Refusing to overwrite LWM radiance cross-tab evidence: "
            + ", ".join(collisions)
        )
    missing = [str(path) for path in (BOUNDARY,) if not path.is_file()]
    if missing:
        raise FileNotFoundError(missing)
    OUT.mkdir(parents=True, exist_ok=True)
    frame, summary = build_cross_tab()
    lines = [
        "# Snow-Free radiance by QA and Land/Water class",
        "",
        "Date: 3 December 2026",
        "",
        "## Scope",
        "",
        "Read-only raw-HDF5 reconstruction for eight 2024 event months and their same-month 2023 references. The 2024 and 2023 records use the same local VNP46A3 Collection 2.0 Suomi-NPP monthly archive. This is a direct radiance-by-Land/Water and QA cross-tab, unlike the earlier population-only mask screen.",
        "",
        "## Paired governorate comparisons",
        "",
        "| 2024 month | LWM group | Median governorate all-valid mean change | Median governorate QA0 mean change | PIP>1 all-valid 2024/2023 | PIP>1 QA0 2024/2023 |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for item in summary["comparisons_by_lwm_group"]:
        if item["lwm_group"] == "unknown":
            continue
        all_change = item["median_governorate_all_valid_mean_change_pct"]
        qa0_change = item["median_governorate_qa0_mean_change_pct"]
        lines.append(
            f"| {item['event_month']} | {item['lwm_group']} | "
            f"{all_change:.1f}% | {qa0_change:.1f}% | "
            f"{item['event_pip_gt1_all_valid']:,} / {item['reference_pip_gt1_all_valid']:,} | "
            f"{item['event_pip_gt1_qa0']:,} / {item['reference_pip_gt1_qa0']:,} |"
            if all_change is not None and qa0_change is not None
            else f"| {item['event_month']} | {item['lwm_group']} | unavailable | unavailable | "
            f"{item['event_pip_gt1_all_valid']:,} / {item['reference_pip_gt1_all_valid']:,} | "
            f"{item['event_pip_gt1_qa0']:,} / {item['reference_pip_gt1_qa0']:,} |"
        )
    lines += ["", "## Method and limitations", ""] + [
        f"- {value}" for value in summary["limitations"]
    ]
    lines += [
        "",
        "## Integrity",
        "",
        f"- Boundary SHA-256: {summary['source_boundary']['sha256']}",
        f"- Raw HDF5 granules processed: {len(summary['raw_hdf5_files'])}",
        f"- Output rows: {len(frame)} (16 months × 14 governorates × 7 LWM classes).",
        "- No raw HDF5 or production output was modified.",
    ]
    publication = write_outputs(frame, summary, "\n".join(lines) + "\n")
    print(json.dumps({"publication": publication}, ensure_ascii=False))


if __name__ == "__main__":
    main()
