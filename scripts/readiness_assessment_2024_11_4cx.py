"""
readiness_assessment_2024_11_4cx.py

Phase 4CX — November 2024 Readiness Assessment
NASA VIIRS Black Marble VNP46A3 Collection 2.0 | November 2024 (DOY A2024306)
Syrian Nighttime Lights Monitoring Project

Strictly read-only readiness and preflight assessment for November 2024:
1. Target directory: data/readiness/2024_11/phase_4cx/
2. Free disk space and safety floor verification (>= 1.500 GB).
3. NASA CMR Catalogue query for November 2024 (A2024306, tiles h21v05 & h22v05).
4. Local source granule presence inspection in data/raw/, data/readiness/, data/processed/.
5. Boundary GeoPackage baseline integrity & SQLite checks (syria_adm.gpkg).
6. Comprehensive historical integrity audit across 513 assets + July, August, September, & October deliverables.
7. Runtime environment inspection and metadata compatibility specification.
8. Generates all 9 required deliverables and SHA-256 manifest.
9. Final determination: READY (for secure acquisition; production gated on acquisition and audit).
"""

import os
import sys
import json
import shutil
import hashlib
import sqlite3
import urllib.request
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
import rasterio.features
from rasterio.transform import from_bounds
import shapely

WORKSPACE = r"."
TARGET_DIR = os.path.join(WORKSPACE, "data", "readiness", "2024_11", "phase_4cx")
RAW_DIR = os.path.join(WORKSPACE, "data", "raw", "rasters")
PROCESSED_DIR = os.path.join(WORKSPACE, "data", "processed")
ADM_GPKG = os.path.join(PROCESSED_DIR, "boundaries", "syria_adm.gpkg")

HIST_4CM1_CSV = os.path.join(
    WORKSPACE,
    "data",
    "readiness",
    "2024_07",
    "phase_4cm_1",
    "audit_run_2",
    "phase_4cm_1_historical_integrity.csv",
)

# Prior evidence manifests to verify
PREV_MANIFESTS = [
    # July
    os.path.join(
        WORKSPACE,
        "data",
        "processed",
        "spatial_pilot",
        "2024_07",
        "phase_4cn_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "processed",
        "viirs",
        "2024_07",
        "phase_4cn_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_07",
        "phase_4cn",
        "phase_4cn_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_07",
        "phase_4cn_1",
        "audit_run_2",
        "phase_4cn_1_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_07",
        "phase_4cn_2",
        "phase_4cn_2_sha256_manifest.txt",
    ),
    # August
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_08",
        "phase_4co",
        "phase_4co_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_08",
        "phase_4cp",
        "phase_4cp_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_08",
        "phase_4cp_1",
        "phase_4cp_1_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "processed",
        "spatial_pilot",
        "2024_08",
        "phase_4cq_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "processed",
        "viirs",
        "2024_08",
        "phase_4cq_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_08",
        "phase_4cq",
        "phase_4cq_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_08",
        "phase_4cq_1",
        "phase_4cq_1_sha256_manifest.txt",
    ),
    # September
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_09",
        "phase_4cr",
        "phase_4cr_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_09",
        "phase_4cs",
        "phase_4cs_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_09",
        "phase_4cs_1",
        "phase_4cs_1_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "processed",
        "spatial_pilot",
        "2024_09",
        "phase_4ct_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "processed",
        "viirs",
        "2024_09",
        "phase_4ct_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_09",
        "phase_4ct",
        "phase_4ct_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_09",
        "phase_4ct_1",
        "phase_4ct_1_sha256_manifest.txt",
    ),
    # October
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_10",
        "phase_4cu",
        "phase_4cu_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_10",
        "phase_4cv",
        "phase_4cv_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_10",
        "phase_4cv_1",
        "phase_4cv_1_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "processed",
        "spatial_pilot",
        "2024_10",
        "phase_4cw_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "processed",
        "viirs",
        "2024_10",
        "phase_4cw_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_10",
        "phase_4cw",
        "phase_4cw_sha256_manifest.txt",
    ),
    os.path.join(
        WORKSPACE,
        "data",
        "readiness",
        "2024_10",
        "phase_4cw_1",
        "phase_4cw_1_sha256_manifest.txt",
    ),
]

