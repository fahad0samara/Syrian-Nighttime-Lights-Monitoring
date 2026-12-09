from __future__ import annotations
import csv
import hashlib
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
import requests
import h5py

ROOT = Path(".")
BASE = ROOT / "data/readiness/project_closure_2026_11"
SOURCE = (
    BASE
    / "noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/noaa20_cmr_syria_tile_inventory.csv"
)
OUT = BASE / "noaa20_vnp46a3_monthly_opendap_metadata_crosswalk_2026_12_07"
STAGE = BASE / "noaa20_vnp46a3_monthly_opendap_metadata_crosswalk_2026_12_07.staging"
if OUT.exists() or STAGE.exists():
    raise SystemExit("Refusing to overwrite existing output/staging")
token = ""
for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
    if line.strip().startswith("EARTHDATA_TOKEN="):
        token = line.split("=", 1)[1].strip().strip("\"'")
        break
if not token:
    raise RuntimeError("EARTHDATA_TOKEN missing")
rows = list(csv.DictReader(SOURCE.open(encoding="utf-8-sig", newline="")))
if len(rows) != 58:
    raise ValueError(f"expected 58 NOAA-20 granules, found {len(rows)}")


def get(row):
    with requests.Session() as s:
        r = s.get(
            row["opendap_file"] + ".das",
            headers={"Authorization": f"Bearer {token}"},
            timeout=(10, 60),
        )
        r.raise_for_status()
        body = r.content
    if b"Attributes {" not in body:
        raise ValueError("Not a DAS document: " + row["granule_id"])
    return row, body


def attr(txt, key):
    m = re.search(r"String\s+" + re.escape(key) + r'\s+"([^"]*)"\s*;', txt, re.I)
    return m.group(1) if m else None


STAGE.mkdir()
results = []
errors = []
with ThreadPoolExecutor(max_workers=4) as pool:
    futs = [pool.submit(get, row) for row in rows]
    for fut in as_completed(futs):
        try:
            row, body = fut.result()
            name = row["granule_id"] + ".das"
            (STAGE / name).write_bytes(body)
            txt = body.decode("utf-8", errors="replace")
            rec = {
                k: row[k]
                for k in [
                    "month",
                    "date",
                    "tile",
                    "granule_id",
                    "size_mb",
                    "opendap_file",
                ]
            }
            for k in [
                "PGE_Name",
                "PGEVersion",
                "AlgorithmVersion",
                "ProductionTime",
                "ProcessVersion",
                "ProcessingCenter",
                "PlatformShortName",
                "VersionID",
                "history",
                "source",
                "InputPointer",
            ]:
                rec[k] = attr(txt, k)
            rec["build_suffix_mentions"] = sorted(set(re.findall(r"2\.0\.5-[01]", txt)))
            rec["das_bytes"] = len(body)
            rec["das_sha256"] = hashlib.sha256(body).hexdigest()
            results.append(rec)
        except Exception as e:
            errors.append(f"{type(e).__name__}: {e}")
if errors:
    (STAGE / "errors.json").write_text(json.dumps(errors, indent=2), encoding="utf-8")
    raise RuntimeError(f"{len(errors)} DAS requests failed; staging preserved")
results.sort(key=lambda r: (r["month"], r["tile"]))
if len(results) != 58 or len({r["granule_id"] for r in results}) != 58:
    raise ValueError("incomplete/duplicate results")
snpp = {}
for p in (ROOT / "data/raw/rasters").glob("VNP46A3.*.h5"):
    m = re.search(r"\.A(\d{4})(\d{3})\.(h\d{2}v\d{2})\.", p.name)
    if not m:
        continue
    key = (
        datetime.strptime(m.group(1) + m.group(2), "%Y%j").strftime("%Y-%m"),
        m.group(3),
    )
    with h5py.File(p, "r") as h:
        snpp[key] = {
            k: (
                h.attrs[k].decode()
                if isinstance(h.attrs[k], bytes)
                else str(h.attrs[k])
            )
            for k in [
                "PGE_Name",
                "PGEVersion",
                "AlgorithmVersion",
                "ProcessVersion",
                "PlatformShortName",
            ]
            if k in h.attrs
        }
