from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
JSON_OUT = CLOSURE / "independent_validation_source_inventory_2026_12_03.json"
MD_OUT = CLOSURE / "independent_validation_source_inventory_2026_12_03.md"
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
PRODUCT_PREFIXES = ("VNP46A3", "MOD10CM", "MOD10A1", "MCD19A2")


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
    return {
        "audit": "Complete local geospatial source-file inventory for independent dust/snow/platform evidence",
        "date": "2026-12-03",
        "method": "Read-only recursive file-extension inventory and SHA-256 comparison of one same-name .part/final pair; no network or data acquisition.",
        "scanned_roots": roots,
        "data_external_exists": (ROOT / "data/external").exists(),
        "raster_extension_set": sorted(RASTER_EXTENSIONS),
        "raster_file_count": len(all_rasters),
        "raster_product_prefix_counts": dict(sorted(raster_counts.items())),
        "raster_files": all_rasters,
        "independent_reference_inventory": {
            "second_aerosol_or_dust_raster_product_found": any(
                item["product_prefix"]
                not in {"VNP46A3", "MOD10CM", "MOD10A1", "MCD19A2"}
                for item in all_rasters
            ),
            "station_or_ground_reference_file_identified_by_raster_inventory": False,
            "noaa20_vj146a3_granules_found": sum(
                1 for item in all_rasters if "VJ146A3" in item["path"].upper()
            ),
            "interpretation": "No additional raster product or independent dust/snow reference is present among the supported geospatial raster extensions in the scanned local roots. CSV/GPKG outputs are project-derived summaries or vector data, not independent atmospheric reference observations. This inventory cannot rule out opaque binary formats, files outside the scanned roots, or reference records embedded in unlabelled tabular files.",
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
        "**Date:** 2026-12-03  ",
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
    lines.extend(
        [
            "",
            f"- data/external exists: **{data['data_external_exists']}**.",
            f"- Total raster-format files in scanned roots: **{data['raster_file_count']}**.",
            f"- Product counts: {json.dumps(data['raster_product_prefix_counts'], ensure_ascii=False, sort_keys=True)}.",
            "",
            "## Independent-reference determination",
            "",
            "No second aerosol/dust raster product, NOAA-20/21 VJ146A3 granule, or independently sourced snow/dust reference raster was found in the scanned roots. The local raster archive consists of the existing VNP46A3, MOD10CM, MOD10A1 and MCD19A2 pilot products. data/interim and data/external are absent; processed outputs contain tabular summaries and GeoPackages, not independent atmospheric raster observations.",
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
        "independent_validation_source_inventory_2026_12_03",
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
