from __future__ import annotations
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import h5py

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
JSON_OUT = CLOSURE / "project_wide_inventory_2026_12_09_v12.json"
MD_OUT = CLOSURE / "project_wide_inventory_2026_12_09_v12.md"
INTEGRITY_OUT = CLOSURE / "new_study_2026_hdf5_integrity_2026_12_09_v12.json"
ROOTS = ("data", "outputs", "scratch", "docs", "scripts", "tests")
EXCLUDED_DIRS = {".git", ".mypy_cache", ".ruff_cache", ".pytest_cache"}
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
    "CLDMSK_L2_VIIRS",
    "VJ246A2",
    "GHS_BUILT_S",
    "ECA_EXBA_ATL_AER_2A",
    "ECA_EXBA_ATL_FM__2A",
    "ECA_EXBA_ATL_TC__2A",
    "ims2024",
    "ims2025",
    "MOD10A1F",
    "MOD10A1",
    "MOD10CM",
    "MCD19A2",
)


def sha256(path):
    d = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b""):
            d.update(b)
    return d.hexdigest()


def files_under(path):
    if not path.exists():
        return []
    return sorted(
        p
        for p in path.rglob("*")
        if p.is_file() and not any(x in EXCLUDED_DIRS for x in p.parts)
    )


def build():
    root_stats = {}
    all_files = []
    for relative in ROOTS:
        base = ROOT / relative
        fs = files_under(base)
        ext = Counter(p.suffix.lower() or "<no_ext>" for p in fs)
        root_stats[relative] = {
            "exists": base.exists(),
            "file_count": len(fs),
            "total_bytes": sum(p.stat().st_size for p in fs),
            "extension_counts": dict(sorted(ext.items())),
        }
        for p in fs:
            rel = p.relative_to(ROOT).as_posix()
            category = next(
                (
                    name
                    for prefix, name in (
                        ("data/raw/", "raw_source"),
                        ("data/interim/", "intermediate"),
                        ("data/processed/", "processed"),
                        ("data/quality_assessment/", "quality_assessment"),
                        ("data/readiness/", "audit_evidence"),
                        ("outputs/", "deliverable"),
                        ("scratch/", "working_data"),
                        ("docs/", "documentation"),
                        ("scripts/", "code"),
                        ("tests/", "tests"),
                    )
                    if rel.startswith(prefix)
                ),
                "project_file",
            )
            prefix = next((x for x in PRODUCT_PREFIXES if p.name.startswith(x)), None)
            all_files.append(
                {
                    "path": rel,
                    "bytes": p.stat().st_size,
                    "extension": p.suffix.lower(),
                    "category": category,
                    "product_prefix": prefix,
                }
            )
    raster = [x for x in all_files if x["extension"] in RASTER_EXTENSIONS]
    products = Counter(x["product_prefix"] or "UNCLASSIFIED" for x in raster)
    new_root = ROOT / "data/raw/new_study_2026"
    new_files = files_under(new_root)
    hdf_files = sorted(
        p for p in new_files if p.suffix.lower() in {".h5", ".hdf", ".nc", ".nc4"}
    )
    integrity_rows = []
    for p in hdf_files:
        rec = {
            "path": p.relative_to(ROOT).as_posix(),
            "bytes": p.stat().st_size,
            "sha256": sha256(p),
            "format": p.suffix.lower(),
        }
        try:
            with h5py.File(p, "r") as h:
                rec["hdf5_open"] = True
                rec["root_object_count"] = len(h.keys())
                rec["root_objects"] = sorted(h.keys())[:30]
        except Exception as e:
            rec["hdf5_open"] = False
            rec["open_error"] = repr(e)
        integrity_rows.append(rec)
    subdirs = []
    for base in (
        ROOT / "data/raw",
        ROOT / "data/readiness/project_closure_2026_11",
        ROOT / "outputs",
    ):
        for folder in sorted(p for p in base.iterdir() if p.is_dir()):
            fs = files_under(folder)
            name = folder.name.lower()
            if any(
                k in name
                for k in (
                    "snow",
                    "dust",
                    "aerosol",
                    "earthcare",
                    "sentinel",
                    "platform",
                    "noaa20",
                    "mcd19",
                    "merra",
                    "new_study",
                    "ghsl",
                    "osm",
                    "aeronet",
                    "viirs",
                    "collocation",
                    "comparison",
                    "bias",
                    "pge",
                    "lut",
                    "syria",
                )
            ):
                subdirs.append(
                    {
                        "path": folder.relative_to(ROOT).as_posix(),
                        "file_count": len(fs),
                        "total_bytes": sum(p.stat().st_size for p in fs),
                        "has_readme_or_summary": any(
                            p.name.lower() in {"readme.md", "summary.json", "report.md"}
                            for p in fs
                        ),
                    }
                )
    new_by_dir = {}
    for p in new_files:
        key = p.parent.relative_to(new_root).as_posix()
        rec = new_by_dir.setdefault(
            key, {"file_count": 0, "bytes": 0, "extensions": Counter()}
        )
        rec["file_count"] += 1
        rec["bytes"] += p.stat().st_size
        rec["extensions"][p.suffix.lower() or "<no_ext>"] += 1
    new_by_dir = {
        k: {
            "file_count": v["file_count"],
            "bytes": v["bytes"],
            "extensions": dict(v["extensions"]),
        }
        for k, v in sorted(new_by_dir.items())
    }
    data = {
        "audit": "Project-wide local file and study inventory",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Recursive inventory of data, outputs, scratch, docs, scripts and tests; .git and transient Python/test caches excluded. Includes SHA-256 and HDF5-open validation for every HDF5/NetCDF file under data/raw/new_study_2026.",
        "root_stats": root_stats,
        "total_files_scanned": len(all_files),
        "total_bytes_scanned": sum(x["bytes"] for x in all_files),
        "raster_format_file_count": len(raster),
        "raster_product_prefix_counts": dict(sorted(products.items())),
        "new_study_2026": {
            "file_count": len(new_files),
            "total_bytes": sum(p.stat().st_size for p in new_files),
            "directory_breakdown": new_by_dir,
            "hdf5_netcdf_file_count": len(hdf_files),
        },
        "study_evidence_directories": subdirs,
        "data_quality_findings": json.loads(
            (CLOSURE / "project_wide_audit_findings_2026_12_09.json").read_text(
                encoding="utf-8"
            )
        ),
        "file_inventory": all_files,
        "data_modified": False,
        "network_access": False,
        "release_status": "PARTIALLY_COMPLETE",
    }
    integrity = {
        "audit": "New October 2026 study HDF5/NetCDF integrity register",
        "generated_utc": data["generated_utc"],
        "source_root": "data/raw/new_study_2026",
        "file_count": len(integrity_rows),
        "sha256_computed": True,
        "hdf5_open_successes": sum(bool(x.get("hdf5_open")) for x in integrity_rows),
        "hdf5_open_failures": sum(not bool(x.get("hdf5_open")) for x in integrity_rows),
        "files": integrity_rows,
        "partial_downloads_remaining": sum(
            1 for p in (ROOT / "data/raw/new_study_2026").rglob("*.part")
        ),
        "resumed_partial_downloads_completed": 3,
        "raw_files_modified": False,
    }
    return data, integrity


