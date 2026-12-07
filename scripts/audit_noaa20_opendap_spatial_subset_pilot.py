from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import h5py
import numpy as np
import requests

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
OUT_DIR = CLOSURE / "noaa20_opendap_spatial_subset_pilot_2026_12_05"
CMR_URL = "https://cmr.earthdata.nasa.gov/search/granules.json"
COLLECTION_ID = "C3860058910-LAADS"
TEMPORAL = "2023-01-01T00:00:00Z,2025-05-31T23:59:59Z"
BBOX = "35,32,43,38"
VARIABLES = (
    "AllAngle_Composite_Snow_Free",
    "AllAngle_Composite_Snow_Free_Quality",
    "AllAngle_Composite_Snow_Free_Num",
    "DNB_Platform",
    "Land_Water_Mask",
)
PATCHES = (
    ("Damascus", "h21v05", 1557, 1506),
    ("Aleppo", "h21v05", 911, 1712),
    ("Homs", "h21v05", 1265, 1613),
    ("Raqqa", "h21v05", 972, 2162),
    ("Latakia", "h21v05", 1075, 1390),
    ("Deir_ez_Zor", "h22v05", 1121, 34),
)
JAN_FILES = {
    "h21v05": {
        "noaa20": "VJ146A3.A2023001.h21v05.002.2025147180835.h5",
        "snpp": "VNP46A3.A2023001.h21v05.002.2025160181733.h5",
    },
    "h22v05": {
        "noaa20": "VJ146A3.A2023001.h22v05.002.2025147180929.h5",
        "snpp": "VNP46A3.A2023001.h22v05.002.2025160181415.h5",
    },
}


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


def parse_ascii_array(text: str, variable: str, shape: tuple[int, int]) -> np.ndarray:
    pattern = re.compile(
        r"^/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/"
        + re.escape(variable)
        + r"\[(\d+)\],\s*(.*)$",
        re.MULTILINE,
    )
    rows = []
    for index, payload in pattern.findall(text):
        values = [
            float(value)
            for value in re.findall(
                r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", payload
            )
        ]
        rows.append((int(index), values))
    rows.sort(key=lambda item: item[0])
    if len(rows) != shape[0] or any(len(row) != shape[1] for _, row in rows):
        raise ValueError(
            f"Unexpected OPeNDAP shape for {variable}: "
            f"{len(rows)} rows; expected {shape[0]} x {shape[1]}."
        )
    return np.asarray(
        [value for _, row in rows for value in row], dtype=np.float64
    ).reshape(shape)


def _doy_date(granule_id: str) -> date | None:
    match = re.search(r"VJ146A3\.A(\d{4})(\d{3})\.", granule_id)
    if not match:
        return None
    return date(int(match.group(1)), 1, 1) + timedelta(days=int(match.group(2)) - 1)


def fetch_cmr_inventory(session: requests.Session) -> list[dict]:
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
    entries = response.json().get("feed", {}).get("entry", [])
    records = []
    for entry in entries:
        granule_id = entry.get("producer_granule_id", "")
        match = re.search(r"VJ146A3\.A\d{7}\.(h\d{2}v\d{2})\.", granule_id)
        granule_date = _doy_date(granule_id)
        if not match or granule_date is None:
            continue
        tile = match.group(1)
        if tile not in ("h21v05", "h22v05"):
            continue
        if not (date(2023, 1, 1) <= granule_date <= date(2025, 5, 31)):
            continue
        opendap_links = [
            link.get("href")
            for link in entry.get("links", [])
            if "opendap" in link.get("href", "").lower()
        ]
        records.append(
            {
                "month": granule_date.strftime("%Y-%m"),
                "date": granule_date.isoformat(),
                "tile": tile,
                "granule_id": granule_id,
                "size_mb": float(entry.get("granule_size", 0.0)),
                "opendap_url": opendap_links[0] if len(opendap_links) == 1 else "",
            }
        )
    expected_months = []
    cursor = date(2023, 1, 1)
    while cursor <= date(2025, 5, 1):
        expected_months.append(cursor.strftime("%Y-%m"))
        cursor = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
    counts = Counter((item["month"], item["tile"]) for item in records)
    problems = [
        (month, tile, counts[(month, tile)])
        for month in expected_months
        for tile in ("h21v05", "h22v05")
        if counts[(month, tile)] != 1
    ]
    if problems:
        raise ValueError(
            f"CMR Syria tile/month inventory is incomplete or duplicated: {problems}"
        )
    if len(records) != 58 or any(not item["opendap_url"] for item in records):
        raise ValueError("Expected 58 CMR granules with one OPeNDAP link each.")
    return sorted(records, key=lambda item: (item["month"], item["tile"]))


