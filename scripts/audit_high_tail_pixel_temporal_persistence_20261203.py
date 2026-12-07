from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

import geopandas as gpd
import h5py
import numpy as np
import rasterio.features
from rasterio.transform import from_bounds

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
BOUNDARY = ROOT / "data" / "processed" / "boundaries" / "syria_adm.gpkg"
SOURCE_JSON = CLOSURE / "fixed_grid_spatial_cluster_tail_review_2026_12_03.json"
CSV_OUT = CLOSURE / "high_tail_pixel_temporal_persistence_2026_12_03.csv"
JSON_OUT = CLOSURE / "high_tail_pixel_temporal_persistence_2026_12_03.json"
MD_OUT = CLOSURE / "high_tail_pixel_temporal_persistence_2026_12_03.md"
SHAPE = (2400, 2400)
BOUNDS = (40.0, 30.0, 50.0, 40.0)
CELL_Y = 73
CELL_X = 84
GRID_DEGREES = 0.5
FIELDS_PATH = "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_pair(path: Path) -> dict:
    with h5py.File(path, "r") as handle:
        if (
            handle.attrs["PlatformShortName"].decode(errors="replace"),
            handle.attrs["ShortName"].decode(errors="replace"),
            handle.attrs["VersionID"].decode(errors="replace"),
        ) != ("SUOMI-NPP", "VNP46A3", "002"):
            raise ValueError(f"Unexpected platform/product/version: {path.name}")
        fields = handle[FIELDS_PATH]
        lat = fields["lat"][:]
        lon = fields["lon"][:]
        expected_lat = 40.0 - np.arange(2400) * (10.0 / 2400)
        expected_lon = 40.0 + np.arange(2400) * (10.0 / 2400)
        if not np.allclose(lat, expected_lat, atol=1e-8, rtol=0) or not np.allclose(
            lon, expected_lon, atol=1e-8, rtol=0
        ):
            raise ValueError(f"Unexpected embedded geolocation: {path.name}")
        return {
            "radiance": fields["AllAngle_Composite_Snow_Free"][:],
            "quality": fields["AllAngle_Composite_Snow_Free_Quality"][:],
            "num": fields["AllAngle_Composite_Snow_Free_Num"][:],
            "std": fields["AllAngle_Composite_Snow_Free_Std"][:],
            "lwm": fields["Land_Water_Mask"][:],
            "lat": lat,
            "lon": lon,
        }