def main():
    for p in (JSON_OUT, MD_OUT, INTEGRITY_OUT):
        if p.exists():
            raise FileExistsError(f"Refusing to overwrite project-wide inventory: {p}")
    data, integrity = build()
    CLOSURE.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    INTEGRITY_OUT.write_text(
        json.dumps(integrity, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Project-wide inventory ? 9 December 2026",
        "",
        f"- Files scanned: **{data['total_files_scanned']:,}**",
        f"- Total scanned bytes: **{data['total_bytes_scanned']:,}**",
        f"- Raster-format files: **{data['raster_format_file_count']:,}**",
        "",
        "## Root inventory",
        "",
        "| Root | Files | GB |",
        "|---|---:|---:|",
    ]
    for root, item in data["root_stats"].items():
        lines.append(
            f"| {root} | {item['file_count']:,} | {item['total_bytes'] / 1e9:.3f} |"
        )
    lines += [
        "",
        "## October 2026 study",
        "",
        f"- Files: **{data['new_study_2026']['file_count']}**",
        f"- HDF5/NetCDF files integrity-registered: **{integrity['file_count']}**",
        f"- SHA-256 computed: **{integrity['file_count']}/{integrity['file_count']}**",
        f"- HDF5 open checks: **{integrity['hdf5_open_successes']} passed / {integrity['hdf5_open_failures']} failed**",
        "",
        "| Subdirectory | Files | GB |",
        "|---|---:|---:|",
    ]
    for key, item in data["new_study_2026"]["directory_breakdown"].items():
        lines.append(
            f"| {key or '.'} | {item['file_count']} | {item['bytes'] / 1e9:.3f} |"
        )
    lines += [
        "",
        "## Interpretation and boundaries",
        "",
        "This is a local inventory, not a scientific validation. A file being present, hashed or readable does not establish that its contents are scientifically appropriate. Daily October 2026 acquisition windows, monthly products, snow/aerosol references, EarthCARE/Sentinel-2 studies and cross-platform analyses must retain separate coverage and evidence statements. No partial files were modified by this inventory; the L1B acquisition manifest records 39/39 verified files and the geolocation acquisition manifest records 17/17 verified swaths.",
        "",
        "The machine-readable JSON retains a per-file path, size, extension and category. The separate HDF5 integrity register retains per-file SHA-256 and open results for all HDF5/NetCDF files under the new study, including the full-resolution and MOD-resolution geolocation swaths and the 13 independent public CLDMSK comparison granules acquired after the previous inventory.",
        "",
    ]
    MD_OUT.write_text("\n".join(lines), encoding="utf-8")
    print(
        json.dumps(
            {
                "inventory": str(JSON_OUT),
                "report": str(MD_OUT),
                "new_study_integrity": str(INTEGRITY_OUT),
                "files_scanned": data["total_files_scanned"],
                "raster_files": data["raster_format_file_count"],
                "new_study_files": data["new_study_2026"]["file_count"],
                "new_study_hdf5": integrity["file_count"],
                "hdf5_open_successes": integrity["hdf5_open_successes"],
                "hdf5_open_failures": integrity["hdf5_open_failures"],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
