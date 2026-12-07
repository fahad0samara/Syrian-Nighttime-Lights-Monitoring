"""
Syria Administrative Boundary Validation Script (Pre-Acquisition Reviewed)
Project: Syrian Nighttime Lights Monitoring
Source: UN OCHA COD-AB Syria Version 02 (Updated April 2024, Valid Dec 2020)
Verifies: 14 Governorates, Names, P-Codes, Topology, Projected Equal-Area (EPSG:6933) & UTM 37N (EPSG:32637)
"""

import geopandas as gpd
from shapely.ops import unary_union
import hashlib
import json
import os
import datetime

ZIP_PATH = "data/raw/boundaries/syr_admin_boundaries.shp.zip"
OUT_GPKG = "data/processed/boundaries/syria_adm.gpkg"
MANIFEST_PATH = "data/processed/boundaries/boundary_manifest.json"


def build_governorate_manifest_rows(gdf1_native, gdf1_eq):
    """Build deterministic ADM1 metadata with projected areas joined by P-code."""
    required = {"adm1_pcode", "adm1_name", "adm1_name1", "area_sqkm"}
    if not required.issubset(gdf1_native.columns) or not {
        "adm1_pcode",
        "geometry",
    }.issubset(gdf1_eq.columns):
        raise ValueError("Boundary layers are missing required ADM1 fields.")
    if gdf1_eq["adm1_pcode"].duplicated().any():
        raise ValueError("Projected ADM1 layer contains duplicate P-codes.")
    area_by_code = {
        row["adm1_pcode"]: row.geometry.area / 1e6 for _, row in gdf1_eq.iterrows()
    }
    if set(area_by_code) != set(gdf1_native["adm1_pcode"]):
        raise ValueError("Native and projected ADM1 P-code sets do not match.")
    rows = []
    for _, row in gdf1_native.sort_values("adm1_pcode").iterrows():
        code = row["adm1_pcode"]
        rows.append(
            {
                "adm1_pcode": code,
                "name_en": row["adm1_name"],
                "name_ar": row["adm1_name1"],
                "official_area_sqkm": float(row["area_sqkm"]),
                "equal_area_epsg6933_sqkm": round(area_by_code[code], 2),
            }
        )
    return rows