def build_review() -> tuple[list[dict], dict]:
    source = json.loads(SOURCE_JSON.read_text(encoding="utf-8"))
    cell = source["recurring_high_tail_cell"]
    gdf = gpd.read_file(BOUNDARY, layer="adm1_governorates").to_crs("EPSG:4326")
    if len(gdf) != 14:
        raise ValueError("Expected 14 Syria governorate polygons")
    footprint = rasterio.features.rasterize(
        [(geom, 1) for geom in gdf.geometry if geom is not None and not geom.is_empty],
        out_shape=SHAPE,
        transform=from_bounds(*BOUNDS, SHAPE[1], SHAPE[0]),
        all_touched=False,
    ).astype(bool)
    records: dict[tuple[int, int], dict] = defaultdict(
        lambda: {
            "event": [],
            "reference": [],
            "lat": None,
            "lon": None,
        }
    )
    pair_checks = []
    input_sources = []
    event_items = {
        item["month"]: item for item in cell["source_files"] if item["side"] == "event"
    }
    reference_items = {
        item["month"]: item
        for item in cell["source_files"]
        if item["side"] == "reference"
    }
    reference_month_by_event = {
        item["event_month"]: item["reference_month"]
        for item in cell["tail_metrics_by_month"]
        if item["side"] == "event"
    }
    event_months = sorted(event_items)
    for month in event_months:
        reference_month = reference_month_by_event[month]
        if reference_month not in reference_items:
            raise ValueError(f"Missing reference granule for {month}/{reference_month}")
        pair_items = {
            "event": event_items[month],
            "reference": reference_items[reference_month],
        }
        arrays = {}
        for side in ("event", "reference"):
            item = pair_items[side]
            path = ROOT / item["path"]
            if sha256(path) != item["sha256"]:
                raise ValueError(f"Raw HDF5 source hash changed: {path.name}")
            arrays[side] = _load_pair(path)
            input_sources.append(
                {
                    "month": month,
                    "side": side,
                    "path": item["path"],
                    "sha256": item["sha256"],
                }
            )
        event = arrays["event"]
        reference = arrays["reference"]
        lat_centres = event["lat"] - (10.0 / 2400) / 2.0
        lon_centres = event["lon"] + (10.0 / 2400) / 2.0
        cell_mask = (
            np.floor(lat_centres / GRID_DEGREES).astype(int)[:, None] == CELL_Y
        ) & (np.floor(lon_centres / GRID_DEGREES).astype(int)[None, :] == CELL_X)
        if not np.array_equal(event["lat"], reference["lat"]) or not np.array_equal(
            event["lon"], reference["lon"]
        ):
            raise ValueError(f"Geolocation differs within pair: {month}")
        common_land = (
            footprint
            & cell_mask
            & np.isin(event["lwm"], (0, 1))
            & np.isin(reference["lwm"], (0, 1))
        )
        event_valid = np.isfinite(event["radiance"]) & (event["radiance"] >= 0)
        reference_valid = np.isfinite(reference["radiance"]) & (
            reference["radiance"] >= 0
        )
        common_valid = common_land & event_valid & reference_valid
        indices = np.argwhere(common_valid)
        if len(indices) != 2288:
            raise ValueError(
                f"Common valid support changed for {month}: {len(indices)} != 2288"
            )
        for row, col in indices:
            key = (int(row), int(col))
            item = records[key]
            item["lat"] = float(lat_centres[row])
            item["lon"] = float(lon_centres[col])
            for side, layer in (("event", event), ("reference", reference)):
                item[side].append(
                    {
                        "month": month,
                        "radiance": float(layer["radiance"][row, col]),
                        "qa": int(layer["quality"][row, col]),
                        "num": int(layer["num"][row, col]),
                        "std": float(layer["std"][row, col]),
                    }
                )
        event_values = event["radiance"][common_valid]
        reference_values = reference["radiance"][common_valid]
        event_qa = event["quality"][common_valid]
        event_num = event["num"][common_valid]
        event_std = event["std"][common_valid]
        event_high = event_values > 1000.0
        reference_high = reference_values > 1000.0
        event_high_qa_values, event_high_qa_counts = np.unique(
            event_qa[event_high], return_counts=True
        )
        event_high_qa_distribution = {
            str(int(value)): int(count)
            for value, count in zip(event_high_qa_values, event_high_qa_counts)
        }
        pair_checks.append(
            {
                "event_month": month,
                "reference_month": reference_month,
                "common_valid_pixels": int(common_valid.sum()),
                "event_pixels_gt100": int((event_values > 100).sum()),
                "event_pixels_gt1000": int(event_high.sum()),
                "reference_pixels_gt1000": int(reference_high.sum()),
                "event_gt1000_qa0_pixels": int((event_high & (event_qa == 0)).sum()),
                "event_gt1000_qa_distribution": event_high_qa_distribution,
                "event_gt1000_num_median": float(np.median(event_num[event_high]))
                if event_high.any()
                else None,
                "event_gt1000_std_median": float(np.median(event_std[event_high]))
                if event_high.any()
                else None,
            }
        )
        del arrays

    pixel_rows = []
    for (row, col), item in sorted(records.items()):
        event = item["event"]
        reference = item["reference"]
        event_high = [v for v in event if v["radiance"] > 1000.0]
        event_gt100 = [v for v in event if v["radiance"] > 100.0]
        reference_high = [v for v in reference if v["radiance"] > 1000.0]
        if not event_gt100 and not any(v["radiance"] > 100 for v in reference):
            continue
        event_values = [v["radiance"] for v in event]
        reference_values = [v["radiance"] for v in reference]
        pixel_rows.append(
            {
                "row": row,
                "column": col,
                "latitude": item["lat"],
                "longitude": item["lon"],
                "event_months_gt100": len(event_gt100),
                "event_months_gt500": sum(v["radiance"] > 500 for v in event),
                "event_months_gt1000": len(event_high),
                "reference_months_gt100": sum(v["radiance"] > 100 for v in reference),
                "reference_months_gt500": sum(v["radiance"] > 500 for v in reference),
                "reference_months_gt1000": len(reference_high),
                "event_max": max(event_values),
                "reference_max": max(reference_values),
                "event_median": float(np.median(event_values)),
                "reference_median": float(np.median(reference_values)),
                "event_gt1000_qa0_count": sum(v["qa"] == 0 for v in event_high),
                "event_gt1000_num_median": float(
                    np.median([v["num"] for v in event_high])
                )
                if event_high
                else None,
                "event_gt1000_std_median": float(
                    np.median([v["std"] for v in event_high])
                )
                if event_high
                else None,
            }
        )
    pixel_rows.sort(
        key=lambda row: (
            -row["event_months_gt1000"],
            -row["event_max"],
            row["row"],
            row["column"],
        )
    )
    event_gt1000_total = sum(item["event_pixels_gt1000"] for item in pair_checks)
    reference_gt1000_total = sum(
        item["reference_pixels_gt1000"] for item in pair_checks
    )
    high_tail_keys = {
        key
        for key, item in records.items()
        if any(value["radiance"] > 1000.0 for value in item["event"])
    }
    reference_month_by_pair = {
        item["event_month"]: item["reference_month"] for item in pair_checks
    }
    monthly_pixel_observations = []
    for row, col in sorted(high_tail_keys):
        item = records[(row, col)]
        for side in ("event", "reference"):
            for observation in item[side]:
                monthly_pixel_observations.append(
                    {
                        "row": row,
                        "column": col,
                        "latitude": item["lat"],
                        "longitude": item["lon"],
                        "event_month": observation["month"],
                        "reference_month": reference_month_by_pair[
                            observation["month"]
                        ],
                        "side": side,
                        "radiance": observation["radiance"],
                        "qa": observation["qa"],
                        "num": observation["num"],
                        "std": observation["std"],
                        "exceeds_1000": observation["radiance"] > 1000.0,
                    }
                )
    summary = {
        "audit": "Exact-pixel temporal persistence of the recurring VNP46A3 high-radiance tail cell",
        "date": "2026-12-03",
        "cell_id": cell["cell_id"],
        "grid_center_lat": cell["grid_center_lat"],
        "grid_center_lon": cell["grid_center_lon"],
        "tile": "h22v05",
        "months_compared": len(event_months),
        "granules_compared": len(input_sources),
        "common_valid_pixels_per_month_pair": sorted(
            {item["common_valid_pixels"] for item in pair_checks}
        ),
        "event_gt1000_pixel_months": event_gt1000_total,
        "reference_gt1000_pixel_months": reference_gt1000_total,
        "event_gt1000_qa0_pixels_total": sum(
            item["event_gt1000_qa0_pixels"] for item in pair_checks
        ),
        "event_gt1000_non_qa0_pixels_total": sum(
            item["event_pixels_gt1000"] - item["event_gt1000_qa0_pixels"]
            for item in pair_checks
        ),
        "event_gt1000_qa_distribution_total": {
            key: sum(
                item["event_gt1000_qa_distribution"].get(key, 0) for item in pair_checks
            )
            for key in sorted(
                {
                    key
                    for item in pair_checks
                    for key in item["event_gt1000_qa_distribution"]
                }
            )
        },
        "unique_pixels_event_gt100": sum(
            row["event_months_gt100"] > 0 for row in pixel_rows
        ),
        "unique_pixels_event_gt1000": sum(
            row["event_months_gt1000"] > 0 for row in pixel_rows
        ),
        "pixels_event_gt1000_in_2plus_months": sum(
            row["event_months_gt1000"] >= 2 for row in pixel_rows
        ),
        "pixels_event_gt1000_in_4plus_months": sum(
            row["event_months_gt1000"] >= 4 for row in pixel_rows
        ),
        "maximum_event_gt1000_month_persistence": max(
            (row["event_months_gt1000"] for row in pixel_rows), default=0
        ),
        "monthly_pair_checks": pair_checks,
        "persistent_pixels": pixel_rows,
        "high_tail_pixel_monthly_observations": monthly_pixel_observations,
        "input_sources": input_sources,
        "method": "Reused the exact 0.5-degree cell index, Syria polygon rasterization (all_touched=False), known-land LWM codes 0/1 intersection, and common valid-radiance support from the prior paired-pixel review. A pixel is the same HDF5 row/column across all month pairs. QA, Num and Std are descriptive fields, not independent validation.",
        "limitations": [
            "The same-pixel recurrence is temporal persistence in the product, not proof of a physical light source or a calibration artifact.",
            "A high value may reflect real persistent lighting, temporary operations, stray light, residual atmospheric effects, or another cause; no independent source was used to classify it.",
            "The 2023 same-month reference is a one-year comparison, not a long-term climatology.",
            "No raw HDF5 or production output was modified.",
        ],
        "raw_or_production_files_modified": False,
        "network_access": False,
        "downloads": False,
        "license_terms_accepted": False,
        "release_status": "PARTIALLY_COMPLETE",
    }
    return pixel_rows, summary


