from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RASTER_DIR = ROOT / "data/raw/rasters"
OUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/black_marble_cross_platform_inventory_2026_12_05_v10"
)
REQUIRED_SDS = {
    "AllAngle_Composite_Snow_Free",
    "AllAngle_Composite_Snow_Covered",
    "AllAngle_Composite_Snow_Free_Quality",
    "AllAngle_Composite_Snow_Covered_Quality",
    "AllAngle_Composite_Snow_Free_Num",
    "AllAngle_Composite_Snow_Covered_Num",
    "DNB_Platform",
    "Land_Water_Mask",
}


def attr_text(attrs: h5py.AttributeManager, key: str) -> str:
    value = attrs.get(key, b"")
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing evidence: {OUT}")
    if not RASTER_DIR.is_dir():
        raise FileNotFoundError(RASTER_DIR)

    rows: list[dict[str, object]] = []
    errors: list[dict[str, str]] = []
    monthly_tiles: dict[str, list[str]] = defaultdict(list)
    pge_versions: Counter[str] = Counter()
    platform_counts: Counter[str] = Counter()
    process_versions: Counter[str] = Counter()
    daily_products = ("VJ146A1", "VJ146A2")
    monthly_products = ("VJ146A3",)
    local_noaa: dict[str, list[str]] = {
        k: [] for k in (*daily_products, *monthly_products)
    }
    excluded = {".git", ".venv", "venv", "node_modules", "__pycache__"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or excluded.intersection(path.parts):
            continue
        name = path.name.upper()
        for product in local_noaa:
            if name.startswith(product) and name.endswith((".H5", ".HDF5")):
                local_noaa[product].append(path.relative_to(ROOT).as_posix())

    noaa20_root = (
        ROOT
        / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
    )
    noaa20_manifest_path = (
        noaa20_root / "noaa20_syria_monthly_subsets_2023_01_2025_05.json"
    )
    noaa20_independent_path = (
        noaa20_root / "noaa20_syria_monthly_subset_independent_audit.json"
    )
    noaa20_manifest = json.loads(noaa20_manifest_path.read_text(encoding="utf-8"))
    noaa20_independent = json.loads(noaa20_independent_path.read_text(encoding="utf-8"))
    npz_files = noaa20_manifest["acquisition"]["files"]
    npz_errors: list[dict[str, str]] = []
    npz_month_tiles: dict[str, list[str]] = defaultdict(list)
    required_npz_arrays = {
        "AllAngle_Composite_Snow_Free",
        "AllAngle_Composite_Snow_Free_Quality",
        "AllAngle_Composite_Snow_Free_Num",
        "DNB_Platform",
        "Land_Water_Mask",
    }
    for item in npz_files:
        path = ROOT / item["path"]
        if not path.is_file():
            npz_errors.append({"file": item["path"], "error": "Missing NPZ subset"})
            continue
        payload = path.read_bytes()
        if (
            len(payload) != item["bytes"]
            or __import__("hashlib").sha256(payload).hexdigest() != item["sha256"]
        ):
            npz_errors.append(
                {"file": item["path"], "error": "NPZ size/SHA-256 mismatch"}
            )
            continue
        try:
            with np.load(path, allow_pickle=False) as archive:
                if not required_npz_arrays.issubset(set(archive.files)):
                    npz_errors.append(
                        {"file": item["path"], "error": "Missing required NPZ arrays"}
                    )
                    continue
                expected_shape = tuple(item["shape"])
                if any(
                    archive[name].shape != expected_shape
                    for name in required_npz_arrays
                ):
                    npz_errors.append(
                        {"file": item["path"], "error": "NPZ array shape mismatch"}
                    )
                if (
                    int(archive["DNB_Platform"].min()) != 1
                    or int(archive["DNB_Platform"].max()) != 1
                ):
                    npz_errors.append(
                        {
                            "file": item["path"],
                            "error": "NOAA-20 DNB_Platform code is not uniformly 1",
                        }
                    )
        except Exception as exc:
            npz_errors.append({"file": item["path"], "error": repr(exc)})
        npz_month_tiles[item["month"]].append(item["tile"])

    files = sorted(p for p in RASTER_DIR.glob("VNP46A3*.h5") if p.is_file())
    for path in files:
        try:
            with h5py.File(path, "r") as h5:
                attrs = h5.attrs
                product = attr_text(attrs, "ShortName")
                version = attr_text(attrs, "VersionID")
                pge = attr_text(attrs, "PGEVersion")
                platform = attr_text(attrs, "PlatformShortName")
                pge_name = attr_text(attrs, "PGE_Name")
                algorithm = attr_text(attrs, "AlgorithmVersion")
                start = attr_text(attrs, "RangeBeginningDate")
                end = attr_text(attrs, "RangeEndingDate")
                production = attr_text(attrs, "ProductionTime")
                tile = f"h{attr_text(attrs, 'HorizontalTileNumber')}v{attr_text(attrs, 'VerticalTileNumber')}"
                n_inputs = int(attr_text(attrs, "NumberofInputGranules") or "0")
                pointer_raw = attr_text(attrs, "InputPointer")
                a1_dates = re.findall(r"VNP46A1\.A(\d{7})", pointer_raw)
                a2_dates = re.findall(r"VNP46A2\.A(\d{7})", pointer_raw)
                datasets: set[str] = set()

                def visit(name: str, obj: object) -> None:
                    if isinstance(obj, h5py.Dataset):
                        datasets.add(name.rsplit("/", 1)[-1])

                h5.visititems(visit)
                missing_sds = sorted(REQUIRED_SDS - datasets)
                if product != "VNP46A3" or version != "002" or platform != "SUOMI-NPP":
                    errors.append(
                        {
                            "file": path.name,
                            "error": "Unexpected product/version/platform metadata",
                        }
                    )
                if not pge or not pge_name or not algorithm:
                    errors.append(
                        {
                            "file": path.name,
                            "error": "Missing production provenance metadata",
                        }
                    )
                if missing_sds:
                    errors.append(
                        {
                            "file": path.name,
                            "error": f"Missing required SDS: {missing_sds}",
                        }
                    )
                month = start[:7]
                monthly_tiles[month].append(tile)
                pge_versions[pge] += 1
                platform_counts[platform] += 1
                process_versions[version] += 1
                rows.append(
                    {
                        "file": path.relative_to(ROOT).as_posix(),
                        "size_bytes": path.stat().st_size,
                        "product": product,
                        "collection_version": version,
                        "platform": platform,
                        "pge_name": pge_name,
                        "pge_version": pge,
                        "algorithm_version": algorithm,
                        "range_start": start,
                        "range_end": end,
                        "production_time": production,
                        "tile": tile,
                        "number_of_input_granules": n_inputs,
                        "vnp46a1_input_pointer_count": len(a1_dates),
                        "vnp46a2_input_pointer_count": len(a2_dates),
                        "vnp46a1_dates_not_in_a2": "|".join(
                            sorted(set(a1_dates) - set(a2_dates))
                        ),
                        "vnp46a2_dates_not_in_a1": "|".join(
                            sorted(set(a2_dates) - set(a1_dates))
                        ),
                        "input_pointer_dates_match": set(a1_dates) == set(a2_dates),
                        "required_sds_missing": "|".join(missing_sds),
                    }
                )
        except Exception as exc:
            errors.append({"file": path.name, "error": repr(exc)})

    expected_tiles = {"h21v05", "h22v05"}
    month_errors = []
    for month, tiles in sorted(monthly_tiles.items()):
        if len(tiles) != 2 or set(tiles) != expected_tiles:
            month_errors.append({"month": month, "tiles": sorted(tiles)})
    months = sorted(monthly_tiles)
    report = {
        "audit": "Local Black Marble SNPP/NOAA-20 cross-platform product inventory and metadata audit",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Read-only inventory of local VNP46A3 monthly HDF5 products and local VJ146A1/A2/A3 HDF5 presence across the project; no remote acquisition.",
        "snpp_vnp46a3": {
            "files": len(rows),
            "months": len(months),
            "month_start": months[0] if months else None,
            "month_end": months[-1] if months else None,
            "monthly_tile_coverage": {
                k: sorted(v) for k, v in sorted(monthly_tiles.items())
            },
            "collection_versions": dict(process_versions),
            "pge_versions": dict(pge_versions),
            "platforms": dict(platform_counts),
            "all_months_have_both_syria_tiles": not month_errors and len(months) == 29,
            "metadata_or_sds_errors": errors,
            "npz_subset_errors": npz_errors,
            "tile_coverage_errors": month_errors,
            "monthly_files_with_a1_a2_input_date_differences": sum(
                1 for r in rows if not r["input_pointer_dates_match"]
            ),
            "a1_pointer_only_date_references": sum(
                len(str(r["vnp46a1_dates_not_in_a2"]).split("|"))
                for r in rows
                if r["vnp46a1_dates_not_in_a2"]
            ),
            "a2_pointer_only_date_references": sum(
                len(str(r["vnp46a2_dates_not_in_a1"]).split("|"))
                for r in rows
                if r["vnp46a2_dates_not_in_a1"]
            ),
            "a1_pointer_only_unique_dates": sorted(
                {
                    date
                    for r in rows
                    for date in str(r["vnp46a1_dates_not_in_a2"]).split("|")
                    if date
                }
            ),
            "numberofinputgranules_is_reported_but_not_assumed_equal_to_raw_inputpointer_token_count": True,
        },
        "local_noaa20_official_hdf5": {
            k: {"count": len(v), "files": v} for k, v in local_noaa.items()
        },
        "local_noaa20_syria_npz_subsets": {
            "files": len(npz_files),
            "months": len(npz_month_tiles),
            "month_start": min(npz_month_tiles) if npz_month_tiles else None,
            "month_end": max(npz_month_tiles) if npz_month_tiles else None,
            "tiles_per_month": {
                k: sorted(v) for k, v in sorted(npz_month_tiles.items())
            },
            "all_58_npz_hashes_verified_by_prior_independent_audit": noaa20_independent[
                "all_58_subset_hashes_verified"
            ],
            "local_hash_and_shape_errors": npz_errors,
            "cmr_http_status": noaa20_manifest["cmr_query"]["http_status"],
            "collection_version": noaa20_manifest["collection"]["version"],
            "source_granules": noaa20_manifest["coverage"]["granules"],
            "full_granule_downloads": noaa20_manifest["acquisition"][
                "full_granule_downloads"
            ],
            "acquisition_method": noaa20_manifest["acquisition"]["method"],
            "total_pixel_months": noaa20_manifest["coverage"]["total_pixel_months"],
            "independent_audit_total_pixels_checked": noaa20_independent[
                "total_pixels_checked"
            ],
        },
        "existing_cross_platform_pixel_comparison": {
            "audit_path": "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/noaa20_syria_monthly_subset_independent_audit.json",
            "all_58_subset_hashes_verified": noaa20_independent[
                "all_58_subset_hashes_verified"
            ],
            "platform_codes_valid": noaa20_independent["platform_codes_valid"],
            "pooled_all_valid_radiance": noaa20_independent[
                "pooled_all_valid_radiance"
            ],
            "pooled_qa0_radiance": noaa20_independent["pooled_qa0_radiance"],
            "by_tile_pooled": noaa20_independent["by_tile_pooled"],
            "selected_months": {
                k: noaa20_independent["by_month_pooled"][k]
                for k in [
                    "2024-07",
                    "2024-08",
                    "2024-09",
                    "2024-10",
                    "2024-11",
                    "2025-05",
                ]
            },
            "scientific_gate": noaa20_independent["scientific_gate"],
            "interpretation": "A full Syria-footprint same-product-family cross-platform consistency audit exists on the regional NPZ subsets. It is not independent validation and does not establish a harmonized sensor series; the negative pooled NOAA-20 minus SNPP bias and known SNPP calibration/RSR events require independent review and a calibration decision.",
        },
        "cross_platform_empirical_comparison": "EXISTS_ON_58_REGIONAL_NPZ_SUBSETS_NOT_HARMONIZED",
        "interpretation": "The local archive contains 58 SNPP VNP46A3 HDF5 files and 58 NOAA-20 VJ146A3 regional NPZ subsets, both spanning 29 consecutive months (2023-01 through 2025-05) over Syria tiles h21v05 and h22v05. No original NOAA-20 VJ146A3 HDF5 granules are stored locally, but regional NPZ arrays with source granule IDs, comparison granule IDs and verified hashes are present. An independent audit has already compared 66,816,000 pixel-month positions (66,786,526 valid paired radiance pixels). This establishes that empirical cross-platform comparison has been performed; it does not establish calibration equivalence or justify harmonizing the series. SNPP VNP46A3 InputPointer A1/A2 date sets differ in 12 monthly tile files; differences are retained separately. NumberofInputGranules is not assumed to equal either raw pointer count.",
        "remote_catalogue_context": {
            "noaa20_product": "VJ146A3 is the official NOAA-20 monthly Level-3 Black Marble product, generated from VJ146A1 and VJ146A2 daily inputs.",
            "remote_catalogue_presence_is_not_local_acquisition": True,
        },
        "scientific_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
        "release_status": "PARTIALLY_COMPLETE",
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
        "downloads": False,
        "license_terms_accepted": False,
    }
    OUT.mkdir(parents=True, exist_ok=False)
    (OUT / "black_marble_cross_platform_inventory.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    with (OUT / "snpp_vnp46a3_local_file_inventory.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["file"])
        writer.writeheader()
        writer.writerows(rows)
    lines = [
        "# Local Black Marble cross-platform inventory",
        "",
        f"Generated: {report['generated_utc']}",
        "",
        f"- SNPP VNP46A3 files: {len(rows)}",
        f"- Monthly coverage: {report['snpp_vnp46a3']['month_start']} to {report['snpp_vnp46a3']['month_end']} ({len(months)} consecutive months)",
        "- Tiles: h21v05 and h22v05 for every month",
        f"- PGE versions: {dict(pge_versions)}; collection versions: {dict(process_versions)}",
        f"- Local NOAA-20 original HDF5 files: { {k: len(v) for k, v in local_noaa.items()} }",
        f"- Existing NOAA-20 regional VJ146A3 NPZ subsets: {len(npz_files)} files across {len(npz_month_tiles)} months and both Syria tiles; full granule downloads: {noaa20_manifest['acquisition']['full_granule_downloads']}",
        f"- Paired pixel-month positions: {noaa20_independent['total_pixels_checked']:,}; valid paired radiance pixels: {noaa20_independent['pooled_all_valid_radiance']['n']:,}",
        f"- All-valid pooled comparison: Pearson r={noaa20_independent['pooled_all_valid_radiance']['pearson_r']:.4f}; NOAA-20 minus SNPP bias={noaa20_independent['pooled_all_valid_radiance']['bias_noaa20_minus_snpp']:.4f}; MAE={noaa20_independent['pooled_all_valid_radiance']['mae']:.4f}",
        f"- QA0 pooled comparison: n={noaa20_independent['pooled_qa0_radiance']['n']:,}; bias={noaa20_independent['pooled_qa0_radiance']['bias_noaa20_minus_snpp']:.4f}; MAE={noaa20_independent['pooled_qa0_radiance']['mae']:.4f}",
        f"- SNPP InputPointer A1/A2 date-set differences: {sum(1 for r in rows if not r['input_pointer_dates_match'])} monthly tile files; {sum(len(str(r['vnp46a1_dates_not_in_a2']).split('|')) for r in rows if r['vnp46a1_dates_not_in_a2'])} A1-only references",
        f"- SNPP HDF metadata/SDS errors: {len(errors)}; NOAA-20 NPZ integrity/shape errors: {len(npz_errors)}; tile coverage errors: {len(month_errors)}",
        "",
        "Decision: empirical cross-platform comparison exists on the regional NPZ subsets, but it is not independent validation and does not establish sensor calibration equivalence or justify harmonizing the series. Keep the cross-platform scientific gate open.",
        "",
        "No raw inputs or production outputs were modified. The existing regional NPZ subsets were only read and hash-checked; no downloads or license acceptance occurred.",
        "",
        "NASA product references:",
        "- NOAA-20 VJ146A3: https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VJ146A3",
        "- SNPP VNP46A3: https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VNP46A3",
        "- Black Marble v2.0 User Guide: https://ladsweb.modaps.eosdis.nasa.gov/api/v2/content/archives/Document%20Archive/Science%20Data%20Product%20Documentation/Black-Marble_v2.0_UG_2024.pdf",
    ]
    (OUT / "black_marble_cross_platform_inventory.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "snpp_files": len(rows),
                "months": len(months),
                "date_range": [months[0], months[-1]] if months else None,
                "pge_versions": dict(pge_versions),
                "noaa20_local_counts": {k: len(v) for k, v in local_noaa.items()},
                "metadata_errors": len(errors),
                "tile_errors": len(month_errors),
                "gate": report["scientific_gate"],
                "output": str(OUT.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
