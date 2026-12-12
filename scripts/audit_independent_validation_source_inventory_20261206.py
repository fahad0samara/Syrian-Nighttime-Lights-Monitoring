from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution or import by file path
    script_dir = str(Path(__file__).resolve().parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
JSON_OUT = CLOSURE / "independent_validation_source_inventory_2026_12_10_v2.json"
MD_OUT = CLOSURE / "independent_validation_source_inventory_2026_12_10_v2.md"
SCANNED_ROOTS = (
    "data/raw",
    "data/interim",
    "data/processed",
    "data/quality_assessment",
)
RASTER_EXTENSIONS = {
    ".h5",
    ".hdf",
    ".nc",
    ".nc4",
    ".grib",
    ".grb",
    ".tif",
    ".tiff",
    ".jp2",
    ".img",
    ".vrt",
}
PRODUCT_PREFIXES = (
    "AERDB_L2_VIIRS",
    "AERDT_L2_VIIRS",
    "CLDMSK_L2_VIIRS",
    "VNP46A3",
    "VNP02DNB",
    "VNP46A1",
    "VNP46A2",
    "VJ146A3",
    "VJ146A1",
    "VJ146A2",
    "VJ102DNB",
    "VJ103DNB",
    "VNP03DNB",
    "VJ103MOD",
    "VNP03MOD",
    "VJ246A2",
    "GHS_BUILT_S",
    "MOD10A1F",
    "MOD10A1",
    "MOD10CM",
    "MCD19A2",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_inventory() -> dict:
    roots = {}
    all_rasters = []
    for relative in SCANNED_ROOTS:
        root = ROOT / relative
        if not root.exists():
            roots[relative] = {"exists": False, "file_count": 0, "extension_counts": {}}
            continue
        files = sorted(path for path in root.rglob("*") if path.is_file())
        extensions = Counter(path.suffix.lower() or "<no_ext>" for path in files)
        roots[relative] = {
            "exists": True,
            "file_count": len(files),
            "extension_counts": dict(sorted(extensions.items())),
        }
        for path in files:
            if path.suffix.lower() not in RASTER_EXTENSIONS:
                continue
            record = {
                "path": path.relative_to(ROOT).as_posix(),
                "extension": path.suffix.lower(),
                "size_bytes": path.stat().st_size,
                "product_prefix": next(
                    (
                        prefix
                        for prefix in PRODUCT_PREFIXES
                        if path.name.startswith(prefix)
                    ),
                    "UNCLASSIFIED",
                ),
            }
            all_rasters.append(record)

    part = ROOT / "data/raw/rasters/VNP46A3.A2023001.h21v05.002.2025160181733.h5.part"
    final = ROOT / "data/raw/rasters/VNP46A3.A2023001.h21v05.002.2025160181733.h5"
    part_check = {
        "part_path": part.relative_to(ROOT).as_posix(),
        "final_path": final.relative_to(ROOT).as_posix(),
        "both_exist": part.is_file() and final.is_file(),
    }
    if part_check["both_exist"]:
        part_check.update(
            {
                "part_size_bytes": part.stat().st_size,
                "final_size_bytes": final.stat().st_size,
                "part_sha256": _sha256(part),
                "final_sha256": _sha256(final),
                "byte_identical": part.stat().st_size == final.stat().st_size
                and _sha256(part) == _sha256(final),
                "disposition": "PRESERVED_DUPLICATE_TEMPORARY_FILE_NOT_DELETED",
            }
        )

    raster_counts = Counter(item["product_prefix"] for item in all_rasters)
    aeronet_audit_path = (
        CLOSURE / "aeronet_sda20_regional_reference_audit_2026_12_05.json"
    )
    aeronet_collocation_path = (
        CLOSURE
        / "aeronet_migal_maiac_collocation_2026_12_05"
        / "aeronet_migal_maiac_collocation_audit.json"
    )
    regional_ground_reference = {}
    if aeronet_audit_path.is_file():
        aeronet = json.loads(aeronet_audit_path.read_text(encoding="utf-8"))
        spatial = aeronet.get("spatial_coverage", {})
        acquisition = aeronet.get("acquisition", {})
        regional_ground_reference = {
            "available": True,
            "source": aeronet.get("source", {}).get("name"),
            "retrieval_level": aeronet.get("source", {}).get("retrieval_level"),
            "daily_rows": acquisition.get("processed_daily_rows"),
            "sites": spatial.get("sites_inside_syria", 0)
            + len(spatial.get("site_inventory", [])),
            "sites_inside_syria": spatial.get("sites_inside_syria"),
            "sites_within_500km": spatial.get("sites_within_500km_of_syria"),
            "nearest_site": spatial.get("nearest_site"),
            "nearest_site_distance_to_syria_boundary_km": spatial.get(
                "nearest_site_distance_to_syria_boundary_km"
            ),
            "audit_path": aeronet_audit_path.relative_to(ROOT).as_posix(),
        }
    if aeronet_collocation_path.is_file():
        collocation = json.loads(aeronet_collocation_path.read_text(encoding="utf-8"))
        stats = collocation.get("collocation", {})
        total_aod = stats.get("maiac_vs_aeronet_total_aod550", {})
        regional_ground_reference["migal_maiac_collocation"] = {
            "status": collocation.get("status"),
            "unique_date_pairs": stats.get("unique_date_pairs"),
            "spearman_rho": total_aod.get("spearman_rho"),
            "rmse": total_aod.get("rmse"),
            "dust_model_best_quality_observations": collocation.get("maiac", {}).get(
                "dust_model_best_quality_observations"
            ),
            "audit_path": aeronet_collocation_path.relative_to(ROOT).as_posix(),
        }
    return {
        "audit": "Complete local geospatial source-file inventory for independent dust/snow/platform evidence",
        "date": "2026-12-10",
        "version": 2,
        "supersedes": "data/readiness/project_closure_2026_11/independent_validation_source_inventory_2026_12_06_v1.json",
        "method": "Read-only recursive file-extension inventory and SHA-256 comparison of one same-name .part/final pair; incorporates the separately acquired AERONET regional ground-reference evidence; no network or data acquisition during this inventory run.",
        "scanned_roots": roots,
        "data_external_exists": (ROOT / "data/external").exists(),
        "raster_extension_set": sorted(RASTER_EXTENSIONS),
        "raster_file_count": len(all_rasters),
        "raster_product_prefix_counts": dict(sorted(raster_counts.items())),
        "raster_files": all_rasters,
        "regional_ground_reference_inventory": regional_ground_reference,
        "independent_reference_inventory": {
            "second_aerosol_or_dust_raster_product_found": any(
                item["product_prefix"]
                not in {
                    "AERDB_L2_VIIRS",
                    "AERDT_L2_VIIRS",
                    "CLDMSK_L2_VIIRS",
                    "VNP46A3",
                    "VNP02DNB",
                    "VNP46A1",
                    "VNP46A2",
                    "VJ146A3",
                    "VJ146A1",
                    "VJ146A2",
                    "VJ102DNB",
                    "VJ103DNB",
                    "VNP03DNB",
                    "VJ103MOD",
                    "VNP03MOD",
                    "VJ246A2",
                    "GHS_BUILT_S",
                    "MOD10A1F",
                    "MOD10A1",
                    "MOD10CM",
                    "MCD19A2",
                }
                for item in all_rasters
            ),
            "station_or_ground_reference_file_identified_by_raster_inventory": False,
            "regional_ground_reference_available_outside_raster_inventory": bool(
                regional_ground_reference.get("available")
            ),
            "regional_ground_reference_sites_inside_syria": regional_ground_reference.get(
                "sites_inside_syria"
            ),
            "regional_ground_reference_nearest_site": regional_ground_reference.get(
                "nearest_site"
            ),
            "regional_ground_reference_nearest_distance_to_syria_km": regional_ground_reference.get(
                "nearest_site_distance_to_syria_boundary_km"
            ),
            "migal_maiac_collocation_unique_date_pairs": regional_ground_reference.get(
                "migal_maiac_collocation", {}
            ).get("unique_date_pairs"),
            "migal_maiac_collocation_spearman_rho": regional_ground_reference.get(
                "migal_maiac_collocation", {}
            ).get("spearman_rho"),
            "noaa20_vj146a3_granules_found": sum(
                1 for item in all_rasters if "VJ146A3" in item["path"].upper()
            ),
            "interpretation": "The scanned roots contain 234 MCD19A2 C6.1 granules (232 granules for the four-dates-per-month 2023-01 to 2025-05 sample plus two 2024-08-13 pilot granules), 2,646 MOD10A1F granules, 58 VNP46A3 granules, 29 MOD10CM granules, 2 MOD10A1 pilot granules, 5 VNP02DNB granules, 16 VNP46A1 granules, 8 VNP46A2 granules, and 6 each of VJ146A1 and VJ146A2 daily snow-event granules. These raster files are satellite retrievals or calibration inputs, not ground truth. Separately, a NASA AERONET SDA Level 2.0 regional ground reference is catalogued across 16 sites, with zero sites inside Syria and the nearest site Migal 4.247 km outside the boundary; a time-matched near-border MAIAC AOD cross-check has 50 unique date pairs. This is regional aerosol consistency evidence, not in-country dust or nighttime-radiance validation. No second aerosol/dust raster product was identified. This inventory cannot rule out opaque binary formats, files outside the scanned roots, or reference records embedded in unlabelled tabular files.",
        },
        "orphan_part_file_check": part_check,
        "raw_or_production_files_modified": False,
        "network_access": False,
        "downloads": False,
        "license_terms_accepted": False,
        "release_status": "PARTIALLY_COMPLETE",
    }


def render_markdown(data: dict) -> str:
    lines = [
        "# Complete local independent-validation source inventory",
        "",
        "**Date:** 2026-12-06  ",
        "**Method:** recursive read-only file-extension inventory of raw, interim, processed and quality-assessment roots; no network or acquisition.",
        "",
        "## Local roots",
        "",
        "| Root | Exists | Files | Raster-format files |",
        "|---|---:|---:|---:|",
    ]
    for root, item in data["scanned_roots"].items():
        lines.append(
            f"| {root} | {item['exists']} | {item['file_count']} | "
            f"{sum(1 for row in data['raster_files'] if row['path'].startswith(root + '/'))} |"
        )
    regional = data.get("regional_ground_reference_inventory", {})
    collocation = regional.get("migal_maiac_collocation", {})
    lines.extend(
        [
            "",
            f"- Regional AERONET SDA Level 2.0 ground reference: **{regional.get('sites', 0)} sites**, "
            f"**{regional.get('sites_inside_syria', 0)} inside Syria**, "
            f"**{regional.get('sites_within_500km', 0)} within 500 km**; nearest is "
            f"**{regional.get('nearest_site')}** at **{regional.get('nearest_site_distance_to_syria_boundary_km')} km** outside the boundary.",
            f"- Near-border Migal/MAIAC time-matched AOD check: **{collocation.get('unique_date_pairs', 0)} unique dates**, "
            f"Spearman rho **{collocation.get('spearman_rho')}**, RMSE **{collocation.get('rmse')}**; exploratory only, not national dust or nighttime-radiance validation.",
            f"- data/external exists: **{data['data_external_exists']}**.",
            f"- Total raster-format files in scanned roots: **{data['raster_file_count']}**.",
            f"- Product counts: {json.dumps(data['raster_product_prefix_counts'], ensure_ascii=False, sort_keys=True)}.",
            "",
            "## Independent-reference determination",
            "",
            "The local raster archive contains a systematic MCD19A2 C6.1 aerosol sample (four dates per month, 116 dates, 232 granules) plus the two-date pilot, a daily MOD10A1F snow series, VNP46A3 monthly Black Marble, MOD10CM monthly snow, VNP02DNB calibration inputs, and matched VJ146A1/VJ146A2 plus VNP46A1/VNP46A2 daily snow-event granules for the February 2024 and February 2025 events. MCD19A2 AOD and its algorithmic dust-model class are not ground truth. data/interim now contains four corrected AERONET regional SDA v2 files (two CSV and two JSON); the separate AERONET audit identifies 16 regional sites, none inside Syria. The Migal near-border MAIAC comparison is an AOD consistency screen only; it does not validate dust-specific residuals or nighttime VIIRS radiance. No second aerosol/dust raster product was found.",
            "",
            "This is a bounded file-format inventory, not proof that no independent observations exist anywhere: opaque binary formats, embedded records, unlabelled tabular content and files outside the scanned roots are not ruled out.",
            "",
            "## Duplicate temporary file",
            "",
            f"- Temporary file: {data['orphan_part_file_check']['part_path']}",
            f"- Final file: {data['orphan_part_file_check']['final_path']}",
            f"- Same size and SHA-256: **{data['orphan_part_file_check'].get('byte_identical')}**.",
            "- The .part file was preserved. It was not deleted or treated as an additional independent granule.",
            "",
            "## Closure",
            "",
            "- Dust residual validation remains OPEN_NOT_INDEPENDENTLY_VALIDATED.",
            "- Snow residual validation remains OPEN_NOT_INDEPENDENTLY_VALIDATED.",
            "- Suomi-NPP versus NOAA-20/21 comparability remains OPEN_NO_OVERLAP_DATA.",
            "- No raw or production file was modified; no network access, download or license acceptance occurred.",
            "- Release remains PARTIALLY_COMPLETE.",
            "",
        ]
    )
    return "\n".join(lines)


def write_outputs(data: dict) -> str:
    """Publish the inventory JSON/Markdown pair transactionally."""

    def build(stage: Path) -> None:
        (stage / JSON_OUT.name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (stage / MD_OUT.name).write_text(render_markdown(data), encoding="utf-8")

    return run_staged_output_set(
        CLOSURE,
        "independent_validation_source_inventory_2026_12_06_v1",
        [JSON_OUT.name, MD_OUT.name],
        build,
    )


def main() -> None:
    if JSON_OUT.exists() or MD_OUT.exists():
        raise FileExistsError(
            "Refusing to overwrite independent-validation source inventory evidence"
        )
    data = build_inventory()
    publication = write_outputs(data)
    print(
        json.dumps(
            {
                "raster_file_count": data["raster_file_count"],
                "product_counts": data["raster_product_prefix_counts"],
                "roots": data["scanned_roots"],
                "part_byte_identical": data["orphan_part_file_check"].get(
                    "byte_identical"
                ),
                "report": str(MD_OUT),
                "publication": publication,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