def render_markdown(summary: dict) -> str:
    lines = [
        "# Exact-pixel temporal persistence of the high-radiance tail",
        "",
        "**Date:** 2026-12-03  ",
        f"**Cell:** {summary['cell_id']} (centre {summary['grid_center_lat']}°N, {summary['grid_center_lon']}°E), tile h22v05.",
        "",
        f"- Event/reference month pairs: **{summary['months_compared']}**.",
        f"- Granules checked: **{summary['granules_compared']}**.",
        f"- Common valid Syria known-land pixels per pair: **{summary['common_valid_pixels_per_month_pair']}**.",
        f"- 2024 event pixel-months above 1,000 nW/(cm² sr): **{summary['event_gt1000_pixel_months']}**.",
        f"- 2023 reference pixel-months above 1,000 nW/(cm² sr): **{summary['reference_gt1000_pixel_months']}**.",
        f"- Unique pixels above 1,000 in at least one 2024 month: **{summary['unique_pixels_event_gt1000']}**.",
        f"- Same pixels above 1,000 in at least two 2024 months: **{summary['pixels_event_gt1000_in_2plus_months']}**.",
        f"- Same pixels above 1,000 in at least four 2024 months: **{summary['pixels_event_gt1000_in_4plus_months']}**.",
        f"- Longest exact-pixel persistence above 1,000: **{summary['maximum_event_gt1000_month_persistence']} of 8 months**.",
        f"- QA classes among event pixels above 1,000: **{summary['event_gt1000_qa_distribution_total']}** (QA0 {summary['event_gt1000_qa0_pixels_total']}; non-QA0 {summary['event_gt1000_non_qa0_pixels_total']}).",
        "",
        "## Monthly paired counts",
        "",
        "| Event month | Common pixels | Event >1000 | Reference >1000 | Event QA0 among >1000 |",
        "|---|---:|---:|---:|---:|",
    ]
    for item in summary["monthly_pair_checks"]:
        lines.append(
            f"| {item['event_month']} | {item['common_valid_pixels']} | "
            f"{item['event_pixels_gt1000']} | {item['reference_pixels_gt1000']} | "
            f"{item['event_gt1000_qa0_pixels']} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "The exact row/column persistence check identifies whether the elevated tail recurs at the same pixels rather than only somewhere within the 0.5-degree cell. This is a product-level temporal pattern, not a source identification. QA0 does not independently validate radiometric correctness, and Num/Std do not establish the cause. The 2023 reference is only a same-month one-year comparator, not a climatological baseline.",
            "",
            "- No flare, industrial site, artifact or calibration defect is asserted.",
            "- No production correction is proposed from this screen.",
            "- No raw or production file was modified; no network, downloads or license acceptance.",
            "- Release remains PARTIALLY_COMPLETE.",
            "",
        ]
    )
    return "\n".join(lines)


