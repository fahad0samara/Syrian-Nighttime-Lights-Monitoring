from __future__ import annotations
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import h5py

ROOT = Path(__file__).resolve().parents[1]
RASTER = ROOT / "data/raw/rasters"
OUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07"
)
PCR_URL = "https://modaps.modaps.eosdis.nasa.gov/cgi-bin/PCR_detail.cgi?file=/VNP/VNP_PCR25-001.dat"
EFFECTIVE = dt.date(2025, 3, 18)


def txt(x):
    return x.decode("utf-8", "replace") if isinstance(x, bytes) else str(x)


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def run():
    if OUT.exists():
        raise FileExistsError(OUT)
    files = sorted(RASTER.glob("VNP46A3*.h5"))
    if len(files) != 58:
        raise ValueError(f"Expected 58 local VNP46A3 files, got {len(files)}")
    rows = []
    for p in files:
        with h5py.File(p, "r") as f:
            version = txt(f.attrs.get("PGEVersion", ""))
            row = {
                "file": p.name,
                "platform": txt(f.attrs.get("PlatformShortName", "")),
                "pge_name": txt(f.attrs.get("PGE_Name", "")),
                "pge_number": txt(f.attrs.get("PGENumber", "")),
                "pge_version": version,
                "algorithm_version": txt(f.attrs.get("AlgorithmVersion", "")),
                "production_time": txt(f.attrs.get("ProductionTime", "")),
                "production_date": txt(f.attrs.get("ProductionTime", ""))[:10],
                "input_granules": txt(f.attrs.get("NumberofInputGranules", "")),
                "sha256": sha(p),
                "size_bytes": p.stat().st_size,
            }
        if (
            row["platform"] != "SUOMI-NPP"
            or row["pge_name"] != "PGE556"
            or version != "2.0.5"
        ):
            raise ValueError(f"Unexpected metadata: {row}")
        if not row["production_date"]:
            raise ValueError(f"Missing ProductionTime: {p}")
        row["post_pcr_effective_date"] = (
            dt.date.fromisoformat(row["production_date"]) >= EFFECTIVE
        )
        rows.append(row)
    months = {x["file"].split(".")[1] for x in rows}
    if (
        len(months) != 29
        or len(rows) != 58
        or not all(x["post_pcr_effective_date"] for x in rows)
    ):
        raise ValueError("Coverage or effective-date invariant failed")
    OUT.mkdir(parents=False, exist_ok=False)
    with (OUT / "pge556_local_file_metadata.csv").open(
        "w", encoding="utf-8", newline=""
    ) as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    report = {
        "audit": "Read-only local VNP46A3 PGE556 build-suffix evidence review",
        "audit_date": "2026-12-07",
        "status": "PASS_LOCAL_METADATA_INVENTORY_BUILD_SUFFIX_UNRESOLVED",
        "local_files": len(rows),
        "unique_acquisition_months": len(months),
        "tiles_per_month": 2,
        "platform_counts": {"SUOMI-NPP": len(rows)},
        "pge_counts": {"PGE556|2.0.5": len(rows)},
        "production_time_min": min(x["production_time"] for x in rows),
        "production_time_max": max(x["production_time"] for x in rows),
        "all_produced_on_or_after_pcr_effective_date": True,
        "pcr_effective_date": "2025-03-18",
        "official_pcr_url": PCR_URL,
        "official_pcr_disposition": {
            "PGE556_2.0.5-0": "solar zenith angle processing change",
            "PGE556_2.0.5-1": "solar zenith change plus land-water-mask bug fix",
            "reprocessing": "SNPP C2 monthly/yearly products cleared and reprocessed with the new versions",
        },
        "file_metadata_exposes_build_suffix": False,
        "build_suffix_counts": {"2.0.5-0": None, "2.0.5-1": None},
        "interpretation": "All 58 local monthly VNP46A3 files were produced after the PCR installation date and expose PGE556 / PGEVersion 2.0.5. The HDF5 metadata does not expose the 2.0.5-0 versus 2.0.5-1 build suffix. Therefore post-PCR processing is established, but the land-water-mask fix cannot be confirmed for these exact granules. No inference is made from the production date or PGEVersion alone.",
        "scope_limitations": [
            "VNP46A3 is the Suomi-NPP monthly product; this inventory does not identify PGE556 for any absent JPSS-1 monthly product.",
            "PGE556 monthly build suffix is not the same as daily PGE554/PGE555 versions or upstream DNB SDR LUT identifiers.",
            "This does not prove a cause of the 29-month NOAA-20 minus Suomi-NPP daily-platform radiance difference.",
        ],
        "preservation": {
            "raw_files_modified": False,
            "production_outputs_modified": False,
            "source_metadata_modified": False,
            "correction_applied": False,
        },
        "files": [
            {
                "file": x["file"],
                "production_time": x["production_time"],
                "sha256": x["sha256"],
                "size_bytes": x["size_bytes"],
            }
            for x in rows
        ],
    }
    (OUT / "pge556_build_suffix_local_evidence.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    md = [
        "# PGE556 local build-suffix evidence review",
        "",
        "- Local VNP46A3 files: **58** across **29 months**, two tiles per month.",
        "- HDF5 metadata: **PGE556 / PGEVersion 2.0.5** for all 58 files.",
        "- Production range: **"
        + report["production_time_min"]
        + "** to **"
        + report["production_time_max"]
        + "**.",
        "- All 58 production timestamps are after the NASA PCR 25-001 effective date (18 March 2025).",
        "- The files do not expose the 2.0.5-0 versus 2.0.5-1 build suffix.",
        "",
        "## NASA PCR 25-001",
        "",
        "The PCR describes 2.0.5-0 as the solar-zenith change and 2.0.5-1 as the solar-zenith change plus the land-water-mask bug fix. It states that SNPP monthly/yearly products were cleared and reprocessed with the new versions.",
        "",
        "Official record: " + PCR_URL,
        "",
        "## Disposition",
        "",
        "Post-PCR processing is established, but the specific build and therefore use of the land-water-mask fix are not identifiable from the available HDF5 metadata. Do not infer the suffix from dates or PGEVersion=2.0.5. This is not evidence that the PGE556 issue caused the daily NOAA-20/Suomi-NPP bias.",
        "",
        "No raw or production data was modified; no correction was applied.",
        "",
    ]
    (OUT / "README.md").write_text("\n".join(md), encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(OUT.relative_to(ROOT)),
                "files": len(rows),
                "months": len(months),
                "post_pcr": True,
                "build_suffix_identified": False,
                "production_modified": False,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    run()
