# Project Implementation Roadmap (Phase 1.2 Revision)
## Syrian Nighttime Lights Monitoring System

> **Historical initial plan — superseded for current status.** This roadmap contains planned phases and targets that were not all implemented. Use `docs/release_candidate_2026_11/PROJECT_ROADMAP.md` and `data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_07.md` for the published current status. The machine-readable `closure_status.json` and full artifact manifest are retained only in the private local evidence copy and are not part of this public repository. The local archive is 29 months (January 2023—May 2025), not a complete 2012—present series.

This document outlines the phased development roadmap, milestone gates, technical deliverables, and risk mitigation strategy for building the Syrian Nighttime Lights Monitoring System.

---

## 1. Implementation Phasing Overview

```
2026 Q4                      2026 Q4 / 2027 Q1             2027 Q1                       2027 Q2
+------------------------+   +------------------------+   +------------------------+   +------------------------+
| Phase 1 & 1.1 & 1.2    |-->| Phase 2: Pilot Pipeline|-->| Phase 3: Archive ETL   |-->| Phase 4: Indicators   |
| - Feasibility Audit    |   | - Boundary Validation  |   | - 2012-Present Ingest  |   | - Approved Indicators  |
| - Scientific Review    |   | - 2-Tile Mosaic Pilot  |   | - Batch COG Generation |   | - VNF Flaring Masking  |
| - QA & Gap-Fill Policy |   | - QA Flag Verification |   | - Checksum & Metadata  |   | - Dual-Track Marts     |
| - Platform & Flux Fix  |   | - Mountain Snow Test   |   | - Granule Verification |   | - Parquet Data Mart    |
| - Coverage Sensitivity |   | - VNF Flare Bloom Test |   +------------------------+   +-----------+------------+
+------------------------+   | - Coverage Sensitivity |                                            |
                             | - SNPP vs NOAA20 Test  |                                            v
                             +------------------------+                                +------------------------+
                                                                                       | Phase 5: Power BI/QGIS |
                                                                                       | - Dashboard Model      |
                                                                                       | - QGIS Layer Styles    |
                                                                                       | - Automated Monthly Run|
                                                                                       +------------------------+
```

---

## 2. Phase Breakdown & Deliverables

### Phase 1: Data Feasibility & Source Audit (COMPLETED)
- Baseline investigation into satellite datasets, administrative boundaries, quality control mechanisms, and architectural sizing.

### Phase 1.1: Scientific Feasibility Review & Corrections (COMPLETED)
- Corrections to lunar BRDF modeling, snow layer disaggregation, spatial grid definitions (10° × 10° lat/lon), verified baseline start (April 2012), and boundary provenance.

### Phase 1.2: Final Technical Clarifications Before Pilot Approval (COMPLETED)
- **Clarifications & Upgrades Implemented**:
  1. **Gap-Filled Governance**: Defined QA semantics (`0 = Good`, `1 = Poor`, `2 = Gap Filled`, `255 = Fill`). Enforced strict exclusion of gap-filled pixels (QA=2) from primary observed-radiance statistics. Established the diagnostic **Gap-Filled Fraction ($\text{GFP}$)** indicator.
  2. **Platform Consistency**: Established Suomi-NPP (`VNP46A3`) as the sole continuous baseline (2012–present). NOAA-20 (`VJ146A3`) maintained as an independent series. Framed the 50-minute pass offset (~1:30 AM vs ~2:20 AM) as a potential comparability issue (curfew/load-shedding) to be evaluated via regression. Zero silent blending.
  3. **Physical Validity of Radiance Integrals**: Clarified that non-Lambertian urban lighting invalidates reporting in "Watts" without angular profile data. Approved **Directional Radiant Intensity / Radiance-Area Integral ($I_{\text{sum}}$ in $\mu\text{W}\cdot\text{sr}^{-1}$)** and **Area-Weighted Mean Radiance** for production. Classified **Total Hemispheric Radiant Flux in Watts** as experimental.
  4. **Configurable Coverage Tiers**: Replaced the rigid 90% threshold with a parameterized model (default 70% pilot baseline) with sensitivity testing across 60%, 70%, 80%, 85%, and 90% tiers.
  5. **Master Indicator Decision Table**: Published definitive status (Production Approved vs. Experimental vs. Excluded) for all metrics.

---