def write_outputs(rows: list[dict], summary: dict) -> str:
    """Publish the temporal persistence CSV/JSON/Markdown set transactionally."""

    def build(stage: Path) -> None:
        with (stage / CSV_OUT.name).open(
            "w", encoding="utf-8-sig", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        (stage / JSON_OUT.name).write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (stage / MD_OUT.name).write_text(render_markdown(summary), encoding="utf-8")

    return run_staged_output_set(
        CLOSURE,
        "high_tail_pixel_temporal_persistence_2026_12_03",
        [CSV_OUT.name, JSON_OUT.name, MD_OUT.name],
        build,
    )


def main() -> None:
    if any(path.exists() for path in (CSV_OUT, JSON_OUT, MD_OUT)):
        raise FileExistsError(
            "Refusing to overwrite high-tail pixel persistence evidence"
        )
    rows, summary = build_review()
    publication = write_outputs(rows, summary)
    print(
        json.dumps(
            {
                "months": summary["months_compared"],
                "granules": summary["granules_compared"],
                "common_pixels": summary["common_valid_pixels_per_month_pair"],
                "event_gt1000_pixel_months": summary["event_gt1000_pixel_months"],
                "reference_gt1000_pixel_months": summary[
                    "reference_gt1000_pixel_months"
                ],
                "unique_pixels_event_gt1000": summary["unique_pixels_event_gt1000"],
                "pixels_event_gt1000_in_2plus_months": summary[
                    "pixels_event_gt1000_in_2plus_months"
                ],
                "pixels_event_gt1000_in_4plus_months": summary[
                    "pixels_event_gt1000_in_4plus_months"
                ],
                "maximum_persistence": summary[
                    "maximum_event_gt1000_month_persistence"
                ],
                "event_gt1000_qa_distribution": summary[
                    "event_gt1000_qa_distribution_total"
                ],
                "publication": publication,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