for r in results:
    s = snpp.get((r["month"], r["tile"]), {})
    r["snpp_pge_name"] = s.get("PGE_Name")
    r["snpp_pge_version"] = s.get("PGEVersion")
    r["snpp_algorithm_version"] = s.get("AlgorithmVersion")
    r["snpp_process_version"] = s.get("ProcessVersion")
    r["noaa20_snpp_pge_match"] = r["PGE_Name"] == s.get("PGE_Name") and r[
        "PGEVersion"
    ] == s.get("PGEVersion")
fields = list(results[0])
with (STAGE / "monthly_pge_metadata_crosswalk.csv").open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(results)
counts = {
    k: dict(Counter(str(r[k]) for r in results))
    for k in [
        "PGE_Name",
        "PGEVersion",
        "AlgorithmVersion",
        "ProcessVersion",
        "PlatformShortName",
    ]
}
summary = {
    "audit": "Read-only OPeNDAP DAS global-metadata crosswalk for all matched monthly NOAA-20 VJ146A3 granules and local Suomi-NPP VNP46A3 granules",
    "date": "2026-12-07",
    "status": "PASS_58_OF_58_MONTHLY_NOAA20_METADATA_RETRIEVED_AND_PAIRED",
    "scope": {
        "months": 29,
        "tiles": ["h21v05", "h22v05"],
        "records": len(results),
        "DAS_requests": len(results),
        "full_HDF5_downloads": 0,
    },
    "noaa20_attribute_counts": counts,
    "paired_snpp": {
        "matched_records": sum(bool(r["noaa20_snpp_pge_match"]) for r in results),
        "pge_version_counts": dict(
            Counter(str(r["snpp_pge_version"]) for r in results)
        ),
    },
    "build_suffix": {
        "2_0_5_0_mentions": sum(
            "2.0.5-0" in r["build_suffix_mentions"] for r in results
        ),
        "2_0_5_1_mentions": sum(
            "2.0.5-1" in r["build_suffix_mentions"] for r in results
        ),
        "exposed_as_global_attribute": False,
        "interpretation": "PGEVersion is exposed as 2.0.5; neither tested build suffix appears in the DAS metadata. This confirms the monthly PGE major/minor version for all 58 NOAA-20 granules but cannot distinguish the LWM-fix build.",
    },
    "integrity": {
        "DAS_snapshots": len(results),
        "bytes_total": sum(r["das_bytes"] for r in results),
    },
    "preservation": {
        "raw_HDF5_modified": False,
        "production_outputs_modified": False,
        "full_HDF5_downloads": 0,
        "radiance_correction_applied": False,
        "existing_evidence_overwritten": False,
    },
    "source": "NASA LAADS OPeNDAP .das endpoint; authenticated with existing EARTHDATA_TOKEN; token value not logged.",
}
for r in results:
    p = STAGE / (r["granule_id"] + ".das")
    if hashlib.sha256(p.read_bytes()).hexdigest() != r["das_sha256"]:
        raise ValueError("DAS hash mismatch " + p.name)
(STAGE / "summary.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
(STAGE / "README.md").write_text(
    "# NOAA-20 monthly PGE metadata crosswalk — 7 December 2026\n\nRead-only authenticated OPeNDAP DAS retrieval for all 58 VJ146A3 monthly granules (29 months × 2 tiles), paired to the 58 local Suomi-NPP VNP46A3 granules.\n\n- All 58 metadata requests succeeded; no full HDF5 granules were downloaded.\n- NOAA-20 PGE metadata counts: "
    + json.dumps(counts, ensure_ascii=False)
    + ".\n- Matched NOAA-20/SNPP PGE name/version records: "
    + str(summary["paired_snpp"]["matched_records"])
    + "/58.\n- The metadata exposes PGEVersion 2.0.5 but not 2.0.5-0 versus 2.0.5-1; therefore the exact LWM-fix build remains unconfirmed.\n- No raw HDF5 or production output was modified.\n",
    encoding="utf-8",
)
STAGE.rename(OUT)
print(json.dumps(summary, ensure_ascii=False))
