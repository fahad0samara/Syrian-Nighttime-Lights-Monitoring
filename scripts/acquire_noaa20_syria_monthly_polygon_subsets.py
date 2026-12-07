from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import struct
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import geopandas as gpd
import h5py
import numpy as np
import requests
from scipy.stats import spearmanr
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
OUT_DIR = CLOSURE / "noaa20_syria_polygon_subsets_2023_01_2025_05_2026_12_05"
CMR_URL = "https://cmr.earthdata.nasa.gov/search/granules.json"
COLLECTION_ID = "C3860058910-LAADS"
TEMPORAL = "2023-01-01T00:00:00Z,2025-05-31T23:59:59Z"
BBOX = "35.6139,32.3164,42.3851,37.3192"
DOI = "10.5067/VIIRS/VJ146A3.002"
VARIABLES = (
    "AllAngle_Composite_Snow_Free",
    "AllAngle_Composite_Snow_Free_Quality",
    "AllAngle_Composite_Snow_Free_Num",
    "DNB_Platform",
    "Land_Water_Mask",
)
TILE_WINDOWS = {
    "h21v05": {"row_start": 643, "row_end": 1843, "col_start": 1347, "col_end": 2399},
    "h22v05": {"row_start": 643, "row_end": 1843, "col_start": 0, "col_end": 571},
}
EXPECTED_MONTHS = 29
SAFETY_FLOOR_BYTES = int(1.5 * 1_000_000_000)


def load_token() -> str:
    env_path = ROOT / ".env"
    if not env_path.is_file():
        raise RuntimeError("Project .env is missing; no token was read.")
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key, value = stripped.split("=", 1)
            if key.strip() == "EARTHDATA_TOKEN":
                token = value.strip().strip('"').strip("'")
                if token:
                    return token
    raise RuntimeError("EARTHDATA_TOKEN is not configured.")


def expected_months() -> list[str]:
    result = []
    cursor = date(2023, 1, 1)
    while cursor <= date(2025, 5, 1):
        result.append(cursor.strftime("%Y-%m"))
        cursor = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
    return result


def granule_date(granule_id: str) -> date | None:
    match = re.search(r"VJ146A3\.A(\d{4})(\d{3})\.", granule_id)
    if not match:
        return None
    return date(int(match.group(1)), 1, 1) + timedelta(days=int(match.group(2)) - 1)


def fetch_inventory(session: requests.Session) -> list[dict]:
    response = session.get(
        CMR_URL,
        params={
            "collection_concept_id": COLLECTION_ID,
            "temporal": TEMPORAL,
            "bounding_box": BBOX,
            "page_size": 2000,
        },
        timeout=120,
    )
    response.raise_for_status()
    records = []
    for entry in response.json().get("feed", {}).get("entry", []):
        granule_id = entry.get("producer_granule_id", "")
        match = re.search(r"VJ146A3\.A\d{7}\.(h\d{2}v\d{2})\.", granule_id)
        day = granule_date(granule_id)
        if not match or day is None or match.group(1) not in TILE_WINDOWS:
            continue
        if not (date(2023, 1, 1) <= day <= date(2025, 5, 31)):
            continue
        links = [
            link.get("href", "")
            for link in entry.get("links", [])
            if "opendap" in link.get("href", "").lower()
        ]
        if len(links) != 1 or not links[0].endswith(".html"):
            raise ValueError(
                f"Expected exactly one LAADS OPeNDAP link for {granule_id}."
            )
        records.append(
            {
                "month": day.strftime("%Y-%m"),
                "date": day.isoformat(),
                "tile": match.group(1),
                "granule_id": granule_id,
                "size_mb": float(entry.get("granule_size", 0.0)),
                "opendap_page": links[0],
                "opendap_file": links[0][:-5],
            }
        )
    counts = Counter((item["month"], item["tile"]) for item in records)
    problems = [
        (month, tile, counts[(month, tile)])
        for month in expected_months()
        for tile in TILE_WINDOWS
        if counts[(month, tile)] != 1
    ]
    if problems or len(records) != EXPECTED_MONTHS * len(TILE_WINDOWS):
        raise ValueError(
            f"CMR Syria tile/month inventory incomplete or duplicated: {problems}"
        )
    return sorted(records, key=lambda item: (item["month"], item["tile"]))