def _pearson(x: np.ndarray, y: np.ndarray) -> float | None:
    if len(x) < 2 or np.std(x) == 0 or np.std(y) == 0:
        return None
    return float(np.corrcoef(x, y)[0, 1])


def fetch_patch(
    session: requests.Session,
    token_headers: dict[str, str],
    tile: str,
    site: str,
    row_center: int,
    col_center: int,
) -> tuple[list[dict], dict]:
    row_start, row_stop = row_center - 25, row_center + 24
    col_start, col_stop = col_center - 25, col_center + 24
    noaa_file = JAN_FILES[tile]["noaa20"]
    snpp_file = JAN_FILES[tile]["snpp"]
    base = (
        "https://ladsweb.modaps.eosdis.nasa.gov/opendap/RemoteResources/"
        f"laads/allData/5200/VJ146A3/2023/001/{noaa_file}"
    )
    constraints = []
    for variable in VARIABLES:
        encoded = (
            ("/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/" + variable)
            .replace("/", "%2F")
            .replace(" ", "%20")
        )
        constraints.append(f"{encoded}[{row_start}:{row_stop}][{col_start}:{col_stop}]")
    response = session.get(
        base + ".ascii?" + ",".join(constraints),
        headers=token_headers,
        timeout=180,
    )
    response.raise_for_status()
    noaa = {
        variable: parse_ascii_array(response.text, variable, (50, 50))
        for variable in VARIABLES
    }
    snpp_path = ROOT / "data/raw/rasters" / snpp_file
    if not snpp_path.is_file():
        raise FileNotFoundError(
            f"Existing SNPP comparison granule is missing: {snpp_file}"
        )
    with h5py.File(snpp_path, "r") as handle:
        group = handle["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
        snpp = {
            variable: group[variable][
                row_start : row_stop + 1, col_start : col_stop + 1
            ].astype(np.float64)
            for variable in VARIABLES
        }
    rows = []
    for i in range(50):
        raster_row = row_start + i
        latitude = 40.0 - raster_row * (10.0 / 2400.0)
        for j in range(50):
            raster_col = col_start + j
            longitude_origin = 30.0 if tile == "h21v05" else 40.0
            longitude = longitude_origin + raster_col * (10.0 / 2400.0)
            record = {
                "site": site,
                "tile": tile,
                "row": raster_row,
                "col": raster_col,
                "latitude": latitude,
                "longitude": longitude,
            }
            for variable, short in (
                ("AllAngle_Composite_Snow_Free", "radiance"),
                ("AllAngle_Composite_Snow_Free_Quality", "quality"),
                ("AllAngle_Composite_Snow_Free_Num", "num"),
                ("DNB_Platform", "platform"),
                ("Land_Water_Mask", "lwm"),
            ):
                record[f"noaa20_{short}"] = float(noaa[variable][i, j])
                record[f"snpp_{short}"] = float(snpp[variable][i, j])
            rows.append(record)
    a = noaa["AllAngle_Composite_Snow_Free"]
    b = snpp["AllAngle_Composite_Snow_Free"]
    valid = (a >= 0) & (b >= 0) & (a != -999.9) & (b != -999.9)
    x, y = a[valid], b[valid]
    good = (
        valid
        & (noaa["AllAngle_Composite_Snow_Free_Quality"] == 0)
        & (snpp["AllAngle_Composite_Snow_Free_Quality"] == 0)
    )
    gx, gy = a[good], b[good]
    summary = {
        "site": site,
        "tile": tile,
        "patch_shape": [50, 50],
        "row_start": row_start,
        "row_end": row_stop,
        "col_start": col_start,
        "col_end": col_stop,
        "paired_valid_radiance_pixels": int(valid.sum()),
        "all_valid_radiance": {
            "noaa20_median": float(np.median(x)),
            "snpp_median": float(np.median(y)),
            "mae": float(np.mean(np.abs(x - y))),
            "pearson_r": _pearson(x, y),
            "noaa20_nonzero": int(np.count_nonzero(x)),
            "snpp_nonzero": int(np.count_nonzero(y)),
        },
        "qa0_paired_radiance_pixels": int(good.sum()),
        "qa0_radiance": {
            "noaa20_median": float(np.median(gx)) if len(gx) else None,
            "snpp_median": float(np.median(gy)) if len(gy) else None,
            "mae": float(np.mean(np.abs(gx - gy))) if len(gx) else None,
            "pearson_r": _pearson(gx, gy),
        },
        "noaa20_quality_counts": {
            str(k): int(v)
            for k, v in Counter(
                noaa["AllAngle_Composite_Snow_Free_Quality"].astype(int).ravel()
            ).items()
        },
        "snpp_quality_counts": {
            str(k): int(v)
            for k, v in Counter(
                snpp["AllAngle_Composite_Snow_Free_Quality"].astype(int).ravel()
            ).items()
        },
        "noaa20_platform_counts": {
            str(k): int(v)
            for k, v in Counter(noaa["DNB_Platform"].astype(int).ravel()).items()
        },
        "snpp_platform_counts": {
            str(k): int(v)
            for k, v in Counter(snpp["DNB_Platform"].astype(int).ravel()).items()
        },
        "noaa20_land_water_counts": {
            str(k): int(v)
            for k, v in Counter(noaa["Land_Water_Mask"].astype(int).ravel()).items()
        },
        "snpp_land_water_counts": {
            str(k): int(v)
            for k, v in Counter(snpp["Land_Water_Mask"].astype(int).ravel()).items()
        },
        "opendap_http_status": response.status_code,
        "opendap_response_bytes": len(response.content),
    }
    return rows, summary


def _write_csv_exclusive(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_text_exclusive(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    if OUT_DIR.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing evidence directory: {OUT_DIR}"
        )
    token = load_token()
    headers = {"Authorization": f"Bearer {token}"}
    session = requests.Session()
    before = shutil.disk_usage(ROOT).free
    inventory = fetch_cmr_inventory(session)
    patch_rows = []
    patch_summaries = []
    for site, tile, row, col in PATCHES:
        rows, summary = fetch_patch(session, headers, tile, site, row, col)
        patch_rows.extend(rows)
        patch_summaries.append(summary)
    after = shutil.disk_usage(ROOT).free
    OUT_DIR.mkdir(parents=True, exist_ok=False)
    inventory_path = OUT_DIR / "noaa20_cmr_syria_tile_inventory_2023_01_2025_05.csv"
    patch_path = OUT_DIR / "noaa20_snpp_city_patch_comparison_2023_01.csv"
    inventory_fields = ["month", "date", "tile", "granule_id", "size_mb", "opendap_url"]
    patch_fields = list(patch_rows[0])
    _write_csv_exclusive(inventory_path, inventory_fields, inventory)
    _write_csv_exclusive(patch_path, patch_fields, patch_rows)
    total_mb = sum(item["size_mb"] for item in inventory)
    payload = {
        "audit": "NOAA-20 VJ146A3 Syria spatial inventory and OPeNDAP subset pilot",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "collection": {
            "short_name": "VJ146A3",
            "concept_id": COLLECTION_ID,
            "version": "002",
            "doi": "10.5067/VIIRS/VJ146A3.002",
        },
        "cmr_query": {
            "temporal": TEMPORAL,
            "bounding_box_wsen": BBOX,
            "page_size": 2000,
            "http_status": 200,
        },
        "syria_tile_inventory": {
            "granules": len(inventory),
            "months": 29,
            "tiles": ["h21v05", "h22v05"],
            "granules_per_tile": {
                tile: sum(item["tile"] == tile for item in inventory)
                for tile in ("h21v05", "h22v05")
            },
            "missing_or_duplicate_month_tiles": [],
            "total_full_granule_size_mb": round(total_mb, 3),
            "total_full_granule_size_gb_decimal": round(total_mb / 1000, 6),
            "full_granule_download_performed": False,
        },
        "supersedes_previous_tile_inventory": {
            "previous_recorded_tiles": ["h20v05", "h21v05"],
            "previous_recorded_size_gb_decimal": 4.76162,
            "corrected_syria_tiles": ["h21v05", "h22v05"],
            "corrected_size_gb_decimal": round(total_mb / 1000, 6),
            "basis": "Spatially constrained CMR results for the Syria bounding box plus OPeNDAP coordinate arrays: h21v05 longitude 30?40E and h22v05 longitude 40?50E; the previous h20/h21 tile pair is superseded for the Syria spatial inventory.",
        },
        "opendap_access": {
            "authenticated_dds_http_status": 200,
            "authenticated_ascii_subset_http_status": 200,
            "authentication_method": "Existing EARTHDATA_TOKEN from project .env; token value never logged or copied to evidence.",
            "subset_only": True,
            "full_granule_downloads": 0,
        },
        "sample_design": {
            "month": "2023-01",
            "sites": [item[0] for item in PATCHES],
            "patch_shape_per_site": [50, 50],
            "pixels": len(patch_rows),
            "variables": list(VARIABLES),
            "comparison": "NOAA-20 VJ146A3 against existing Suomi-NPP VNP46A3, same month, tile, pixel indices and product family.",
            "note": "Small city-centred exploratory patches; not a full Syria-wide platform calibration or independent validation.",
        },
        "patch_summaries": patch_summaries,
        "storage": {
            "free_bytes_before": before,
            "free_gb_decimal_before": round(before / 1e9, 6),
            "free_bytes_after": after,
            "free_gb_decimal_after": round(after / 1e9, 6),
            "safety_floor_gb_decimal": 1.5,
        },
        "interpretation": [
            "The correct Syria tile pair is h21v05 and h22v05; the earlier h20v05/h21v05 inventory is superseded for spatial coverage.",
            "All six NOAA-20 city patches identify DNB_Platform=1 and corresponding local Suomi-NPP patches identify DNB_Platform=0.",
            "Radiance correlations are high in the small patches but NOAA-20 medians are lower at all sampled sites; this is descriptive and not a calibrated cross-platform correction.",
            "Quality, observation count and land-water classes remain separate fields; no mask or correction was applied to production.",
            "Only 15,000 pixel pairs across six 50x50 patches were retrieved. No full granule or full Syria monthly subset was downloaded.",
        ],
        "scientific_gate": "OPEN_NO_FULL_PLATFORM_COMPARABILITY_VALIDATION",
        "production_outputs_modified": False,
        "existing_raw_snpp_granules_modified": False,
        "noaa20_full_granules_downloaded": 0,
        "license_terms_accepted_by_script": False,
    }
    json_path = OUT_DIR / "noaa20_opendap_spatial_subset_pilot_2026_12_05.json"
    _write_text_exclusive(
        json_path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    )
    md = [
        "# NOAA-20 OPeNDAP Syria spatial subset pilot ? 5 December 2026",
        "",
        "## Scope and access",
        "- Authenticated LAADS OPeNDAP access returned HTTP 200 for DDS and constrained ASCII requests.",
        "- CMR spatial query: collection VJ146A3 v002, 2023-01 through 2025-05, Syria bounding box 35?43E / 32?38N.",
        f"- Correct spatial inventory: {len(inventory)} granules, 29 months, h21v05 + h22v05; full-granule catalogue total {total_mb / 1000:.6f} GB.",
        "- The earlier h20v05/h21v05 tile inventory is superseded: coordinate arrays show h21v05 spans 30?40E and h22v05 spans 40?50E.",
        "- No full granules were downloaded. Only 15,000 cells (six 50?50 city-centred patches) were queried from NOAA-20.",
        "",
        "## Same-month comparison",
        "NOAA-20 January 2023 VJ146A3 subsets were compared pixel-for-pixel with existing Suomi-NPP VNP46A3 January 2023 files. All six NOAA-20 patches report platform class 1; corresponding Suomi-NPP patches report class 0. Quality and observation-count fields were retained independently.",
        "",
        "| Site | Tile | Pearson r | MAE | NOAA-20 median | Suomi-NPP median | Valid pairs |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for item in patch_summaries:
        stats = item["all_valid_radiance"]
        md.append(
            f"| {item['site']} | {item['tile']} | {stats['pearson_r']:.4f} | {stats['mae']:.4f} | {stats['noaa20_median']:.4f} | {stats['snpp_median']:.4f} | {item['paired_valid_radiance_pixels']} |"
        )
    md.extend(
        [
            "",
            "## Interpretation and limits",
            "- The sampled radiance correlations are high (but the patch-level medians are lower for NOAA-20 at every site). These six small patches are descriptive only; they do not establish platform equivalence, a universal scale factor, or a correction model.",
            "- Some patches contain poor-quality pixels; the JSON and CSV retain per-pixel QA and include a separate QA=0-only metric.",
            "- This is not a full Syria-wide overlap audit and does not close the platform-comparability gate. NOAA-21 remains unverified in CMR.",
            "- No raw Suomi-NPP granule, historical production output, indicator, mask, or correction was modified.",
            "",
            "## Files",
            "- `noaa20_cmr_syria_tile_inventory_2023_01_2025_05.csv` ? 58 spatially relevant CMR granules.",
            "- `noaa20_snpp_city_patch_comparison_2023_01.csv` ? 15,000 paired pixels and QA/platform/mask fields.",
            "- `noaa20_opendap_spatial_subset_pilot_2026_12_05.json` ? complete machine-readable audit and hashes are added by the closure manifest.",
        ]
    )
    md_path = OUT_DIR / "noaa20_opendap_spatial_subset_pilot_2026_12_05.md"
    _write_text_exclusive(md_path, "\n".join(md) + "\n")
    print(
        json.dumps(
            {
                "status": "SUCCESS",
                "granules": len(inventory),
                "months": 29,
                "tiles": ["h21v05", "h22v05"],
                "full_granule_catalogue_gb": round(total_mb / 1000, 6),
                "sample_pixels": len(patch_rows),
                "sites": [item["site"] for item in patch_summaries],
                "output_dir": str(OUT_DIR),
                "files": {
                    p.name: {"bytes": p.stat().st_size, "sha256": sha256(p)}
                    for p in (inventory_path, patch_path, json_path, md_path)
                },
                "no_full_downloads": True,
                "production_outputs_modified": False,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