### Phase 2: Pilot Pipeline & Boundary Harmonization (NEXT PHASE — PENDING USER APPROVAL)
- **Objective**: Validate end-to-end processing on a 12-month pilot sample (e.g., calendar year 2023 or 2024) and resolve key empirical questions.
- **Specific Tasks**:
  1. Ingest UN OCHA Syria ADM0 and ADM1 vector boundaries (`syr_admbnda_adm1_uncs_unocha`, Version 02) into `data/boundaries/syria_adm.gpkg`.
  2. Execute automated NASA CMR API metadata search query across all months (2012–present) to catalog exact available granule names and production dates for `h21v05` and `h22v05`.
  3. Download sample pairs of tiles `h21v05` and `h22v05` for a 12-month pilot period via NASA Earthdata token authentication.
  4. Build mosaic and clip pipeline in Python (`rasterio`, `rioxarray`, `geopandas`) to produce clipped Cloud-Optimized GeoTIFFs (COGs).
  5. **Verify QA Bitmask Filtering**: Test exact exclusion of gap-filled (QA=2) pixels and quantify geographic coverage impact across winter vs. summer months.
  6. **Execute Mountain Snow Validation Test**: Extract radiances across Mount Hermon, Anti-Lebanon, Syrian Coastal Range, and Jabal al-Druze; correlate with MODIS/VIIRS daily snow products (`VNP10A1`) to quantify residual snow contamination.
  7. **Execute Empirical Flaring Bloom Calibration**: Extract radial radiance falloff profiles around confirmed VIIRS Nightfire (VNF) gas flare locations in Deir-ez-Zor and Al-Hasakeh to calibrate the physical flare exclusion radius.
  8. **Execute Coverage Threshold Sensitivity Test**: Evaluate governorate data retention across 60%, 70%, 80%, 85%, and 90% tiers.
  9. **Preliminary Platform Cross-Calibration Test**: Compare Suomi-NPP (`VNP46A3`) vs. NOAA-20 (`VJ146A3`) radiances across the pilot period to evaluate 1:30 AM vs. 2:20 AM overpass comparability.
  10. Compute production indicators across all 14 governorates and inspect in QGIS.
- **Key Deliverables**:
  - `scripts/verify_cmr_granules.py`
  - `scripts/process_pilot.py`
  - `docs/PILOT_INSPECTION_REPORT.md` (including Mountain Snow, Flare Bloom, Platform Comparison, and Coverage Sensitivity findings).
  - Sample GeoTIFF outputs in `data/processed/pilot/`.

---

### Phase 3: Full Historical Archive Acquisition & Processing (2012–Present)
- **Objective**: Ingest and process verified historical monthly granules (April 2012 to present, ~175 months).
- **Tasks**:
  1. Automated batch ingestion with retry logic, rate limiting, and SHA-256 checksums.
  2. Batch process into standardized Cloud-Optimized GeoTIFFs (COGs) clipped to Syria national boundary.
  3. Generate unified processing manifest tracking observation counts, valid pixel percentages, and storage metrics.
- **Key Deliverables**:
  - Processed historical raster repository (~4.5 GB COGs).
  - Automated catalog database (`catalog.duckdb` / `catalog.json`).

---

### Phase 4: Monthly Indicator Calculation & Dual-Track Tabular Data Marts
- **Objective**: Calculate the approved production indicators across all 14 governorates, applying empirical VNF flaring separation.
- **Tasks**:
  1. Vectorized zonal statistics engine computing Mean, Median, Area-Weighted Radiance, Directional Radiant Intensity ($I_{\text{sum}}$), $\text{PIP}$, $\text{VOP}$, and $\text{GFP}$.
  2. Apply empirical VNF flare mask for Deir-ez-Zor and Al-Hasakeh to generate dual-track reporting:
     - **Track A**: Territory-Wide Indicators.
     - **Track B**: Settlement-Focused Indicators (using UN OCHA Populated Places / GHSL).
  3. Compute temporal change metrics: $\Delta\text{MoM}$, $\%\text{MoM}$, $\Delta\text{YoY}$, $\%\text{YoY}$, and climatological $Z$-Scores.
  4. Export partitioned Parquet data marts and consumable CSV files.
- **Key Deliverables**:
  - `data/indicators/governorate_monthly_indicators_territory.parquet`
  - `data/indicators/governorate_monthly_indicators_settlement.parquet`
  - Standardized CSV exports.

---

