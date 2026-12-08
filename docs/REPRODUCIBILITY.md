# Reproducibility & Pipeline Execution SOP (Phase 2 Revision)
## Syrian Nighttime Lights Monitoring — Phase 2 Controlled Pilot

> **Historical planning SOP — not the current execution guide.** Some script names and output paths below belong to the original Phase 2 plan and are not present or authoritative for the current bounded archive. Use `docs/release_candidate_2026_11/REPRODUCIBILITY.md` for the current audit and verification workflow. Do not treat this document as proof that the 2012–present acquisition or production pipeline is complete.

This standard operating procedure (SOP) documents the verification and execution steps for the Phase 2 boundary validation, NASA catalog audit, granule acquisition, and pilot indicator processing.

---

> **Historical document — not an executable guide for the current release.** The prerequisite list and Phase 2 steps below describe an earlier pilot. Some referenced scripts, paths, and acquisition gates are obsolete or superseded. For current verification, use `docs/release_candidate_2026_11/REPRODUCIBILITY.md`; do not run the legacy acquisition/processing commands as a current workflow.

## 1. Prerequisites & Environment Setup

- **Python Version**: Python 3.10+ (tested on Python 3.13.2 64-bit on Windows).
- **Core Dependencies**:
  ```bash
  pip install requests geopandas shapely rasterio pandas numpy pyarrow
  ```

---

## 2. Step-by-Step Pipeline Verification & Execution

### Step 1: Validate & Standardize Syrian Administrative Boundaries
Download the official UN OCHA COD-AB Syria boundary dataset from HDX, verify geometry validity in native, equal-area (`EPSG:6933`), and UTM 37N (`EPSG:32637`) projections:

```bash
python scripts/validate_boundaries.py
```
- **Verified Outputs**:
  - `data/raw/boundaries/syr_admin_boundaries.shp.zip` (Archive SHA-256: `adc38bee9b8865f56c99b10069590430bd25c64d6518a6d577e8e5d490054e7f`)
  - `data/processed/boundaries/syria_adm.gpkg` (Standardized layers: `adm0_national`, `adm1_governorates`)
  - `data/processed/boundaries/boundary_manifest.json` (Integrity metadata manifest)

---

### Step 2: Query the Official NASA CMR Catalog for 2023 Granules
Harvest the official granule names, download URLs, and file sizes for the 2023 pilot from NASA LAADS DAAC:

```bash
python scripts/query_nasa_catalog.py
```
- **Verified Outputs**:
  - `data/processed/acquisition_inventory_2023.json`
  - `data/processed/acquisition_inventory_2023.csv`
  - Confirms catalog availability of all 24 required granules (12 months × 2 tiles: `h21v05` & `h22v05`).

---

### Step 3: Define Mountain Snow Validation Test Zones
Generate the bounding test polygons across Syria's major mountain ranges:

```bash
python scripts/mountain_snow_validation.py
```
- **Verified Output**:
  - `data/processed/boundaries/mountain_test_zones.geojson` (Mount Hermon, Anti-Lebanon, Coastal Range, Jabal al-Druze)

---

### Step 4: Historical 2023 Pilot Acquisition Procedure — Superseded
> [!IMPORTANT]
> **Historical notice only:** the old user-authorization statement below does not describe the current acquisition state. Consult `docs/release_candidate_2026_11/REPRODUCIBILITY.md` and the authoritative closure report before any execution.

Historical example retained for context only (do not execute as the current workflow):
```bash
python scripts/download_pilot_granules.py --token <AUTHORIZED_TOKEN>
```
- **Integrity Safeguards in Script**:
  - HTTP Range header (`Range: bytes=N-`) allows interrupted downloads to resume without restarting.
  - Granules are written to `.part` files during download and renamed to `.h5` only after binary HDF5 signature and SHA-256 validation.
  - Original files are preserved and never overwritten.

---

### Step 5: Execute Pilot Processing Pipeline (Post-Acquisition)
Once raw granules are in `data/raw/rasters/`, execute the mosaic, QA masking, and zonal indicator engine:

```bash
python scripts/process_pilot_pipeline.py
```
- **Outputs (Generated upon granule acquisition)**:
  - `data/processed/rasters/syr_ntl_vnp46a3_YYYYMM_pilot.tif` (Clipped multi-band Cloud-Optimized GeoTIFFs)
  - `data/processed/indicators/monthly_governorate_indicators_2023.csv` (Tabular candidate indicators)
  - `data/processed/indicators/monthly_governorate_indicators_2023.parquet` (Binary columnar data mart)
  - `data/processed/indicators/qa_summary_2023.csv` (Pixel classification and coverage audit)

---

## 3. Strict Compliance Checks

- **Zero Synthetic Imputation**: Missing or low-coverage months remain `NULL`.
- **Quality Exclusion**: Primary observed radiance candidate statistics strictly exclude Gap-Filled (`QA=2`) pixels.
- **Traceability**: All output files carry direct linkages to original NASA granule identifiers and UN OCHA P-codes.
- **No Resampling**: Horizontal tile concatenation (`np.hstack`) preserves native 15 arc-second pixel values without resampling.


## Boundary manifest projected-area join repair ? 5 December 2026

Corrected a positional join defect in the boundary manifest generator: projected EPSG:6933 areas are now matched to native governorates by `adm1_pcode`, with duplicate and unequal code sets rejected. All 14 governorates were recomputed from the unchanged GeoPackage and reconcile with zero mismatches. The GeoPackage SQLite integrity check is `ok` and its SHA-256 is unchanged. Three regression tests, Ruff, formatting and compilation checks passed. This is a metadata correction, not a geometry or raster-output change; raw HDF5 and production outputs were preserved. Scientific release gates remain unchanged and release status remains PARTIALLY_COMPLETE. Evidence: `data/readiness/project_closure_2026_11/boundary_manifest_area_join_repair_2026_12_05.md` and `.json`.


### NOAA-20 OPeNDAP spatial subset audit (5 December 2026)

Reproduce the read-only authenticated subset pilot with `python scripts/audit_noaa20_opendap_spatial_subset_pilot.py`. The script reads `EARTHDATA_TOKEN` from the project `.env` without printing or persisting it, checks the CMR Syria tile/month inventory, and retrieves six small 50?50 patches only. It refuses to overwrite an existing evidence directory. It does not download full granules, accept terms, or modify production data. Evidence and exact source granule IDs are retained under `data/readiness/project_closure_2026_11/noaa20_opendap_spatial_subset_pilot_2026_12_05/`.


## Full Syria-footprint NOAA-20/SNPP subset comparison ? 5 December 2026

NOAA-20 VJ146A3 full Syria-footprint monthly subset comparison (January 2023-May 2025): 58/58 tile-month subsets (h21v05+h22v05), 66,816,000 pixel-month cells, 66,786,526 valid paired radiance pixels. Pixel-weighted pooled Pearson r=0.890178, systematic-sample Spearman r=0.760098 (n=1,170,417), bias NOAA-20 minus SNPP=-0.137568 and MAE=0.243711. On pixels with QA=0 on both platforms: n=66,542,007, Pearson r=0.894632, bias=-0.136794, MAE=0.242376. QA flags disagree on 183,652 cells (0.2749%); Land/Water classes disagree on 497,012 cells (0.7439%). Radiance bias persists where Land/Water classes agree (bias=-0.137108) and where both QA flags are 0 (bias=-0.136794). Coastal class 5 remains separate (n=600,615; bias=-0.546151; MAE=0.939614). Monthly bias is not constant: June 2024 is slightly positive (+0.016235), while November 2023 is -0.450453. This is a full-footprint consistency audit, not independent validation; no correction, mask change, or production output was applied.

Evidence is retained in `data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/`. The 58 compressed regional subsets occupy about 59 MB. QA0 and all-valid results are kept separate; QA and Land/Water class disagreements are explicitly quantified. NOAA-20 versus SNPP remains a cross-platform consistency audit, not independent validation. No correction, mask change, or production output was applied.