def validate_boundaries():
    existing_outputs = [
        path for path in (OUT_GPKG, MANIFEST_PATH) if os.path.exists(path)
    ]
    if existing_outputs:
        raise FileExistsError(
            "Refusing to overwrite existing boundary evidence: "
            + ", ".join(existing_outputs)
        )

    print("=== STARTING ADMINISTRATIVE BOUNDARY AUDIT ===")

    # 1. Archive Hash
    with open(ZIP_PATH, "rb") as f:
        sha256_hash = hashlib.sha256(f.read()).hexdigest()
    print(f"Original Archive: {ZIP_PATH}")
    print(f"Archive SHA-256: {sha256_hash}")
    print(f"Archive Size: {os.path.getsize(ZIP_PATH)} bytes")

    # 2. Ingest original shapefile layers
    gdf0_native = gpd.read_file("data/raw/boundaries/unzipped/syr_admin0.shp")
    gdf1_native = gpd.read_file("data/raw/boundaries/unzipped/syr_admin1.shp")

    print(f"\nNative CRS: {gdf1_native.crs}")
    print(f"ADM0 Feature Count: {len(gdf0_native)}")
    print(f"ADM1 Feature Count: {len(gdf1_native)} (Expected: 14)")

    assert len(gdf1_native) == 14, f"Expected 14 governorates, found {len(gdf1_native)}"
    assert gdf1_native.is_valid.all(), "One or more ADM1 geometries are invalid!"
    assert gdf0_native.is_valid.all(), "ADM0 geometry is invalid!"

    # 3. Projected Topology Audit in Equal-Area CRS (EPSG:6933)
    print(
        "\nExecuting Metric Topology Audit in Projected Equal-Area CRS (EPSG:6933)..."
    )
    gdf1_eq = gdf1_native.to_crs("EPSG:6933")
    gdf0_eq = gdf0_native.to_crs("EPSG:6933")

    # Pairwise overlap test
    overlaps = []
    n = len(gdf1_eq)
    for i in range(n):
        for j in range(i + 1, n):
            geom_i = gdf1_eq.geometry.iloc[i]
            geom_j = gdf1_eq.geometry.iloc[j]
            if geom_i.intersects(geom_j):
                inter = geom_i.intersection(geom_j)
                # Overlap greater than 1 square meter is flagged
                if inter.area > 1.0:
                    p1 = gdf1_eq.iloc[i]["adm1_pcode"]
                    p2 = gdf1_eq.iloc[j]["adm1_pcode"]
                    overlaps.append((p1, p2, inter.area))

    print(f"Pairwise polygon overlaps (> 1 m^2): {len(overlaps)}")
    assert len(overlaps) == 0, f"Detected {len(overlaps)} polygon overlaps!"

    # Gap test in equal area
    union_adm1_eq = unary_union(gdf1_eq.geometry)
    geom_adm0_eq = gdf0_eq.geometry.iloc[0]
    sym_diff_eq = union_adm1_eq.symmetric_difference(geom_adm0_eq)
    diff_area_m2 = sym_diff_eq.area
    print(
        f"Symmetric difference area (ADM0 vs. Dissolved ADM1) in EPSG:6933: {diff_area_m2:.2f} m^2"
    )
    assert diff_area_m2 < 1.0, f"Boundary gap detected: {diff_area_m2} m^2 mismatch!"

    # Secondary check in UTM Zone 37N (EPSG:32637)
    print("Executing Secondary Verification in UTM Zone 37N (EPSG:32637)...")
    gdf1_utm = gdf1_native.to_crs("EPSG:32637")
    gdf0_utm = gdf0_native.to_crs("EPSG:32637")
    sym_diff_utm = unary_union(gdf1_utm.geometry).symmetric_difference(
        gdf0_utm.geometry.iloc[0]
    )
    print(f"Symmetric difference area in EPSG:32637: {sym_diff_utm.area:.2f} m^2")

    # 4. Save standardized GeoPackage (native EPSG:4326 preserved, no resampling)
    os.makedirs(os.path.dirname(OUT_GPKG), exist_ok=True)
    gdf0_native.to_file(OUT_GPKG, layer="adm0_national", driver="GPKG")
    gdf1_native.to_file(OUT_GPKG, layer="adm1_governorates", driver="GPKG")
    print(f"\nSaved standardized GeoPackage to {OUT_GPKG}")

    # 5. Export metadata manifest
    manifest = {
        "dataset_title": "Syrian Arab Republic - Subnational Administrative Boundaries (COD-AB)",
        "source": "UN OCHA Syria / Humanitarian Data Exchange (HDX)",
        "version": "Version 02 (Updated April 2024, Valid Dec 2020)",
        "url": "https://data.humdata.org/dataset/cod-ab-syr",
        "license": "Creative Commons Attribution for Intergovernmental Organisations (CC BY-IGO)",
        "native_crs": "EPSG:4326",
        "archive_sha256": sha256_hash,
        "archive_size_bytes": os.path.getsize(ZIP_PATH),
        "audit_timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "audit_results": {
            "governorate_count": len(gdf1_native),
            "adm0_valid": bool(gdf0_native.is_valid.all()),
            "adm1_valid": bool(gdf1_native.is_valid.all()),
            "overlaps_count_gt_1m2": len(overlaps),
            "symmetric_diff_area_epsg6933_m2": round(diff_area_m2, 4),
            "symmetric_diff_area_epsg32637_m2": round(sym_diff_utm.area, 4),
        },
        "governorates": build_governorate_manifest_rows(gdf1_native, gdf1_eq),
    }

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"Saved audit manifest to {MANIFEST_PATH}")


if __name__ == "__main__":
    validate_boundaries()