### Phase 5: Power BI Reporting & QGIS Visualization
- **Objective**: Build production-ready dashboards and spatial inspection templates.
- **Tasks**:
  1. Design Power BI dimensional model (Fact: `Monthly_Governorate_Indicators`, Dimensions: `Dim_Governorate`, `Dim_Date`).
  2. Build interactive dashboard views:
     - National Executive Overview (Longitudinal trends).
     - Governorate Comparative Matrix.
     - Crisis / Anomaly Detector ($Z$-Scores).
     - Data Reliability Monitor ($\text{VOP}$ and $\text{GFP}$ coverage).
  3. Build QGIS `.qgs` project file with pre-configured color ramps, masking layers, and boundary styling.
  4. Establish monthly update SOP.
- **Key Deliverables**:
  - `dashboards/Syria_NTL_Monitoring.pbix`
  - `qgis/Syria_NTL_Inspection.qgs`
  - `docs/USER_GUIDE.md` and Monthly Ingest SOP.

---

## 3. Master Indicator Decision Summary

- **Approved for Pilot Production**: Mean Observed Radiance, Median Observed Radiance, Area-Weighted Mean Radiance, Directional Radiant Intensity ($I_{\text{sum}}$ in $\mu\text{W}\cdot\text{sr}^{-1}$), Percentage of Illuminated Pixels ($\text{PIP}$), Valid Observation Coverage ($\text{VOP}$), Gap-Filled Fraction ($\text{GFP}$), Month-over-Month Change ($\Delta\text{MoM}$), Year-over-Year Change ($\Delta\text{YoY}$), and Climatological $Z$-Scores.
- **Experimental (Excluded from Production)**: Total Hemispheric Radiant Flux in Watts ($\Phi$).
- **Excluded Permanently**: Unweighted Pixel Sum ($\sum R_i$).


## Boundary manifest projected-area join repair ? 5 December 2026

Corrected a positional join defect in the boundary manifest generator: projected EPSG:6933 areas are now matched to native governorates by `adm1_pcode`, with duplicate and unequal code sets rejected. All 14 governorates were recomputed from the unchanged GeoPackage and reconcile with zero mismatches. The GeoPackage SQLite integrity check is `ok` and its SHA-256 is unchanged. Three regression tests, Ruff, formatting and compilation checks passed. This is a metadata correction, not a geometry or raster-output change; raw HDF5 and production outputs were preserved. Scientific release gates remain unchanged and release status remains PARTIALLY_COMPLETE. Evidence: `data/readiness/project_closure_2026_11/boundary_manifest_area_join_repair_2026_12_05.md` and `.json`.


## NOAA-20 spatial-subset pilot ? 5 December 2026

LAADS OPeNDAP authentication was verified with constrained data responses. The correct Syria tile pair is h21v05/h22v05, not the earlier h20v05/h21v05 inventory. A small six-city January 2023 pixel-paired comparison (15,000 cells) shows high correlations but systematic lower NOAA-20 medians; it is exploratory and does not close platform comparability. No full granules or production outputs were modified. See `data/readiness/project_closure_2026_11/noaa20_opendap_spatial_subset_pilot_2026_12_05/`. MERRA-2 GES DISC access remains blocked by EULA acceptance.


## Full Syria-footprint NOAA-20/SNPP subset comparison ? 5 December 2026

NOAA-20 VJ146A3 full Syria-footprint monthly subset comparison (January 2023-May 2025): 58/58 tile-month subsets (h21v05+h22v05), 66,816,000 pixel-month cells, 66,786,526 valid paired radiance pixels. Pixel-weighted pooled Pearson r=0.890178, systematic-sample Spearman r=0.760098 (n=1,170,417), bias NOAA-20 minus SNPP=-0.137568 and MAE=0.243711. On pixels with QA=0 on both platforms: n=66,542,007, Pearson r=0.894632, bias=-0.136794, MAE=0.242376. QA flags disagree on 183,652 cells (0.2749%); Land/Water classes disagree on 497,012 cells (0.7439%). Radiance bias persists where Land/Water classes agree (bias=-0.137108) and where both QA flags are 0 (bias=-0.136794). Coastal class 5 remains separate (n=600,615; bias=-0.546151; MAE=0.939614). Monthly bias is not constant: June 2024 is slightly positive (+0.016235), while November 2023 is -0.450453. This is a full-footprint consistency audit, not independent validation; no correction, mask change, or production output was applied.

Evidence is retained in `data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/`. The 58 compressed regional subsets occupy about 59 MB. QA0 and all-valid results are kept separate; QA and Land/Water class disagreements are explicitly quantified. NOAA-20 versus SNPP remains a cross-platform consistency audit, not independent validation. No correction, mask change, or production output was applied.