def decode_dods(payload: bytes) -> dict[str, np.ndarray]:
    marker = payload.find(b"Data:")
    if marker < 0:
        raise ValueError("OPeNDAP DODS response has no Data section.")
    header = payload[:marker].decode("ascii", errors="replace")
    data = payload[marker + len(b"Data:") :].lstrip(b"\r\n")
    pattern = re.compile(r"\s*(UInt16|Float32|Byte)\s+([^;]+)\[(\d+)\]\[(\d+)\];")
    descriptors = pattern.findall(header)
    if not descriptors or len(descriptors) > len(VARIABLES):
        raise ValueError(f"Unexpected DODS array count: found {len(descriptors)}.")
    arrays = {}
    offset = 0
    for data_type, path, rows_text, cols_text in descriptors:
        rows, cols = int(rows_text), int(cols_text)
        count = rows * cols
        if offset + 8 > len(data):
            raise ValueError("Truncated DODS array dimension header.")
        encoded_counts = struct.unpack(">II", data[offset : offset + 8])
        offset += 8
        if encoded_counts != (count, count):
            raise ValueError(
                f"Unexpected DODS array count for {path}: {encoded_counts}, expected {count}."
            )
        name = path.split("/")[-1]
        if data_type == "UInt16":
            size = count * 4
            values = np.frombuffer(
                data, dtype=">u4", count=count, offset=offset
            ).astype(np.uint16)
        elif data_type == "Float32":
            size = count * 4
            values = np.frombuffer(
                data, dtype=">f4", count=count, offset=offset
            ).astype(np.float32)
        else:
            size = count
            values = np.frombuffer(data, dtype="u1", count=count, offset=offset).copy()
        padding = (-size) % 4 if data_type == "Byte" else 0
        if offset + size + padding > len(data):
            raise ValueError(f"Truncated DODS values for {name}.")
        offset += size + padding
        arrays[name] = values.reshape(rows, cols)
    if offset != len(data):
        raise ValueError(f"Unparsed DODS trailing bytes: {len(data) - offset}.")
    if not set(arrays).issubset(set(VARIABLES)):
        raise ValueError(
            f"DODS variables differ from supported schema: {sorted(arrays)}"
        )
    return arrays


def fetch_subset(
    session: requests.Session, headers: dict[str, str], record: dict
) -> tuple[dict, int]:
    window = TILE_WINDOWS[record["tile"]]
    row0, row1 = window["row_start"], window["row_end"]
    col0, col1 = window["col_start"], window["col_end"]
    constraints = []
    for variable in VARIABLES:
        encoded = (
            ("/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/" + variable)
            .replace("/", "%2F")
            .replace(" ", "%20")
        )
        constraints.append(f"{encoded}[{row0}:{row1}][{col0}:{col1}]")
    response = session.get(
        record["opendap_file"] + ".dods?" + ",".join(constraints),
        headers=headers,
        timeout=240,
    )
    response.raise_for_status()
    arrays = decode_dods(response.content)
    if set(arrays) != set(VARIABLES):
        raise ValueError(
            "OPeNDAP response did not contain every requested science/QA array."
        )
    expected_shape = (row1 - row0 + 1, col1 - col0 + 1)
    if any(array.shape != expected_shape for array in arrays.values()):
        raise ValueError(f"Unexpected subset shape for {record['granule_id']}.")
    return arrays, len(response.content)