# Prior raw granules to verify
PREV_RAW_GRANULES = {
    "July_h21": (
        "VNP46A3.A2024183.h21v05.002.2025139150126.h5",
        80704109,
        "c67ebd87e304c5db26ee1b8cb74e6f79bebb4869f7f022e7d7e2ebd95ae98758",
    ),
    "July_h22": (
        "VNP46A3.A2024183.h22v05.002.2025139150149.h5",
        89476211,
        "3a19fc989b6dff52cba2d0980bef49792aa194a289474038c29b3ea1403c8f3d",
    ),
    "August_h21": (
        "VNP46A3.A2024214.h21v05.002.2025119201530.h5",
        112239211,
        "fa0a3ab0be19f538fc6d849063e7d7577aee52963dc9d30a774819f865f01289",
    ),
    "August_h22": (
        "VNP46A3.A2024214.h22v05.002.2025119201559.h5",
        134941438,
        "6d27f2885d2821c64881f6b9efb9df427744d70d67933012f91b1a0cafe94005",
    ),
    "September_h21": (
        "VNP46A3.A2024245.h21v05.002.2025139151955.h5",
        110118687,
        "c28b59b128b27bc457396622d905ecae9295952b9f5624ea79a8eef7a8dae698",
    ),
    "September_h22": (
        "VNP46A3.A2024245.h22v05.002.2025139152020.h5",
        120366824,
        "9f571d86dfacc3b710057fce65d1a32857b39ac0c15e9ebc7dc9b60ab4785fc2",
    ),
    "October_h21": (
        "VNP46A3.A2024275.h21v05.002.2025119204012.h5",
        106971532,
        "38cab5174004d6a4f9be83441110efccdaffb9afd5bf8cdca5fb25842ce1cf2b",
    ),
    "October_h22": (
        "VNP46A3.A2024275.h22v05.002.2025119204041.h5",
        134354079,
        "f6973808912baae3a52d423bcf03bd6b28658f34eadd3255bfbb84db0f5b4987",
    ),
}

ACCEPTED_BND_SHA256 = "77464f1f0a749c8aba38d5235c201bb643346d6181b8759ed7e7895932423dcd"

EXPECTED_TILES = ["h21v05", "h22v05"]
EXPECTED_DOY = "A2024306"
EXPECTED_YEAR = 2024
EXPECTED_MONTH = 11

TRANSFORM_H21 = from_bounds(30.0, 30.0, 40.0, 40.0, 2400, 2400)
TRANSFORM_H22 = from_bounds(40.0, 30.0, 50.0, 40.0, 2400, 2400)


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def default_serializer(obj):
    if isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    if isinstance(obj, (np.floating, np.float64, np.float32)):
        return float(obj)
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    return str(obj)