def _summary(record: dict, noaa: dict, snpp: dict) -> dict:
    a = noaa["AllAngle_Composite_Snow_Free"].astype(np.float64)
    b = snpp["AllAngle_Composite_Snow_Free"].astype(np.float64)
    valid = (
        np.isfinite(a)
        & np.isfinite(b)
        & (a >= 0)
        & (b >= 0)
        & (a != -999.9)
        & (b != -999.9)
    )
    x, y = a[valid], b[valid]
    qa = (
        valid
        & (noaa["AllAngle_Composite_Snow_Free_Quality"] == 0)
        & (snpp["AllAngle_Composite_Snow_Free_Quality"] == 0)
    )
    qx, qy = a[qa], b[qa]
    sample_x, sample_y = (
        x[:: max(1, len(x) // 20000 or 1)],
        y[:: max(1, len(y) // 20000 or 1)],
    )
    spearman = None
    if len(sample_x) >= 3 and np.std(sample_x) > 0 and np.std(sample_y) > 0:
        spearman = float(spearmanr(sample_x, sample_y).statistic)
    pearson = None
    if len(x) > 1 and np.std(x) > 0 and np.std(y) > 0:
        pearson = float(np.corrcoef(x, y)[0, 1])
    qa_pearson = None
    if len(qx) > 1 and np.std(qx) > 0 and np.std(qy) > 0:
        qa_pearson = float(np.corrcoef(qx, qy)[0, 1])
    return {
        "month": record["month"],
        "tile": record["tile"],
        "granule_id": record["granule_id"],
        "paired_valid_radiance_pixels": int(valid.sum()),
        "all_valid_noaa20_median": float(np.median(x)) if len(x) else None,
        "all_valid_snpp_median": float(np.median(y)) if len(y) else None,
        "all_valid_bias_noaa20_minus_snpp": float(np.mean(x - y)) if len(x) else None,
        "all_valid_mae": float(np.mean(np.abs(x - y))) if len(x) else None,
        "all_valid_pearson_r": pearson,
        "all_valid_spearman_r_systematic_sample": spearman,
        "qa0_paired_pixels": int(qa.sum()),
        "qa0_noaa20_median": float(np.median(qx)) if len(qx) else None,
        "qa0_snpp_median": float(np.median(qy)) if len(qy) else None,
        "qa0_mae": float(np.mean(np.abs(qx - qy))) if len(qx) else None,
        "qa0_pearson_r": qa_pearson,
        "noaa20_quality_counts": {
            str(k): int(v)
            for k, v in Counter(
                noaa["AllAngle_Composite_Snow_Free_Quality"].ravel()
            ).items()
        },
        "snpp_quality_counts": {
            str(k): int(v)
            for k, v in Counter(
                snpp["AllAngle_Composite_Snow_Free_Quality"].ravel()
            ).items()
        },
        "noaa20_num_median": float(np.median(noaa["AllAngle_Composite_Snow_Free_Num"])),
        "snpp_num_median": float(np.median(snpp["AllAngle_Composite_Snow_Free_Num"])),
        "noaa20_platform_counts": {
            str(k): int(v) for k, v in Counter(noaa["DNB_Platform"].ravel()).items()
        },
        "snpp_platform_counts": {
            str(k): int(v) for k, v in Counter(snpp["DNB_Platform"].ravel()).items()
        },
        "noaa20_land_water_counts": {
            str(k): int(v) for k, v in Counter(noaa["Land_Water_Mask"].ravel()).items()
        },
        "snpp_land_water_counts": {
            str(k): int(v) for k, v in Counter(snpp["Land_Water_Mask"].ravel()).items()
        },
    }


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_csv_exclusive(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _evidence_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def build_governorate_masks(mask_dir: Path) -> dict:
    boundary_path = ROOT / "data/processed/boundaries/syria_adm.gpkg"
    adm0 = gpd.read_file(boundary_path, layer="adm0_national")
    adm1 = gpd.read_file(boundary_path, layer="adm1_governorates")
    if len(adm0) != 1 or len(adm1) != 14:
        raise ValueError("Expected one national polygon and 14 governorate polygons.")
    if str(adm0.crs).upper() != "EPSG:4326" or str(adm1.crs).upper() != "EPSG:4326":
        raise ValueError("Boundary GeoPackage layers must use EPSG:4326.")
    if not all(adm1.geometry.is_valid) or not adm0.geometry.iloc[0].is_valid:
        raise ValueError("Invalid Syria boundary geometry.")
    union = unary_union(adm1.geometry)
    symmetric_difference_area = float(
        union.symmetric_difference(adm0.geometry.iloc[0]).area
    )
    if symmetric_difference_area > 1e-10:
        raise ValueError(
            f"ADM1 polygons do not reconcile to ADM0; symmetric difference={symmetric_difference_area}."
        )
    step = 10.0 / 2400.0
    codebook = {
        str(index + 1): {
            "adm1_pcode": str(row["adm1_pcode"]),
            "adm1_name": str(row["adm1_name"]),
        }
        for index, (_, row) in enumerate(adm1.iterrows())
    }
    shapes = [(geometry, index + 1) for index, geometry in enumerate(adm1.geometry)]
    tile_summaries = {}
    for tile, window in TILE_WINDOWS.items():
        longitude_origin = 30.0 if tile == "h21v05" else 40.0
        transform = from_origin(
            longitude_origin + window["col_start"] * step,
            40.0 - window["row_start"] * step,
            step,
            step,
        )
        shape = (
            window["row_end"] - window["row_start"] + 1,
            window["col_end"] - window["col_start"] + 1,
        )
        mask = rasterize(
            shapes,
            out_shape=shape,
            transform=transform,
            fill=0,
            dtype="uint8",
            all_touched=False,
        )
        mask_path = mask_dir / f"governorate_mask_{tile}.npy"
        if mask_path.exists():
            raise FileExistsError(mask_path)
        with mask_path.open("xb") as stream:
            np.save(stream, mask, allow_pickle=False)
        values, counts = np.unique(mask, return_counts=True)
        tile_summaries[tile] = {
            "shape": list(shape),
            "mask_path": _evidence_path(mask_path),
            "inside_syria_pixel_centers": int(np.count_nonzero(mask)),
            "outside_syria_window_pixels": int(np.count_nonzero(mask == 0)),
            "governorate_pixel_counts": {
                codebook[str(int(value))]["adm1_pcode"]: int(count)
                for value, count in zip(values, counts)
                if value != 0
            },
        }
    codebook_path = mask_dir / "governorate_codebook.json"
    with codebook_path.open("x", encoding="utf-8") as stream:
        json.dump(codebook, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    return {
        "boundary_source": "data/processed/boundaries/syria_adm.gpkg",
        "boundary_layers": {
            "national": "adm0_national",
            "governorates": "adm1_governorates",
        },
        "boundary_crs": "EPSG:4326",
        "adm1_count": len(adm1),
        "adm0_adm1_symmetric_difference_area_degrees2": symmetric_difference_area,
        "rasterization": "Pixel-centre inclusion (rasterio.features.rasterize, all_touched=False)",
        "grid": {
            "projection": "HE5_GCTP_GEO",
            "tile_pixel_size_degrees": step,
            "tile_upper_left_latitude": 40.0,
        },
        "codebook": _evidence_path(codebook_path),
        "tiles": tile_summaries,
        "total_syria_pixel_centers": sum(
            x["inside_syria_pixel_centers"] for x in tile_summaries.values()
        ),
    }


def main() -> None:
    if OUT_DIR.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing subset directory: {OUT_DIR}"
        )
    before = shutil.disk_usage(ROOT).free
    # Uncompressed XDR upper-bound estimate for the requested 5 fields.
    pixels_per_month = sum(
        (w["row_end"] - w["row_start"] + 1) * (w["col_end"] - w["col_start"] + 1)
        for w in TILE_WINDOWS.values()
    )
    estimated_bytes = pixels_per_month * EXPECTED_MONTHS * 11
    if before - estimated_bytes < SAFETY_FLOOR_BYTES:
        raise RuntimeError(
            "Refusing subset acquisition: conservative estimate would breach the 1.5 GB safety floor."
        )
    token = load_token()
    session = requests.Session()
    headers = {"Authorization": f"Bearer {token}"}
    inventory = fetch_inventory(session)
    OUT_DIR.mkdir(parents=True, exist_ok=False)
    subset_dir = OUT_DIR / "npz_subsets"
    subset_dir.mkdir()
    mask_dir = OUT_DIR / "masks"
    mask_dir.mkdir()
    mask_summary = build_governorate_masks(mask_dir)
    summaries = []
    file_records = []
    for index, record in enumerate(inventory, start=1):
        noaa, response_bytes = fetch_subset(session, headers, record)
        snpp_matches = sorted(
            (ROOT / "data/raw/rasters").glob(
                f"VNP46A3.A{record['granule_id'].split('.A')[1][:7]}.{record['tile']}.002.*.h5"
            )
        )
        if len(snpp_matches) != 1:
            raise ValueError(
                f"Expected one local SNPP counterpart for {record['granule_id']}; found {len(snpp_matches)}."
            )
        snpp_path = snpp_matches[0]
        with h5py.File(snpp_path, "r") as handle:
            group = handle["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            snpp = {
                name: group[name][
                    TILE_WINDOWS[record["tile"]]["row_start"] : TILE_WINDOWS[
                        record["tile"]
                    ]["row_end"]
                    + 1,
                    TILE_WINDOWS[record["tile"]]["col_start"] : TILE_WINDOWS[
                        record["tile"]
                    ]["col_end"]
                    + 1,
                ]
                for name in VARIABLES
            }
        shape = next(iter(noaa.values())).shape
        if any(value.shape != shape for value in snpp.values()):
            raise ValueError(
                f"NOAA-20/SNPP subset shapes differ for {record['month']} {record['tile']}."
            )
        if set(np.unique(noaa["DNB_Platform"])) != {1}:
            raise ValueError(
                f"NOAA-20 platform code is not exclusively 1 for {record['granule_id']}."
            )
        if set(np.unique(snpp["DNB_Platform"])) != {0}:
            raise ValueError(
                f"Local SNPP platform code is not exclusively 0 for {snpp_path.name}."
            )
        summary = _summary(record, noaa, snpp)
        summary["snpp_granule_id"] = snpp_path.name
        summary["opendap_response_bytes"] = response_bytes
        summaries.append(summary)
        subset_name = f"{record['month']}_{record['tile']}.npz"
        final_path = subset_dir / subset_name
        part_path = subset_dir / (subset_name + ".part")
        if final_path.exists() or part_path.exists():
            raise FileExistsError(final_path)
        try:
            with part_path.open("xb") as stream:
                np.savez_compressed(stream, **noaa)
                stream.flush()
            part_path.replace(final_path)
        except Exception:
            part_path.unlink(missing_ok=True)
            raise
        file_records.append(
            {
                "path": str(final_path.relative_to(ROOT)).replace("\\", "/"),
                "bytes": final_path.stat().st_size,
                "sha256": sha256(final_path),
                "source_granule_id": record["granule_id"],
                "snpp_comparison_granule_id": snpp_path.name,
                "tile": record["tile"],
                "month": record["month"],
                "shape": list(shape),
            }
        )
        print(
            f"[{index:02d}/58] {record['month']} {record['tile']} subset saved ({final_path.stat().st_size} bytes)",
            flush=True,
        )
    fields = list(summaries[0])
    summary_csv = OUT_DIR / "noaa20_snpp_29_month_tile_window_diagnostics.csv"
    write_csv_exclusive(summary_csv, fields, summaries)
    inventory_csv = OUT_DIR / "noaa20_cmr_syria_tile_inventory.csv"
    write_csv_exclusive(inventory_csv, list(inventory[0]), inventory)
    after = shutil.disk_usage(ROOT).free
    payload = {
        "audit": "NOAA-20 VJ146A3 Syria ADM1 polygon-window monthly OPeNDAP subset acquisition",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "collection": {
            "short_name": "VJ146A3",
            "concept_id": COLLECTION_ID,
            "version": "002",
            "doi": DOI,
        },
        "cmr_query": {
            "temporal": TEMPORAL,
            "bounding_box_wsen": BBOX,
            "http_status": 200,
        },
        "coverage": {
            "months": EXPECTED_MONTHS,
            "first_month": "2023-01",
            "last_month": "2025-05",
            "tiles": list(TILE_WINDOWS),
            "granules": len(inventory),
            "tile_month_pairs": len(file_records),
            "bounding_window_pixels_per_month": pixels_per_month,
            "bounding_window_pixel_months": pixels_per_month * EXPECTED_MONTHS,
            "syria_pixel_centers_per_month": mask_summary["total_syria_pixel_centers"],
            "syria_pixel_months": mask_summary["total_syria_pixel_centers"]
            * EXPECTED_MONTHS,
            "tile_windows": TILE_WINDOWS,
            "variables": list(VARIABLES),
            "noaa20_platform_code": 1,
            "snpp_platform_code": 0,
        },
        "polygon_mask": mask_summary,
        "acquisition": {
            "method": "Authenticated LAADS OPeNDAP DODS binary array constraints",
            "subset_only": True,
            "full_granule_downloads": 0,
            "files": file_records,
            "uncompressed_estimate_bytes": estimated_bytes,
            "subset_npz_total_bytes": sum(item["bytes"] for item in file_records),
        },
        "storage": {
            "free_bytes_before": before,
            "free_gb_decimal_before": round(before / 1e9, 6),
            "free_bytes_after": after,
            "free_gb_decimal_after": round(after / 1e9, 6),
            "safety_floor_gb_decimal": 1.5,
        },
        "summary_csv": str(summary_csv.relative_to(ROOT)).replace("\\", "/"),
        "inventory_csv": str(inventory_csv.relative_to(ROOT)).replace("\\", "/"),
        "interpretation": [
            "These are bounding-window subsets for the exact ADM1 mask; the downstream polygon-masked audit, not the window diagnostics, is the authoritative Syria-only comparison.",
            "Radiance comparisons retain QA0-only metrics separately from all valid radiance; QA, Num, platform and Land/Water fields remain separate.",
            "This is a same-product-family cross-platform consistency audit, not independent validation or proof of platform equivalence.",
            "No correction factor, mask change or production indicator update is applied.",
        ],
        "scientific_gate": "OPEN_PENDING_POLYGON_MASKED_FULL_SERIES_STATISTICAL_REVIEW",
        "production_outputs_modified": False,
        "existing_raw_snpp_granules_modified": False,
        "license_terms_accepted_by_script": False,
    }
    json_path = OUT_DIR / "noaa20_syria_monthly_subsets_2023_01_2025_05.json"
    with json_path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    md_path = OUT_DIR / "noaa20_syria_monthly_subsets_2023_01_2025_05.md"
    lines = [
        "# NOAA-20 Syria ADM1 polygon-window monthly subset acquisition ? 5 December 2026",
        "",
        f"- Coverage: {len(inventory)} granules, {EXPECTED_MONTHS} months, h21v05+h22v05.",
        f"- Bounding-window pixel-months: {pixels_per_month * EXPECTED_MONTHS:,}; exact ADM1 pixel centres per month: {mask_summary['total_syria_pixel_centers']:,}.",
        f"- Stored regional subset arrays: {sum(item['bytes'] for item in file_records):,} bytes across {len(file_records)} compressed NPZ files.",
        "- ADM1 pixel-centre masks are stored per tile; ADM1 polygons reconcile exactly to the ADM0 polygon.",
        "- No full granules downloaded; no production outputs modified.",
        "",
        "## Monthly/tile comparison",
        "",
        "| Month | Tile | Valid pairs | Pearson r | Spearman r (systematic sample) | Bias | MAE | QA0 pairs | QA0 MAE |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for item in summaries:
        lines.append(
            f"| {item['month']} | {item['tile']} | {item['paired_valid_radiance_pixels']} | "
            f"{item['all_valid_pearson_r'] if item['all_valid_pearson_r'] is not None else 'NA'} | "
            f"{item['all_valid_spearman_r_systematic_sample'] if item['all_valid_spearman_r_systematic_sample'] is not None else 'NA'} | "
            f"{item['all_valid_bias_noaa20_minus_snpp'] if item['all_valid_bias_noaa20_minus_snpp'] is not None else 'NA'} | "
            f"{item['all_valid_mae'] if item['all_valid_mae'] is not None else 'NA'} | "
            f"{item['qa0_paired_pixels']} | {item['qa0_mae'] if item['qa0_mae'] is not None else 'NA'} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "These results compare two related Black Marble products and cannot independently validate the nighttime radiance record. The full-series statistics are descriptive; any platform adjustment would require separate methodological approval and validation. The platform-comparability gate remains open pending statistical review and independent evidence.",
            "",
        ]
    )
    with md_path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines))
    print(
        json.dumps(
            {
                "status": "SUCCESS",
                "granules": len(inventory),
                "pixel_months": pixels_per_month * EXPECTED_MONTHS,
                "npz_files": len(file_records),
                "npz_bytes": sum(item["bytes"] for item in file_records),
                "free_gb_decimal_after": round(after / 1e9, 6),
                "output_dir": str(OUT_DIR),
                "summary_csv": str(summary_csv),
                "evidence_json": str(json_path),
                "scientific_gate": payload["scientific_gate"],
                "production_outputs_modified": False,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