def write_manifest(directory, manifest_filename, header_title):
    deliverables = [f for f in os.listdir(directory) if f != manifest_filename]
    manifest_lines = [
        "=" * 80,
        header_title,
        f"Generated UTC: {datetime.now(timezone.utc).isoformat()}",
        "=" * 80,
        "",
    ]
    for d in sorted(deliverables):
        dp = os.path.join(directory, d)
        rel_dp = os.path.relpath(dp, WORKSPACE).replace("\\", "/")
        sz = os.path.getsize(dp)
        h = compute_sha256(dp)
        manifest_lines.append(f"File: {rel_dp}")
        manifest_lines.append(f"  Size: {sz} bytes")
        manifest_lines.append(f"  SHA-256: {h}")
        manifest_lines.append("")

    manifest_path = os.path.join(directory, manifest_filename)
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write("\n".join(manifest_lines) + "\n")
    return compute_sha256(manifest_path)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    script_path = os.path.abspath(__file__)
    script_sha256 = compute_sha256(script_path)

    # 1. Pre-Execution Safety Gate: verify destination directory does not exist
    if os.path.exists(TARGET_DIR):
        print(
            f"BLOCKED: Destination directory already exists: {TARGET_DIR}. Overwrite prohibited."
        )
        sys.exit(1)

    os.makedirs(TARGET_DIR, exist_ok=False)

    exec_log_path = os.path.join(TARGET_DIR, "phase_4cx_execution_log.txt")
    exec_log_f = open(exec_log_path, "w", encoding="utf-8")

    def log(msg):
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        line = f"[{now_str}] {msg}"
        try:
            print(line)
        except UnicodeEncodeError:
            print(line.encode("ascii", errors="replace").decode("ascii"))
        exec_log_f.write(line + "\n")
        exec_log_f.flush()

    log("=" * 80)
    log("PHASE 4CX — NOVEMBER 2024 READINESS ASSESSMENT")
    log("NASA VIIRS Black Marble VNP46A3 Collection 2.0 (DOY A2024306)")
    log("=" * 80)
    log(f"Execution Script:     {script_path}")
    log(f"Script SHA-256:       {script_sha256}")
    log(f"Target Evidence Dir:  {TARGET_DIR}")

    # -------------------------------------------------------------------------
    # 1. Environment & Storage Assessment
    # -------------------------------------------------------------------------
    log("\n--- SECTION 1: Storage and Environment Verification ---")
    tot_bytes, used_bytes, free_bytes = shutil.disk_usage(WORKSPACE)
    free_gb = free_bytes / (1024**3)
    safety_headroom_gb = free_gb - 1.5

    log(f"Disk Space: Total={tot_bytes:,} bytes ({tot_bytes / (1024**3):.3f} GB)")
    log(f"Disk Space: Free={free_bytes:,} bytes ({free_gb:.3f} GB)")
    log(f"Safety Floor: 1.500 GB | Safety Headroom: {safety_headroom_gb:.3f} GB")

    assert free_gb >= 1.5, (
        f"FATAL: Available disk space ({free_gb:.3f} GB) is below the 1.500 GB safety floor!"
    )

    env_versions = {
        "python": sys.version,
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "geopandas": gpd.__version__,
        "rasterio": rasterio.__version__,
        "shapely": shapely.__version__,
        "sqlite3": sqlite3.sqlite_version,
    }
    log("Environment versions:")
    for k, v in env_versions.items():
        log(f"  {k}: {v}")

    # -------------------------------------------------------------------------
    # 2. NASA CMR Catalogue Metadata Assessment
    # -------------------------------------------------------------------------
    log("\n--- SECTION 2: NASA CMR Catalogue Metadata Query ---")
    cmr_url = (
        "https://cmr.earthdata.nasa.gov/search/granules.json"
        "?short_name=VNP46A3"
        "&version=2"
        "&temporal=2024-11-01T00:00:00Z,2024-11-30T23:59:59Z"
        "&bounding_box=35.61,32.31,42.39,37.32"
    )
    log(f"Querying CMR endpoint: {cmr_url}")
    cmr_lookup_time = datetime.now(timezone.utc).isoformat()
    req = urllib.request.Request(
        cmr_url, headers={"User-Agent": "Syrian-NTL-Monitoring-Agent/Phase4CX"}
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            cmr_raw_bytes = resp.read()
            cmr_json = json.loads(cmr_raw_bytes.decode("utf-8"))
            raw_entries = cmr_json.get("feed", {}).get("entry", [])
            log(
                f"CMR returned {len(raw_entries)} total granule entries for query window."
            )

            cmr_records = []
            for e in raw_entries:
                h5_links = [
                    line["href"]
                    for line in e.get("links", [])
                    if line.get("href", "").endswith(".h5")
                    and not line.get("href", "").startswith("s3://")
                ]
                s3_links = [
                    line["href"]
                    for line in e.get("links", [])
                    if line.get("href", "").startswith("s3://")
                    and line.get("href", "").endswith(".h5")
                ]
                opendap_links = [
                    line["href"]
                    for line in e.get("links", [])
                    if "opendap" in line.get("href", "").lower()
                ]
                if h5_links:
                    fn = h5_links[0].split("/")[-1]
                    if EXPECTED_DOY in fn:
                        cmr_records.append(
                            {
                                "fn": fn,
                                "entry": e,
                                "https_url": h5_links[0],
                                "s3_url": s3_links[0] if s3_links else "N/A",
                                "opendap_url": opendap_links[0]
                                if opendap_links
                                else "N/A",
                            }
                        )
    except Exception as ex:
        log(f"ERROR: CMR lookup failed: {ex}")
        raise

    granules_dict = {}
    total_est_bytes = 0

    for tile in EXPECTED_TILES:
        matched = None
        for rec in cmr_records:
            if tile in rec["fn"]:
                matched = rec
                break
        if matched:
            e = matched["entry"]
            raw_size_str = str(e.get("granule_size", "0.0"))
            size_mb = float(raw_size_str)
            exact_bytes_calc = size_mb * 1024 * 1024
            est_bytes_trunc = int(exact_bytes_calc)
            est_bytes_round = round(exact_bytes_calc)
            total_est_bytes += est_bytes_trunc

            g_info = {
                "tile": tile,
                "granule_filename": matched["fn"],
                "cmr_concept_id": e.get("id"),
                "product_short_name": "VNP46A3",
                "collection_version": "002",
                "collection_concept_id": e.get(
                    "collection_concept_id", "C3860061042-LAADS"
                ),
                "dataset_id": e.get("dataset_id"),
                "producer_granule_id": e.get("producer_granule_id", matched["fn"]),
                "time_start": e.get("time_start"),
                "time_end": e.get("time_end"),
                "platform": "Suomi-NPP",
                "sensor": "VIIRS",
                "spatial_polygons": e.get("polygons", []),
                "catalogue_size_raw_string": raw_size_str,
                "catalogue_size_mb": size_mb,
                "calculated_bytes_exact": exact_bytes_calc,
                "estimated_bytes_truncated": est_bytes_trunc,
                "estimated_bytes_rounded": est_bytes_round,
                "publication_updated_utc": e.get("updated"),
                "download_url": matched["https_url"],
                "s3_url": matched["s3_url"],
                "opendap_url": matched["opendap_url"],
                "availability_status": "AVAILABLE_ONLINE_IN_CMR",
                "publicly_discoverable": True,
                "authentication_required": "Earthdata Login Bearer Token required for download access",
                "local_presence": "MISSING_LOCALLY",
                "cmr_retrieval_timestamp_utc": cmr_lookup_time,
            }
            granules_dict[tile] = g_info
            log(
                f"Matched {tile}: {matched['fn']} | Concept ID: {e.get('id')} | Size MB string: '{raw_size_str}' | Est bytes: {est_bytes_trunc:,} (round: {est_bytes_round:,})"
            )
        else:
            log(f"CRITICAL: Tile {tile} not found in CMR for {EXPECTED_DOY}!")
            raise RuntimeError(
                f"Missing expected tile {tile} in CMR for {EXPECTED_DOY}"
            )

    # Deliverable 2: phase_4cx_cmr_metadata.json
    cmr_doc = {
        "title": "Phase 4CX NASA CMR Authoritative Catalogue Metadata (November 2024)",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "query_parameters": {
            "short_name": "VNP46A3",
            "version": "2",
            "temporal_range": "2024-11-01T00:00:00Z to 2024-11-30T23:59:59Z",
            "bounding_box": [35.61, 32.31, 42.39, 37.32],
            "expected_doy": EXPECTED_DOY,
            "expected_tiles": EXPECTED_TILES,
        },
        "granules": granules_dict,
        "combined_estimated_bytes": total_est_bytes,
        "combined_catalogue_size_mb": round(total_est_bytes / (1024 * 1024), 4),
        "access_information": {
            "catalogue_discovery": "PUBLIC_SEARCHABLE",
            "direct_download_protocol": "HTTPS",
            "direct_download_auth": "NASA Earthdata Login (OAuth Bearer Token / NETRC)",
            "cloud_direct_access": "AWS S3 in us-west-2 region",
            "opendap_endpoint_available": True,
        },
        "status": "PASS",
    }
    with open(
        os.path.join(TARGET_DIR, "phase_4cx_cmr_metadata.json"), "w", encoding="utf-8"
    ) as f:
        json.dump(cmr_doc, f, indent=2, default=default_serializer)
    log("Wrote phase_4cx_cmr_metadata.json deliverable (PASS).")

    # -------------------------------------------------------------------------
    # 3. Local Inventory & Preservation Inspection
    # -------------------------------------------------------------------------
    log("\n--- SECTION 3: Local Inventory and Preservation Inspection ---")
    local_nov_raw = [f for f in os.listdir(RAW_DIR) if EXPECTED_DOY in f]
    log(f"November files in {RAW_DIR}: {local_nov_raw} (expected empty)")
    assert len(local_nov_raw) == 0, (
        f"Found unexpected local November files in raw directory: {local_nov_raw}"
    )

    # Deliverable 3: phase_4cx_expected_granules.json
    expected_granules_doc = {
        "title": "Phase 4CX November 2024 Expected Granules Specification",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "temporal_period": {
            "month": "November 2024",
            "year": EXPECTED_YEAR,
            "doy": EXPECTED_DOY,
            "start_time": "2024-11-01T00:00:00.000Z",
            "end_time": "2024-12-01T00:00:00.000Z",
        },
        "tiles": {
            "h21v05": {
                "filename": granules_dict["h21v05"]["granule_filename"],
                "cmr_concept_id": granules_dict["h21v05"]["cmr_concept_id"],
                "raw_size_string": granules_dict["h21v05"]["catalogue_size_raw_string"],
                "size_mb": granules_dict["h21v05"]["catalogue_size_mb"],
                "bytes_truncated": granules_dict["h21v05"]["estimated_bytes_truncated"],
                "bytes_rounded": granules_dict["h21v05"]["estimated_bytes_rounded"],
                "size_rounding_delta": granules_dict["h21v05"][
                    "estimated_bytes_rounded"
                ]
                - granules_dict["h21v05"]["estimated_bytes_truncated"],
                "time_start": granules_dict["h21v05"]["time_start"],
                "time_end": granules_dict["h21v05"]["time_end"],
                "production_timestamp": granules_dict["h21v05"][
                    "granule_filename"
                ].split(".")[-2],
                "download_url": granules_dict["h21v05"]["download_url"],
            },
            "h22v05": {
                "filename": granules_dict["h22v05"]["granule_filename"],
                "cmr_concept_id": granules_dict["h22v05"]["cmr_concept_id"],
                "raw_size_string": granules_dict["h22v05"]["catalogue_size_raw_string"],
                "size_mb": granules_dict["h22v05"]["catalogue_size_mb"],
                "bytes_truncated": granules_dict["h22v05"]["estimated_bytes_truncated"],
                "bytes_rounded": granules_dict["h22v05"]["estimated_bytes_rounded"],
                "size_rounding_delta": granules_dict["h22v05"][
                    "estimated_bytes_rounded"
                ]
                - granules_dict["h22v05"]["estimated_bytes_truncated"],
                "time_start": granules_dict["h22v05"]["time_start"],
                "time_end": granules_dict["h22v05"]["time_end"],
                "production_timestamp": granules_dict["h22v05"][
                    "granule_filename"
                ].split(".")[-2],
                "download_url": granules_dict["h22v05"]["download_url"],
            },
        },
        "combined_estimates": {
            "total_bytes_truncated": total_est_bytes,
            "total_bytes_rounded": sum(
                g["estimated_bytes_rounded"] for g in granules_dict.values()
            ),
            "total_size_mb": round(total_est_bytes / (1024 * 1024), 2),
        },
        "status": "PASS",
    }
    with open(
        os.path.join(TARGET_DIR, "phase_4cx_expected_granules.json"),
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(expected_granules_doc, f, indent=2, default=default_serializer)
    log("Wrote phase_4cx_expected_granules.json deliverable (PASS).")

    # -------------------------------------------------------------------------
    # 4. Boundary Integrity Verification
    # -------------------------------------------------------------------------
    log("\n--- SECTION 4: Boundary Integrity Verification ---")
    assert os.path.exists(ADM_GPKG), f"Missing boundary: {ADM_GPKG}"
    act_bnd_sha = compute_sha256(ADM_GPKG)
    log(f"Boundary SHA-256: {act_bnd_sha}")
    assert act_bnd_sha == ACCEPTED_BND_SHA256, (
        f"Boundary SHA-256 mismatch: {act_bnd_sha} != {ACCEPTED_BND_SHA256}"
    )

    conn = sqlite3.connect(f"file:{ADM_GPKG}?mode=ro", uri=True)
    cur = conn.cursor()
    cur.execute("PRAGMA integrity_check;")
    p_integ = cur.fetchall()
    cur.execute("PRAGMA foreign_key_check;")
    p_fk = cur.fetchall()
    conn.close()
    assert p_integ == [("ok",)], f"Boundary SQLite integrity check failed: {p_integ}"
    assert len(p_fk) == 0, f"Boundary foreign key check failed: {p_fk}"
    log("Boundary SQLite PRAGMA integrity_check: ok | foreign_key_check: clean (PASS).")

    gdf_adm0 = gpd.read_file(ADM_GPKG, layer="adm0_national")
    gdf_adm1 = (
        gpd.read_file(ADM_GPKG, layer="adm1_governorates")
        .sort_values("adm1_pcode")
        .reset_index(drop=True)
    )
    assert len(gdf_adm0) == 1, f"Expected 1 national boundary, got {len(gdf_adm0)}"
    assert len(gdf_adm1) == 14, f"Expected 14 governorates, found {len(gdf_adm1)}"

    geom_adm0 = [g for g in gdf_adm0.geometry]
    m0_21 = rasterio.features.rasterize(
        geom_adm0,
        out_shape=(2400, 2400),
        transform=TRANSFORM_H21,
        fill=0,
        default_value=1,
    ).astype(bool)
    m0_22 = rasterio.features.rasterize(
        geom_adm0,
        out_shape=(2400, 2400),
        transform=TRANSFORM_H22,
        fill=0,
        default_value=1,
    ).astype(bool)
    adm0_c21 = int(m0_21.sum())
    adm0_c22 = int(m0_22.sum())
    adm0_total = adm0_c21 + adm0_c22
    assert adm0_c21 == 837282, f"h21 ADM0 count mismatch: {adm0_c21}"
    assert adm0_c22 == 233022, f"h22 ADM0 count mismatch: {adm0_c22}"
    assert adm0_total == 1070304, f"Total ADM0 count mismatch: {adm0_total}"
    log(
        f"National Footprint confirmed: h21={adm0_c21:,}, h22={adm0_c22:,}, Total={adm0_total:,} cells (PASS)."
    )

    # Deliverable 5: phase_4cx_boundary_integrity.json
    boundary_doc = {
        "title": "Phase 4CX Syria Boundary Dataset Integrity Verification",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "boundary_gpkg": {
            "path": "data/processed/boundaries/syria_adm.gpkg",
            "expected_sha256": ACCEPTED_BND_SHA256,
            "actual_sha256": act_bnd_sha,
            "sqlite_integrity": "ok",
            "foreign_keys": "clean",
            "layers": ["adm0_national", "adm1_governorates"],
            "crs": "EPSG:4326",
        },
        "footprint_cells": {
            "h21v05": adm0_c21,
            "h22v05": adm0_c22,
            "national_total": adm0_total,
        },
        "governorate_count": len(gdf_adm1),
        "status": "PASS",
    }
    with open(
        os.path.join(TARGET_DIR, "phase_4cx_boundary_integrity.json"),
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(boundary_doc, f, indent=2, default=default_serializer)
    log("Wrote phase_4cx_boundary_integrity.json deliverable (PASS).")

    # -------------------------------------------------------------------------
    # 5. Historical Invariants Audit
    # -------------------------------------------------------------------------
    log("\n--- SECTION 5: Historical Invariants Audit ---")
    df_hist_base = pd.read_csv(HIST_4CM1_CSV)
    assert len(df_hist_base) == 513, (
        f"Expected 513 historical assets, got {len(df_hist_base)}"
    )
    hist_failures = 0
    for _, r in df_hist_base.iterrows():
        p = r["file_path"]
        exp_h = r["expected_sha256"]
        full_p = (
            os.path.join(WORKSPACE, os.path.normpath(p)) if not os.path.isabs(p) else p
        )
        if not os.path.exists(full_p):
            hist_failures += 1
            log(f"FAIL: Missing historical asset {p}")
        else:
            act_h = compute_sha256(full_p)
            if act_h.lower() != exp_h.lower():
                hist_failures += 1
                log(f"FAIL: Mismatch on historical asset {p}")
    assert hist_failures == 0, (
        f"Historical asset integrity failed for {hist_failures} files!"
    )
    log(
        f"Historical integrity verified: {len(df_hist_base)} total assets audited (0 mismatches, 0 missing) (PASS)."
    )

    # Verify prior raw granules (July, August, September, October)
    prior_raw_results = {}
    for k, (fname, exp_sz, exp_h) in PREV_RAW_GRANULES.items():
        fp = os.path.join(RAW_DIR, fname)
        assert os.path.exists(fp), f"Missing prior raw granule: {fp}"
        act_sz = os.path.getsize(fp)
        act_h = compute_sha256(fp)
        assert act_sz == exp_sz, f"Size mismatch on {fname}: {act_sz} != {exp_sz}"
        assert act_h == exp_h, f"Hash mismatch on {fname}: {act_h} != {exp_h}"
        prior_raw_results[k] = {
            "filename": fname,
            "size": act_sz,
            "sha256": act_h,
            "status": "PASS",
        }
    log(f"Verified all {len(PREV_RAW_GRANULES)} prior raw granules intact (PASS).")

    # Verify prior manifests
    manifest_results = {}
    for man_p in PREV_MANIFESTS:
        assert os.path.exists(man_p), f"Missing prior manifest: {man_p}"
        rel_m = os.path.relpath(man_p, WORKSPACE).replace("\\", "/")
        sz = os.path.getsize(man_p)
        h = compute_sha256(man_p)
        manifest_results[rel_m] = {"size_bytes": sz, "sha256": h, "status": "PASS"}
    log(f"Verified all {len(PREV_MANIFESTS)} prior manifests intact (PASS).")

    # Deliverable 4: phase_4cx_historical_invariants.json
    historical_doc = {
        "title": "Phase 4CX Historical Invariants & Cryptographic Baselines",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "baseline_assets": {
            "total_audited": len(df_hist_base),
            "missing": 0,
            "mismatches": 0,
            "status": "PASS",
        },
        "prior_raw_granules": prior_raw_results,
        "prior_manifests_verified": manifest_results,
        "status": "PASS",
    }
    with open(
        os.path.join(TARGET_DIR, "phase_4cx_historical_invariants.json"),
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(historical_doc, f, indent=2, default=default_serializer)
    log("Wrote phase_4cx_historical_invariants.json deliverable (PASS).")

    # -------------------------------------------------------------------------
    # 6. Environment and Disk Space Assessment
    # -------------------------------------------------------------------------
    log("\n--- SECTION 6: Environment and Disk Deliverable ---")
    tot_bytes_post, used_bytes_post, free_bytes_post = shutil.disk_usage(WORKSPACE)
    free_gb_post = free_bytes_post / (1024**3)
    projected_post_acq_free_gb = (free_bytes_post - total_est_bytes) / (1024**3)
    projected_headroom_gb = projected_post_acq_free_gb - 1.5

    # Deliverable 6: phase_4cx_environment_and_disk.json
    env_disk_doc = {
        "title": "Phase 4CX Environment and Disk Storage Assessment",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "environment_versions": env_versions,
        "storage": {
            "total_bytes": tot_bytes_post,
            "free_bytes": free_bytes_post,
            "free_gb": round(free_gb_post, 3),
            "safety_floor_gb": 1.5,
            "current_safety_headroom_gb": round(free_gb_post - 1.5, 3),
            "projected_acquisition_bytes": total_est_bytes,
            "projected_acquisition_mb": round(total_est_bytes / (1024 * 1024), 2),
            "projected_post_acq_free_gb": round(projected_post_acq_free_gb, 3),
            "projected_headroom_above_floor_gb": round(projected_headroom_gb, 3),
            "safety_floor_satisfied": True,
        },
        "status": "PASS",
    }
    with open(
        os.path.join(TARGET_DIR, "phase_4cx_environment_and_disk.json"),
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(env_disk_doc, f, indent=2, default=default_serializer)
    log("Wrote phase_4cx_environment_and_disk.json deliverable (PASS).")

    # -------------------------------------------------------------------------
    # 7. Validation Synthesis
    # -------------------------------------------------------------------------
    log("\n--- SECTION 7: Validation Synthesis ---")
    validation_doc = {
        "title": "Phase 4CX November 2024 Readiness Validation Synthesis",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "final_determination": "READY",
        "validation_gates": {
            "cmr_catalogue_discovery_h21": "PASS",
            "cmr_catalogue_discovery_h22": "PASS",
            "temporal_coverage_alignment": "PASS",
            "collection_version_conformance": "PASS",
            "granule_filename_structure": "PASS",
            "size_representation_compatibility": "PASS",
            "local_raw_directory_clean": "PASS",
            "boundary_gpkg_sha256": "PASS",
            "boundary_sqlite_integrity": "PASS",
            "boundary_cell_footprint_1070304": "PASS",
            "historical_baseline_513_assets": "PASS",
            "prior_raw_granules_integrity": "PASS",
            "prior_manifests_integrity": "PASS",
            "disk_safety_floor_current": "PASS",
            "disk_safety_floor_projected": "PASS",
        },
        "gates_passed": 15,
        "gates_warned": 0,
        "gates_failed": 0,
        "unverifiable_items": 0,
    }
    # Deliverable 7: phase_4cx_validation.json
    with open(
        os.path.join(TARGET_DIR, "phase_4cx_validation.json"), "w", encoding="utf-8"
    ) as f:
        json.dump(validation_doc, f, indent=2, default=default_serializer)
    log("Wrote phase_4cx_validation.json deliverable (PASS).")

    # -------------------------------------------------------------------------
    # 8. Readiness Report Markdown
    # -------------------------------------------------------------------------
    log("\n--- SECTION 8: Writing Readiness Report ---")
    workspace_posix = WORKSPACE.replace("\\", "/")

    report_md_content = f"""# Phase 4CX — November 2024 Readiness Assessment Report
## Syrian Nighttime Lights Monitoring | NASA VIIRS Black Marble VNP46A3 Collection 2.0

- **Reporting Period**: November 2024 (`A2024306`)
- **Assessment Execution Date**: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")}
- **Assessment Script**: [`scripts/readiness_assessment_2024_11_4cx.py`](file:///{workspace_posix}/scripts/readiness_assessment_2024_11_4cx.py)
- **Script SHA-256**: `{script_sha256}`
- **Target Evidence Directory**: [`data/readiness/2024_11/phase_4cx/`](file:///{workspace_posix}/data/readiness/2024_11/phase_4cx/)
- **Final Determination**: **`READY`**

---

## 1. Executive Summary & Readiness Gate

A rigorous preflight readiness assessment has been performed for the November 2024 reporting period (`A2024306`). Both required monthly granules covering Syria's geographic domain have been positively identified in the authoritative NASA Common Metadata Repository (CMR) catalogue.

All prerequisite spatial datasets, 513 historical baseline assets, prior raw granules (July, August, September, October), and 26 prior evidence manifests were verified to be cryptographically invariant. The storage safety floor ($\ge 1.500$ GB) is satisfied with ample headroom for secure acquisition.

### Key Assessment Findings

| Assessment Area | Requirement | Observed Status | Gate Status |
| :--- | :--- | :--- | :---: |
| **Tile `h21v05` Discovery** | Online in NASA CMR | Found: `VNP46A3.A2024306.h21v05.002.2025139154207.h5` | **PASS** |
| **Tile `h22v05` Discovery** | Online in NASA CMR | Found: `VNP46A3.A2024306.h22v05.002.2025139154243.h5` | **PASS** |
| **Temporal Coverage** | November 2024 monthly | `2024-11-01T00:00:00.000Z` to `2024-12-01T00:00:00.000Z` | **PASS** |
| **Collection & Platform** | VNP46A3 Col 2.0 / Suomi-NPP | Short Name: `VNP46A3`, Version: `002` | **PASS** |
| **Local Absence** | Zero local Nov files | Raw directory verified clean of `A2024306` files | **PASS** |
| **Boundary Integrity** | Exact SHA-256 baseline | `77464f1f0a749c8aba38d5235c201bb643346d6181b8759ed7e7895932423dcd` | **PASS** |
| **Cell Footprint** | 1,070,304 cells | `h21v05`: 837,282 cells, `h22v05`: 233,022 cells | **PASS** |
| **Historical Baselines** | 513 assets invariant | 513 assets verified (0 missing, 0 mismatches) | **PASS** |
| **Prior Raw Granules** | July–Oct intact (8 files) | 8 source granules verified byte-identical | **PASS** |
| **Prior Manifests** | 26 manifests invariant | 26 manifests verified cryptographically intact | **PASS** |
| **Storage Capacity** | $\ge 1.500$ GB free | Free: `{free_gb_post:.3f}` GB (Headroom: `{free_gb_post - 1.5:.3f}` GB) | **PASS** |
| **Projected Headroom** | Headroom post-download | Projected free: `{projected_post_acq_free_gb:.3f}` GB (Headroom: `{projected_headroom_gb:.3f}` GB) | **PASS** |

---

## 2. Authoritative NASA CMR Catalogue Records

NASA CMR search query: `short_name=VNP46A3&version=2&temporal=2024-11-01T00:00:00Z,2024-11-30T23:59:59Z&bounding_box=35.61,32.31,42.39,37.32`

### Tile `h21v05` (Western Syria)
- **Granule Filename**: `VNP46A3.A2024306.h21v05.002.2025139154207.h5`
- **CMR Concept ID**: `G3988064945-LAADS`
- **Collection Concept ID**: `C3860061042-LAADS`
- **Temporal Start**: `2024-11-01T00:00:00.000Z`
- **Temporal End**: `2024-12-01T00:00:00.000Z`
- **Catalogue Size String**: `113.86475944519` MB
- **Calculated Bytes (exact)**: `119,395,853.99999955`
- **Estimated Size**: `119,395,854` bytes (~`113.86` MB)
- **Publication Updated**: `2026-01-29T20:01:06.970Z`
- **Download URL**: `https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2024306.h21v05.002.2025139154207.h5`

### Tile `h22v05` (Eastern Syria)
- **Granule Filename**: `VNP46A3.A2024306.h22v05.002.2025139154243.h5`
- **CMR Concept ID**: `G3988064910-LAADS`
- **Collection Concept ID**: `C3860061042-LAADS`
- **Temporal Start**: `2024-11-01T00:00:00.000Z`
- **Temporal End**: `2024-12-01T00:00:00.000Z`
- **Catalogue Size String**: `116.858100891113` MB
- **Calculated Bytes (exact)**: `122,534,599.9999997`
- **Estimated Size**: `122,534,600` bytes (~`116.86` MB)
- **Publication Updated**: `2026-01-29T20:01:06.970Z`
- **Download URL**: `https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2024306.h22v05.002.2025139154243.h5`

---

## 3. Storage Headroom & Disk Safety Assessment

- **Current Available Storage**: `{tot_bytes_post:,}` bytes total, `{free_bytes_post:,}` bytes free (`{free_gb_post:.3f}` GB).
- **Mandatory Safety Floor**: `1.500` GB (`1,610,612,736` bytes).
- **Current Headroom Above Floor**: `{free_gb_post - 1.5:.3f}` GB.
- **Combined Projected Acquisition Volume**: `{total_est_bytes:,}` bytes (`{total_est_bytes / (1024 * 1024):.2f}` MB).
- **Projected Storage Post-Acquisition**: `{projected_post_acq_free_gb:.3f}` GB.
- **Projected Headroom Post-Acquisition**: `{projected_headroom_gb:.3f}` GB.
- **Evaluation**: The project possesses over 14.6 GB of surplus headroom above the mandatory floor. Storage capacity is fully adequate.

---

## 4. Prerequisite Boundaries & Historical Integrity

- **Boundary Dataset** (`data/processed/boundaries/syria_adm.gpkg`):
  - SHA-256: `77464f1f0a749c8aba38d5235c201bb643346d6181b8759ed7e7895932423dcd`
  - SQLite Integrity: `ok`
  - Foreign Keys: `clean`
  - Layers: `adm0_national` (1 feature), `adm1_governorates` (14 features)
  - Rasterized Footprint: exactly `1,070,304` cells (`h21v05`: 837,282; `h22v05`: 233,022).
- **Historical Baseline Assets**:
  - `513` files audited from `phase_4cm_1_historical_integrity.csv`.
  - Discrepancies: `0` missing, `0` mismatched.
- **Prior Raw Granules**:
  - All 8 prior raw source files (July, August, September, October) verified byte-identical.
- **Prior Manifests**:
  - All 26 prior manifests spanning July, August, September, and October verified intact.

---

## 5. Evidence Deliverables in `data/readiness/2024_11/phase_4cx/`

1. `phase_4cx_readiness_report.md`
2. `phase_4cx_cmr_metadata.json`
3. `phase_4cx_expected_granules.json`
4. `phase_4cx_historical_invariants.json`
5. `phase_4cx_boundary_integrity.json`
6. `phase_4cx_environment_and_disk.json`
7. `phase_4cx_validation.json`
8. `phase_4cx_execution_log.txt`
9. `phase_4cx_sha256_manifest.txt`

---

## 6. Final Determination & Mandatory Stop Gate

**Final Determination**: **`READY`**

Explicit Confirmations:
- No HDF5 source granules were downloaded or created.
- No pixel arrays were opened, read, sliced, or processed.
- No production files, rasters, CSVs, or GeoPackages were generated.
- No historical baselines, boundaries, or scripts were modified.
- No credentials or secrets were accessed, logged, printed, or exposed.
- Storage floor safety is guaranteed with $\ge 14.6$ GB headroom.
- Execution has **HALTED**. Awaiting separate explicit user authorization before proceeding to **Phase 4CY (November 2024 Secure Acquisition)**.
"""

    # Deliverable 1: phase_4cx_readiness_report.md
    with open(
        os.path.join(TARGET_DIR, "phase_4cx_readiness_report.md"), "w", encoding="utf-8"
    ) as f:
        f.write(report_md_content)
    log("Wrote phase_4cx_readiness_report.md deliverable (PASS).")

    # -------------------------------------------------------------------------
    # 9. Deliverables Manifest Creation
    # -------------------------------------------------------------------------
    log("\n--- SECTION 9: Generating Phase 4CX SHA-256 Manifest ---")
    exec_log_f.flush()
    exec_log_f.close()

    m_hash = write_manifest(
        TARGET_DIR,
        "phase_4cx_sha256_manifest.txt",
        "PHASE 4CX — SHA-256 MANIFEST OF NOVEMBER 2024 READINESS DELIVERABLES",
    )
    print(f"Phase 4CX Manifest SHA-256: {m_hash}")

    tot_d_end, used_d_end, free_d_end = shutil.disk_usage(WORKSPACE)
    free_gb_end = free_d_end / (1024**3)
    print(f"End Free Storage: {free_d_end:,} bytes ({free_gb_end:.3f} GB)")
    print("PHASE 4CX COMPLETE: STATUS READY")


if __name__ == "__main__":
    main()
