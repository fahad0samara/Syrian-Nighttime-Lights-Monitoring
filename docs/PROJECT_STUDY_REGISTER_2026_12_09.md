> **Public repository scope:** this GitHub repository publishes source code and documentation only. The local `data/` and `outputs/` trees, raw NASA granules, generated tables, private evidence inventories and the local closure manifest are intentionally excluded by `.gitignore`. Paths to those artifacts in the reports identify the local evidence store; they are not files distributed in a public clone. No credentials or access tokens are included.
# Project study register and full local evidence index

**Audit date:** 9 December 2026
**Project status:** PARTIALLY_COMPLETE (unchanged)
**Local scope:** inventory v13 snapshot: 12,902 files / 25.77 GB; 3,245 raster-format files across data, outputs, scratch, docs, scripts and tests; .git and transient Python/test caches excluded. One pre-existing .part remains in legacy data/raw/rasters (present in v10, outside the October study); the October study contains 238 raw files / 8.91 GB and has zero partial downloads.
**Raster-format inventory:** 3,245 files across the full scanned roots.
**Study evidence directories:** 99 directories with 5,826 files / 14.35 GB (directory totals overlap nested roots and must not be added to project-wide totals).

## 1. Scope clarification
The 29-month January 2023-May 2025 VIIRS monthly archive is one research stream, not the entire project. The local project also contains separate daily VIIRS A1/A2 studies, platform-comparison pilots, snow and aerosol validation, LUT/source-provenance work, EarthCARE profile pilots, GHSL/OSM spatial context, acquisition experiments and publication visuals. These studies have different temporal coverage and must not be merged into a single continuous time series without a documented harmonization design.

## 2. Verified study streams

| Study stream | Local evidence / coverage | Current disposition |
|---|---|---|
| Historical monthly Black Marble | Jan 2023?May 2025; 29 months; 58 VNP46A3 source HDF5 granules; paired NOAA-20 Syria polygon subsets and 14-governorate outputs | Historical monthly research release candidate; some national indicators have only 17 or 12 months and must retain explicit coverage labels. |
| October 2026 monthly VIIRS | 4 monthly A3 HDF5 files (VNP46A3 + VJ146A3, two tiles) | Integrity passed; monthly comparison is diagnostic only, not a long-term product. |
| October 2026 daily A2 | 32 files across 1-8 Oct (two platforms ? two tiles ? eight dates) | Acquired and HDF5-validated; daily comparison/outlier outputs exist; no correction factor. |
| October 2026 upstream daily A1 (1-8 Oct) | 32/32 granules; 1,446,530,744 bytes; SHA-256 recorded; HDF5 open checks passed | Complete. Strict paired screen: 8,929,834 observations across 16 date/tile pairs; weighted NOAA-20 minus SNPP mean ?0.299467, MAE 1.246500, RMSE 4.829397 nW/(cm? sr). This is an 8-day upstream comparison, not a causal calibration diagnosis. |
| October 2026 upstream daily A1 (17-20 Oct) | 16/16 granules; 142,713 strict matched Syria pixels | Complete; date-dependent residual sign and source-time mismatch; spatial block uncertainty does not support a stable pooled correction. |
| October 2026 L1B DNB source swaths | 39 locally acquired L1B files passed integrity checks; exact-name A1 pointer coverage is partial across 12 dates (17/49 VJ102DNB and 22/58 VNP02DNB references locally present) | Integrity of acquired files complete; upstream pointer coverage remains partial. The 17-20 October A1-to-L1B source-grid diagnostic is complete for 2,603,262 unique Syria grid cells; a small but material outlier tail remains under investigation. |
| Snow / cryosphere | 2,646 MOD10A1F daily files, 29 MOD10CM monthly files, 120 NOAA IMS gzip files; Sentinel-2, GHCN-D/ISD and SYNOP cross-checks | File integrity passed for tested MOD10A1F/MCD19A2/IMS inputs; spatial associations are descriptive, not causal snow correction. |
| Aerosol / dust | MCD19A2 C6.1, AERONET SDA Level 2.0, MERRA-2 event/hourly subsets, MAIAC/AOD and dust-model screens | AERONET corrected interim output verified; regional/context evidence only; no Syrian ground truth or proven VIIRS dust causality. |
| EarthCARE atmospheric profiles | ATLID/ATL_AER pilots and profile/pixel collocation evidence | Exploratory profile matchup; algorithmic dust classifications and time offsets prevent causal validation. |
| Ancillary spatial context | 10 GHSL built-up TIFF tiles (2 intersect Syria); OSM GeoPackage with 20 layers | GHSL files open; use only the verified syria.gpkg; failed HTML response and zero-byte placeholder are not feature data. |
| Processing provenance | PGE/LUT/Issue 871, source-granule crosswalks, daily/monthly platform metadata | Upstream SDR input crosswalks are reconciled for selected samples; exact monthly PGE556 suffix remains unconfirmed. |

### A1-to-L1B source-grid diagnostic (17-20 October 2026)
- 16 A1 granules, 31 A1-to-swath uses and all 17 selected full-resolution geolocation swaths matched to the local L1B source family.
- 2,625,283 raw source pixels were mapped to 2,603,262 unique A1 grid cells inside the exact Syria ADM0 polygon, using the HDFEOS 15-arc-second upper/left grid-edge coordinates and the corresponding cell-centre offset.
- Among the selected L1B QA0 matches, 99.484% differ by no more than 0.0001 nW/(cm^2 sr), and 99.983% by no more than 1.0. The p99.9 absolute error is 0.411 and the maximum is 303.745; the bright-radiance tail requires separate investigation.
- This is within-platform source-radiance lineage evidence for four days only. It does not establish NOAA-20/Suomi-NPP calibration equivalence or justify a correction factor.

### Geometry-fingerprinted source-pixel reconstruction of the V7 residual tail

The 452 A1 cells whose V7 nearest-centre residual exceeded 1 nW/(cm^2 sr) were re-examined using eight A1/L1B geometry fields: Sensor_Zenith, Sensor_Azimuth, Solar_Zenith, Solar_Azimuth, Lunar_Zenith, Lunar_Azimuth, Moon_Phase_Angle and Moon_Illumination_Fraction. Matching those fields to the exact L1B source swath named by the A1 DNB pointer produced one unique source-pixel match for all 452 cells (452/452; no ambiguous or unmatched cases) within the original 3x3-cell / 1,000 m search window.

A subsequent full-swath specificity audit tested the same eight-field fingerprints against every eligible pixel in each of the 21 referenced L1B/GEO source-swath groups, without the 3x3-cell or 1,000 m spatial restriction. Eligible pixels required finite in-range geolocation, GEO quality flag 0, L1B DNB QA 0, and non-fill values in all eight geometry fields; each group contained approximately 13.0-13.13 million eligible pixels. At the native packed-value tolerance of 0.5 raw units, all 452 targets had exactly one full-swath match, and that match was the same raw GEO row/column selected by the original local search (452/452). This establishes empirical full-swath uniqueness at native stored precision for these source swaths; it does not prove the internal L2G selection rule.

The eight fields are not eight statistically independent observations. All are stored as int16 with scale_factor 0.01; 0.5 raw units therefore enforces exact equality of packed values. Relaxing the tolerance to 1 raw unit (0.01 degrees for angular fields and 0.01 percentage point for Moon_Illumination_Fraction) produced multiple full-swath candidates for 36/452 targets; at 2 raw units, 348/452 were multiple; at 5 raw units, 450/452 were multiple. In a fixed, evenly spaced 32-target leave-one-field-out sensitivity sample, omitting Sensor_Azimuth produced multiple candidates for 11/32 targets, while omitting any one of the other seven fields left all 32 unique. This indicates redundancy among the geometry fields and particular discriminating value in Sensor_Azimuth in that sample; it is not an exhaustive field-importance analysis. A same-day, same-platform alternate-swath negative control was then run on a complete set of all 452 residual-tail targets. Each target was compared against every available local GEO swath from the same UTC date and platform except its true source swath; each alternate GEO was paired to its L1B file by product/date/HHMM. This yielded 14 alternate swaths and 528 target-control comparisons, with approximately 13.0-13.13 million eligible QA0/non-fill pixels per swath. At exact equality of all eight native packed geometry values (zero raw-unit tolerance), there were 0 false matches in 528 comparisons. This is a useful falsification result for the fixed sample and local inventory, not a universal false-match probability; only alternate swaths available in the local Oct 17-20 inventory were tested.

The reproducible audit is `scripts/audit_a1_l1b_geometry_fingerprint_negative_controls_oct17_20.py`; its machine-readable result and per-input SHA-256 inventory are in `docs/release_candidate_2026_11/evidence/A1_L1B_GEOMETRY_NEGATIVE_CONTROL_OCT17_20.json`, with a readable summary beside it. Accordingly, describe the combined evidence as a native-precision, full-swath geometry fingerprint with strong empirical source-pixel lineage and a clean, bounded alternate-swath negative control, not as eight independent confirmations or proof of the L2G algorithm.


The geometry-identified L1B radiance agrees with A1 within 1e-4 nW/(cm^2 sr) for 449/452 cells. The remaining three identified L1B values are negative while the corresponding A1 values are zero; after applying a non-negative floor for this diagnostic comparison, all 452 agree within 1e-4, with a maximum absolute difference of 6.26e-6. The floor is consistent with the product's non-negative valid range, but the internal clipping operation is not explicitly documented in the available User Guide and remains an inference.

The geometry-identified source pixel differs from the V7 nearest-centre proxy in all 452 cells. Its geolocation centre falls in the same A1 cell for 205 cases and in an adjacent A1 cell for 247. It is farther from the A1 cell centre than the nearest-centre proxy in 402 cases and closer in 50; its sensor zenith is lower/equal/higher in 190/23/239 cases. This explains why a nearest-centre proxy can produce large residuals even when the geometry-identified source radiance agrees with A1. It does not reconstruct the full L2G selection ranking: the NPP_PTDN intermediate pointer was not available, and these results do not prove the exact cloud/quality/geometry decision logic. No radiance correction or production-data change is justified.

Prerequisites: the verified 17-20 October 2026 A1, full-resolution GEO and L1B granules under `data/raw/new_study_2026/`, the Syria ADM0 boundary at `data/raw/boundaries/unzipped/syr_admin0.shp`, and the upstream V7 collocation and selected-swath inventory JSONs named by the scripts. (1) Run `scripts/analyze_a1_l1b_neighbor_pixel_forensics_oct17_20_v1.py` to create `A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.json`; this is the direct input to the fingerprint step. (2) Run `scripts/analyze_a1_l1b_source_geometry_fingerprint_oct17_20_v1.py` to generate the 452-cell geometry-fingerprint JSON/CSV/Markdown. (3) Run `scripts/analyze_a1_l1b_selected_vs_nearest_center_oct17_20_v1.py` to compare identified source pixels with the V7 nearest-centre proxy. (4) Run `scripts/match_a1_l1b_geometry_for_case_control_sample_oct17_20_v1.py` only for the separate 452-case/452-control geometry-matched sample; it also consumes the fingerprint JSON from step 2. The public Git repository excludes the raw granules, boundary and generated evidence JSONs, so a public clone alone cannot execute this chain without separately obtaining those inputs. Evidence: `A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.json`, `A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.json` and `A1_L1B_SELECTED_VS_NEAREST_CENTER_OCT17_20_V1.json`.

## 3. October 2026 acquisition integrity
- New-study local directory: **238 files / 8.91 GB**.
- HDF5/NetCDF integrity register v12: **170/170 opened successfully**, SHA-256 computed for all; failures: 0.
- File-family breakdown: 4 monthly A3 + 32 daily A2 + 32 daily A1 (1-8 Oct) + 16 daily A1 (17-20 Oct) + 39 L1B DNB swaths + 17 full-resolution DNB geolocation swaths + 17 MOD-resolution geolocation swaths + 13 public MVCM CLDMSK comparison swaths = 170 HDF5/NetCDF files.
- L1B final free space: 1,763,274,752 bytes (1.642 GiB), above the unchanged 1,500,000,000-byte safety floor by 263,274,752 bytes. No threshold was lowered.
- Full-resolution geolocation acquisition: 17/17 selected VNP03DNB/VJ103DNB swaths downloaded, SHA-256 verified and opened as HDF5/NetCDF. The 17 swaths support the 17-20 October source-grid comparison; this is not merely a coarse OPeNDAP probe.

## 4. Specific data-quality dispositions
- **AERONET:** the corrected SDA 2.0 regional v2 interim CSV/site inventory/summary match expected SHA-256 and sizes. The acquisition-stage raw CSV is not the authoritative corrected analysis output. Sentinel/special negative AOD values were masked; corrected summary contains zero negative coarse-AOD counts after masking.
- **OSM:** data/raw/new_study_2026/osm_syria/extracted/syria.gpkg has a matching SHA-256, SQLite quick_check=ok, and 20 layers. syria_osm_context_ways.json is actually an HTML/XML error response and is excluded from feature analysis. The zero-byte syria-latest-free.gpkg placeholder is not usable. Both are preserved for provenance.
- **GHSL:** all 10 TIFFs open with Rasterio; 2 intersect Syria and 8 are outside the country. Do not treat all ten as Syrian coverage.
- **Snow:** 2,646/2,646 MOD10A1F HDF4 files, 234/234 MCD19A2 HDF4 files and 120/120 NOAA IMS gzip streams passed their respective structural/decompression checks.
- **Project inventory:** 3,151 earlier bounded raster count covered bounded data roots only; current 3,198 count includes readiness, outputs, scratch and other scanned project roots. They are different scopes, not a contradiction.

## 5. Open scientific and release limitations
- Platform-bias cause is not identified; no cross-platform correction factor is authorized by the evidence.
- Snow and dust associations remain descriptive; no causal correction is supported.
- Monthly PGE556 2.0.5-0 versus 2.0.5-1 build suffix is not exposed in the available per-granule metadata.
- The 2026 daily acquisitions are windowed studies, not a continuous daily October series and not a 20?30 year harmonized history.
- National harmonized tables with 17- or 12-month coverage must not be labelled as complete 29-month outputs.
- No ministry approval, operational-service readiness or external validation certification is established.

## 6. Full evidence-directory index
Each row lists a study/evidence directory, file count and bytes. README/summary marker is a filename heuristic only; No does not mean the underlying study lacks results or technical reports. Directory totals overlap nested folders and are not additive to the project total.

### Aerosol and dust validation

| Evidence directory | Files | Size (MB) | README/summary marker |
|---|---:|---:|---|
| data/raw/aeronet_sda20_all_points_eastern_med_2025_04_05 | 5 | 17.49 | No |
| data/raw/aeronet_sda20_eastern_med_2023_2025 | 5 | 2.41 | No |
| data/raw/aerosol | 473 | 2822.55 | No |
| data/readiness/project_closure_2026_11/aeronet_allpoints_maiac_overpass_collocation_2026_12_06 | 5 | 0.03 | No |
| data/readiness/project_closure_2026_11/aeronet_migal_maiac_collocation_2026_12_05 | 2 | 0.02 | No |
| data/readiness/project_closure_2026_11/aeronet_migal_match_window_sensitivity_2026_12_05 | 3 | 0.01 | No |
| data/readiness/project_closure_2026_11/aeronet_regional_sampledate_overlap_2026_12_06.failed_initial_attempt_20261206 | 2 | 0.01 | No |
| data/readiness/project_closure_2026_11/aeronet_regional_sampledate_overlap_2026_12_06.superseded_timestamp_assumption | 3 | 0.02 | No |
| data/readiness/project_closure_2026_11/aeronet_regional_sampledate_overlap_2026_12_06_v2 | 5 | 0.02 | No |
| data/readiness/project_closure_2026_11/aod_viirs_association_reanalysis_2026_12_06 | 3 | 0.02 | No |
| data/readiness/project_closure_2026_11/aod_viirs_crosscheck_field_coverage_2026_12_05 | 3 | 0.03 | No |
| data/readiness/project_closure_2026_11/dust_validation_evidence_disposition_2026_12_05_v2 | 2 | 0.01 | No |
| data/readiness/project_closure_2026_11/dust_validation_evidence_disposition_2026_12_05_v3 | 2 | 0.01 | No |
| data/readiness/project_closure_2026_11/mcd19a2_8day_sample_2023_2025 | 356 | 2.89 | No |
| data/readiness/project_closure_2026_11/mcd19a2_syria_116date_dust_event_concentration_20261207 | 6 | 0.01 | No |
| data/readiness/project_closure_2026_11/mcd19a2_syria_116date_dust_model_screen_2023_2025_20261207 | 352 | 2.51 | Yes |
| data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207 | 6 | 0.93 | Yes |
| data/readiness/project_closure_2026_11/merra2_hourly_aerosol_syria_pilot_2026_12_06 | 3 | 0.73 | Yes |
| data/readiness/project_closure_2026_11/noaa20_bias_dust_snow_monthly_screen_2026_12_06 | 5 | 0.03 | Yes |
| data/readiness/project_closure_2026_11/noaa20_snpp_spatial_dust_snow_residual_2026_12_06_adm1_complete | 8 | 0.13 | Yes |
| data/readiness/project_closure_2026_11/noaa20_snpp_spatial_dust_snow_residual_2026_12_06_adm1_complete_pre_input_hashes | 7 | 0.05 | Yes |
| data/readiness/project_closure_2026_11/noaa20_snpp_spatial_dust_snow_residual_2026_12_06_bbox_masked_incomplete_pilot | 7 | 0.04 | Yes |
| data/readiness/project_closure_2026_11/noaa20_snpp_spatial_dust_snow_residual_2026_12_06_bbox_only_min2_pilot | 7 | 0.05 | Yes |
| data/readiness/project_closure_2026_11/noaa20_snpp_spatial_dust_snow_residual_2026_12_06_pilot_unfiltered | 7 | 0.04 | Yes |

### Daily VIIRS collocation

| Evidence directory | Files | Size (MB) | README/summary marker |
|---|---:|---:|---|
| data/readiness/project_closure_2026_11/viirs_daily_collocation_20240811_20261206 | 17 | 326.13 | No |
| data/readiness/project_closure_2026_11/viirs_daily_collocation_20240820_20261206 | 16 | 261.24 | No |
| data/readiness/project_closure_2026_11/viirs_daily_collocation_20240923_20261206 | 16 | 320.11 | No |

### EarthCARE atmospheric profile pilots

| Evidence directory | Files | Size (MB) | README/summary marker |
|---|---:|---:|---|
| data/readiness/project_closure_2026_11/earthcare_atl_tc_syria_coverage_2026_12_06 | 4 | 0.83 | No |
| data/readiness/project_closure_2026_11/earthcare_atlid_syria_pilot_20240820_20261206 | 3 | 43.59 | No |
| data/readiness/project_closure_2026_11/earthcare_atlid_syria_pilot_20240923_20261206 | 3 | 43.21 | No |
| data/readiness/project_closure_2026_11/earthcare_atlid_syria_pilot_2026_12_06 | 17 | 192.65 | No |
| data/readiness/project_closure_2026_11/earthcare_viirs_night_pass_candidates_2026_12_06 | 3 | 0.02 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_profile_collocation_20240811_20261206 | 3 | 0.03 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_20261206 | 3 | 0.18 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_v2_20261206 | 3 | 0.18 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_v3_20261206 | 3 | 0.18 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_20261206 | 3 | 0.19 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_v2_20261206 | 3 | 0.19 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_v3_20261206 | 3 | 0.22 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240820_v4_20261206 | 3 | 0.22 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240923_20261206 | 3 | 0.23 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240923_v2_20261206 | 3 | 0.23 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240923_v3_20261206 | 3 | 0.23 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_three_pass_comparison_20261206 | 3 | 0.02 | Yes |
| data/readiness/project_closure_2026_11/earthcare_viirs_three_pass_comparison_v2_20261206 | 3 | 0.02 | Yes |

### October 2026 daily/upstream VIIRS study

| Evidence directory | Files | Size (MB) | README/summary marker |
|---|---:|---:|---|
| data/raw/new_study_2026 | 238 | 8912.42 | No |
| outputs/new_study_2026 | 473 | 55.48 | No |

### Platform comparison and processing provenance

| Evidence directory | Files | Size (MB) | README/summary marker |
|---|---:|---:|---|
| data/raw/noaa20_vj146a3 | 0 | 0.00 | No |
| data/raw/platform_comparison_2025_02 | 9 | 212.10 | No |
| data/readiness/project_closure_2026_11/black_marble_cross_platform_inventory_2026_12_05_v10 | 3 | 0.03 | No |
| data/readiness/project_closure_2026_11/black_marble_cross_platform_inventory_2026_12_05_v2 | 3 | 0.02 | No |
| data/readiness/project_closure_2026_11/black_marble_cross_platform_inventory_2026_12_05_v3 | 3 | 0.01 | No |
| data/readiness/project_closure_2026_11/black_marble_cross_platform_inventory_2026_12_05_v4 | 3 | 0.02 | No |
| data/readiness/project_closure_2026_11/black_marble_cross_platform_inventory_2026_12_05_v5 | 3 | 0.02 | No |
| data/readiness/project_closure_2026_11/black_marble_cross_platform_inventory_2026_12_05_v6 | 3 | 0.02 | No |
| data/readiness/project_closure_2026_11/black_marble_cross_platform_inventory_2026_12_05_v7 | 3 | 0.02 | No |
| data/readiness/project_closure_2026_11/black_marble_cross_platform_inventory_2026_12_05_v8 | 3 | 0.02 | No |
| data/readiness/project_closure_2026_11/black_marble_cross_platform_inventory_2026_12_05_v9 | 3 | 0.02 | No |
| data/readiness/project_closure_2026_11/exact_syria_platform_bias_decomposition_2026_12_07 | 7 | 0.02 | Yes |
| data/readiness/project_closure_2026_11/laads_v2_noaa20_noaa21_a2_inventory_2025_20261207_run01 | 31 | 4.14 | No |
| data/readiness/project_closure_2026_11/lut_window_cross_platform_monthly_reconciliation_2026_12_05 | 3 | 0.02 | No |
| data/readiness/project_closure_2026_11/lut_window_cross_platform_monthly_reconciliation_2026_12_05_v2 | 3 | 0.02 | No |
| data/readiness/project_closure_2026_11/lut_window_monthly_impact_2026_12_05 | 8 | 0.05 | No |
| data/readiness/project_closure_2026_11/lut_window_monthly_impact_2026_12_05_v2 | 9 | 0.12 | No |
| data/readiness/project_closure_2026_11/lut_window_monthly_impact_2026_12_05_v3 | 10 | 0.12 | No |
| data/readiness/project_closure_2026_11/noaa20_daily_input_chain_metadata_2026_12_06 | 38 | 0.50 | Yes |
| data/readiness/project_closure_2026_11/noaa20_opendap_global_metadata_provenance_2026_12_06 | 67 | 1.49 | Yes |
| data/readiness/project_closure_2026_11/noaa20_opendap_spatial_subset_pilot_2026_12_05 | 4 | 1.64 | No |
| data/readiness/project_closure_2026_11/noaa20_pixel_month_provenance_classification_2026_12_06 | 5 | 0.49 | Yes |
| data/readiness/project_closure_2026_11/noaa20_sdr_lut_full_inputpointer_crosswalk_2026_12_06 | 42 | 0.64 | Yes |
| data/readiness/project_closure_2026_11/noaa20_sdr_lut_source_crosswalk_2026_12_06 | 6 | 0.04 | Yes |
| data/readiness/project_closure_2026_11/noaa20_snpp_daily_pge554_crosswalk_2026_12_06 | 7 | 0.08 | Yes |
| data/readiness/project_closure_2026_11/noaa20_snpp_lut_event_directionality_reconciliation_2026_12_06 | 5 | 0.01 | Yes |
| data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05 | 140 | 70.00 | No |
| data/readiness/project_closure_2026_11/noaa20_syria_polygon_subsets_2023_01_2025_05_2026_12_05 | 65 | 51.79 | No |
| data/readiness/project_closure_2026_11/noaa20_vnp46a3_monthly_opendap_metadata_crosswalk_2026_12_07 | 61 | 1.58 | Yes |
| data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07 | 3 | 0.03 | Yes |
| data/readiness/project_closure_2026_11/platform_comparability_access_refresh_2026_12_05 | 3 | 0.01 | No |
| data/readiness/project_closure_2026_11/snpp_issue871_daily_lut_full_crosswalk_2026_12_07 | 308 | 3.85 | Yes |
| data/readiness/project_closure_2026_11/vnp46_lut_cmr_provenance_reconciliation_2026_12_05 | 3 | 0.04 | No |
| data/readiness/project_closure_2026_11/vnp46_lut_lineage_output_overwrite_guard_2026_12_06 | 3 | 0.00 | No |
| data/readiness/project_closure_2026_11/vnp46a3_lut_event_exposure_reconciliation_2026_12_05 | 4 | 0.04 | No |
| data/readiness/project_closure_2026_11/vnp46a3_lut_event_exposure_reconciliation_2026_12_05_v2 | 4 | 0.05 | No |
| data/readiness/project_closure_2026_11/vnp46a3_syria_calibration_exposure_2026_12_05 | 5 | 0.01 | No |

### Snow and cryosphere validation

| Evidence directory | Files | Size (MB) | README/summary marker |
|---|---:|---:|---|
| data/raw/snow | 2833 | 2774.06 | No |
| data/raw/viirs_snow_event_daily_2024_2025 | 33 | 584.47 | No |
| data/raw/viirs_snow_event_daily_2025_02_07_prevalid | 17 | 287.42 | No |
| data/readiness/project_closure_2026_11/ghcnd_syria_isd_original_synoptic_reconciliation_2026_12_05 | 4 | 0.02 | No |
| data/readiness/project_closure_2026_11/ghcnd_syria_snow_depth_followup_2026_12_05 | 4 | 0.02 | No |
| data/readiness/project_closure_2026_11/noaa20_snpp_ims_spatial_snow_residual_2026_12_06_adm1_complete | 10 | 0.12 | Yes |
| data/readiness/project_closure_2026_11/noaa_ims_mod10a1f_snow_crosscheck_2026_12_05 | 5 | 0.39 | No |
| data/readiness/project_closure_2026_11/sentinel2_ims_snow_cell_crosscheck_2026_12_06 | 6 | 0.17 | No |
| data/readiness/project_closure_2026_11/sentinel2_ims_snow_crosscheck_20250207_20261206 | 4 | 0.03 | Yes |
| data/readiness/project_closure_2026_11/synop_snow_ice_code_semantics_reconciliation_2026_12_05 | 2 | 0.01 | No |
| data/readiness/project_closure_2026_11/synop_snow_ice_code_semantics_reconciliation_2026_12_05_v2 | 2 | 0.01 | No |
| data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_superseded_s2_cell_key_mismatch | 7 | 21.28 | Yes |
| data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v2 | 7 | 21.30 | Yes |
| data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v3 | 9 | 25.88 | Yes |
| data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4 | 10 | 25.89 | Yes |

## 7. Reproduction and source artifacts
- Project-wide inventory: data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v13.json and matching .md.
- October HDF5/NetCDF integrity: data/readiness/project_closure_2026_11/new_study_2026_hdf5_integrity_2026_12_09_v13.json.
- Follow-up data-quality findings: data/readiness/project_closure_2026_11/project_wide_audit_findings_2026_12_09.json and .md.
- L1B acquisition manifest: data/raw/new_study_2026/upstream_l1b_dnb_swaths/UPSTREAM_L1B_DNB_SWATH_ACQUISITION_MANIFEST_OCT17_20.json.
- October 2026 study index: outputs/new_study_2026/README.md.
- Project-wide inventory script: scripts/audit_project_wide_inventory_20261209_v13.py.

**Disposition:** the local project has multiple distinct, evidence-backed research streams. This register corrects the misleading impression that the project consists only of the 29-month monthly release. The overall release state remains PARTIALLY_COMPLETE.

- Final project-wide closure report (public narrative): [FINAL_CLOSURE_REPORT_2026_12_09.md](release_candidate_2026_11/FINAL_CLOSURE_REPORT_2026_12_09.md). The detailed local evidence-store copy remains under data/readiness/project_closure_2026_11/.


## 7. MOD-resolution geolocation and cloud-mask follow-up (17-20 October 2026)

- Acquired 17 additional moderate-resolution geolocation files: 8 VJ103MOD and 9 VNP03MOD, 937,584,313 bytes total. These are distinct from the 17 full-resolution VJ103DNB/VNP03DNB geolocation swaths already used in the V7 source-grid diagnostic.
- Independent verification: 17/17 file sizes and SHA-256 values match the acquisition manifest; all 17 open as HDF5; latitude, longitude, quality_flag and land_water_mask datasets are present and dimensionally consistent; all 17 DNB-to-MOD granule filename pairs reconcile.
- Metadata: PGEVersion 3.0.34 and processing_version v3.0.0 for both products. VJ103MOD identifies platform JPSS-1; VNP03MOD identifies Suomi-NPP. Source metadata lists platform-specific CMN and GEO LUT filenames.
- The corrected A1 pointer inventory for 17-20 October identifies 39 unique original VCM files: 22 VNP35_L2 and 17 VJ135_L2. The earlier acquisition manifest contains only 17 entries (8 VJ135_L2 and 9 VNP35_L2), leaving 22 referenced files unrepresented. GET attempts for the old 17 returned HTTP 401 and redirected to the LAADS license route; LAADS metadata probes do not resolve these original shortnames as current public products. No original VCM files were acquired and no license was accepted.
- A1's own QF_Cloud_Mask output field was screened for the 452 residual-tail rows: 435 confident-clear, 3 probably-clear, 14 confident-cloudy; quality was medium for 346 and high for 106. Snow/ice was set once, cirrus eight times, shadow never. This remains descriptive A1 output-mask context. A separate public MVCM CLDMSK comparison now supplies 452 matched controls, but it is not the original VCM input mask and does not establish the L2G selection rule.
- Evidence files: outputs/new_study_2026/A1_UPSTREAM_GEOLOCATION_VERIFICATION_OCT17_20_V1.json; outputs/new_study_2026/A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.json; outputs/new_study_2026/A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.csv.
- Scientific disposition unchanged: no L2G selection rule is proven, no platform correction is justified, and project status remains PARTIALLY_COMPLETE.\n

## 8. A1 upstream pointer coverage and public CLDMSK case-control analysis (17-20 October)

### Original A1 pointer coverage

The corrected HDF-EOS pointer parser inventories 1,417 pointer rows across 48 A1 granules in the 12-date October 1-20 study window, with 1,067 unique referenced filenames. For October 17-20, the A1 references include 22 VNP35_L2 and 17 VJ135_L2 files (39 unique VCM granules). The earlier acquisition manifest contained only 17 (8 VJ135_L2 and 9 VNP35_L2), so it under-covered the pointer set by 22 unique VCM files. The same pointer inventory identifies 49 NPP_CMN, 49 NPP_PTDN and 98 NPP_DNBN radiance/angle intermediate references. NPP_PTDN is the DNB pointer family described in the NASA Black Marble documentation; these intermediate shortnames do not resolve as public LAADS product records. A metadata probe is not proof that no alternate archive exists.

### Independent public MVCM comparison

Thirteen public Collection 2 CLDMSK_L2_VIIRS files were acquired for the 13 source swaths represented in the 452-row geometry-fingerprinted residual sample. All 13 files (673,317,282 bytes) passed SHA-256 and HDF5/NetCDF open checks. Their product metadata identifies VNP02MOD/VNP03MOD or VJ102MOD/VJ103MOD inputs, with SNPP product version 2.0.5 / LUT 3.1.0.58 and NOAA-20 product version 2.0.4 / LUT 3.1.1.14. These are independent MVCM products, not the A1-declared VNP35_L2/VJ135_L2 inputs.

The case-control design contains 452 tail cases and 452 controls. Controls were selected within the same A1 granule and L1B source swath, within the same broad A1-radiance bin, with nearest-centre residual <=0.1 nW/(cm^2 sr) and at least 1 km from the case. All 904 rows then obtained a unique eight-field geometry match and zero-floored radiance agreement <=1e-4 nW/(cm^2 sr). The 1,808 geometry-selected/nearest-centre pixels were collocated to the public CLDMSK grids; all were within 1 km, and the decoded cloud-confidence byte agreed with Integer_Cloud_Mask at every location.

Aggregate matched results: clear classification was 406/452 cases versus 384/452 controls (exact McNemar OR 1.76, p=0.0183); cloud adjacency was 95/452 versus 130/452 (OR 0.62, p=0.0049). Conditional logistic models adjusted for surface type and log radiance gave OR 1.79 (95% CI 1.12-2.86, p=0.0146) for clear classification and OR 0.61 (95% CI 0.43-0.87, p=0.0056) for adjacency. However, the associations are weaker/inconsistent by platform and day and are not significant in the 309-pair same-surface-only sensitivity. Within the 452 cases, the geometry-selected pixel was not significantly clearer or less cloud-adjacent than its nearest-centre alternative (p=0.791 and p=0.607). This is not evidence that cloud screening caused the L2G source-pixel choice.

No snow/ice background or ancillary snow-map flags were positive in the 904 geometry-selected case/control pixels. This is specific to this sample and the independent public MVCM product; it does not replace the 29-month IMS/MOD10A1F snow analysis. The MVCM Cloud_Mask bit fields used here do not provide a dust-specific flag; NOAA VIIRS aerosol-detection EDR is daytime-only and cannot provide a same-time dust mask for these nighttime DNB swaths. Dust remains unresolved for this sample.

Reproduction artifacts:
- outputs/new_study_2026/A1_PUBLIC_CLDMSK_CASE_CONTROL_INTERPRETATION_OCT17_20_V1.md
- outputs/new_study_2026/A1_PUBLIC_CLDMSK_CASE_CONTROL_SENSITIVITY_OCT17_20_V1.json
- outputs/new_study_2026/A1_PUBLIC_CLDMSK_CASE_CONTROL_PIXEL_MATCHES_OCT17_20_V1.csv
- outputs/new_study_2026/A1_PUBLIC_CLDMSK_CASE_CONTROL_PAIR_COMPARISON_OCT17_20_V1.csv
- scripts/audit_a1_upstream_pointer_references_oct01_20_v2.py
- scripts/sample_a1_l1b_case_control_cells_for_cldmsk_oct17_20_v1.py
- scripts/match_a1_l1b_geometry_for_case_control_sample_oct17_20_v1.py
- scripts/map_public_cldmsk_to_a1_case_control_sample_oct17_20_v1.py
- scripts/analyze_public_cldmsk_case_control_sensitivity_oct17_20_v1.py

No original VCM file was substituted, no correction factor was applied and no production output was changed.


## 9. A1 upstream pointer coverage audit (1-20 October 2026)

The corrected HDF-EOS pointer parser was applied to all 48 local A1 granules across 12 acquisition dates (1-8 and 17-20 October): 1,417 pointer rows and 1,067 unique referenced filenames across 14 attribute/product-family groupings. Local coverage uses exact basename matches under data/raw/new_study_2026. A missing match means absent from this study's local raw-data tree, not necessarily absent from NASA or another archive.

| Product family | Unique A1 references | Exact local matches | Missing locally |
|---|---:|---:|---:|
| VJ102DNB | 49 | 17 | 32 |
| VJ102MOD | 49 | 0 | 49 |
| VJ103DNB | 49 | 8 | 41 |
| VJ103MOD | 49 | 8 | 41 |
| VJ135_L2 | 49 | 0 | 49 |
| VNP02DNB | 58 | 22 | 36 |
| VNP02MOD | 58 | 0 | 58 |
| VNP03DNB | 58 | 9 | 49 |
| VNP03MOD | 58 | 9 | 49 |
| VNP35_L2 | 58 | 0 | 58 |
| NPP_CMN | 133 | 0 | 133 |
| NPP_PTDN | 133 | 0 | 133 |
| NPP_DNBN radiance pointer | 133 | 0 | 133 |
| NPP_DNBN angle pointer | 133 | 0 | 133 |

The 17/17 full-resolution and 17/17 MOD-resolution geolocation integrity results apply only to the 17 acquired files in each acquisition manifest. They do not establish complete coverage of the 49/58 unique pointer references. Similarly, 39/39 local L1B files passing integrity checks does not imply all 107 unique L1B DNB pointer filenames are present.

For 17-20 October specifically, the original VCM pointer set is 39 unique granules (22 VNP35_L2 and 17 VJ135_L2), while the earlier manifest held only 17. Across all 12 A1 dates the VCM pointer families comprise 58 VNP35_L2 and 49 VJ135_L2 unique filenames. No original VCM or NPP_CMN/NPP_PTDN/NPP_DNBN intermediates were acquired. The 13 public CLDMSK granules are independent MVCM comparison data and are not substitutes for the A1-declared VCM.

Reproduction artifacts:
- outputs/new_study_2026/A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.md
- outputs/new_study_2026/A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.json
- outputs/new_study_2026/A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.csv
- scripts/audit_a1_upstream_pointer_local_coverage_oct01_20_v1.py
- tests/test_a1_upstream_pointer_local_coverage_oct01_20_v1.py

Disposition: acquisition and file integrity are confirmed only for the files actually present. Complete A1 upstream provenance is not established; no correction factor is applied.


## 7. Closure synchronization — 9 December 2026

The authoritative scientific-gate decisions and final closure linkage are consolidated in data/readiness/project_closure_2026_11/closure_integration_update_2026_12_09_v1.md and data/readiness/project_closure_2026_11/scientific_gate_final_disposition_2026_12_09/SCIENTIFIC_GATE_FINAL_DISPOSITION_2026_12_09.md. Snow remains association-only; dust is not independently validated; sampled NOAA-20 daily SDR LUT provenance is partial while monthly PGE556/LWM build lineage is unverified; and the exact-Syria platform bias is quantified but not causally attributed. No radiance correction is supported.

The October 17–20 A1/L1B V7 diagnostic is registered above as within-platform source-radiance lineage evidence using HDF-EOS upper/left cell-edge registration. Its 2,603,262 unique Syria cells, 99.484% near-exact share (absolute error <=0.0001 nW/(cm² sr)), and 303.745 maximum-error tail are specific to this four-day sample. The independent public MVCM case-control analysis is a distinct product from the original A1 VCM inputs and does not establish source-pixel selection causality. See outputs/new_study_2026/A1_PUBLIC_CLDMSK_CASE_CONTROL_INTERPRETATION_OCT17_20_V1.md.

The earlier full-suite technical checkpoint recorded 963 passed tests, 0 failed, 0 errors and 16 warnings. It was followed by the authoritative local artifact manifest v456, which contains 5,229 verified entries (see the final closure report). Project status remains PARTIALLY_COMPLETE; this does not imply operational certification or ministry approval.


## 9 December 2026 — regression-test correction

The focused regression set passed **46 tests with 0 failures and 1 third-party deprecation warning**. A stale test assertion that pinned the closure pointer to historical manifest v452 was replaced with a pointer-driven check. The October 2026 study README now explicitly distinguishes the 157 files in the seven original acquisition groups from the 170-file total including 13 public MVCM comparison granules, and records the 17 earlier-manifest VCM entries as LICENSE_REQUIRED while retaining the 39-file original pointer inventory limitation.


### Exact A1 Granule-index to DNB-pointer validation (17–20 October)

A separate read-only audit re-opened the 14 A1 granules represented by the 452-row geometry-fingerprint sample and checked each row's stored `granule_index` against the exact basename at that zero-based position in the same granule's `InputPointer_DNB` attribute. All **452/452** rows matched exactly; there were **0 mismatches**, and all 14 A1 inputs were uniquely located and opened. The reproducible script is `scripts/audit_a1_granule_index_to_dnb_pointer_oct17_20.py`; its JSON/Markdown evidence and per-input SHA-256 values are in `docs/release_candidate_2026_11/evidence/A1_GRANULE_INDEX_DNB_POINTER_VALIDATION_OCT17_20.*`.

This confirms the direct A1 `Granule` → `InputPointer_DNB` filename relationship for the fixed geometry-fingerprint sample. It does not explain why L2G selected that swath or identify the internal within-swath pixel-selection rule. The separate 1–8 October `UTC_Time` versus `InputPointer_L2G_DNB` nearest-HHMM analysis uses a different pointer attribute and compares pixel-time medians with filename acquisition tokens; it is only a timing diagnostic and must not be interpreted as a contradictory validation of the `InputPointer_DNB` index. The unavailable `NPP_PTDN`, `NPP_DNBN` and `NPP_CMN` intermediates still prevent full reconstruction of the internal L2G lineage. No production data or radiance values were changed.


### Selected-pixel QA and geometry parity (17–20 October)

A read-only audit of the fixed 452-cell residual-tail sample compared each geometry-fingerprint-selected L1B pixel with the V7 nearest-centre proxy. Both candidates have `L1B QA=0` and `geolocation_quality=0` in **452/452** cases; the A1 `QF_DNB` value is also zero in **452/452**. Thus the available L1B QA and geolocation-quality flags do not distinguish the selected source pixel from the nearest-centre proxy in this sample. The selected pixel is a different raw pixel in all 452 cases. Selected-minus-nearest sensor zenith has median **+0.01°** (range **−0.07° to +0.06°**). The selected pixel's distance from the A1 grid centre has median **230.3 m**, compared with **181.2 m** for the nearest-centre proxy. This is consistent with the V7 nearest-centre proxy not being the upstream source pixel, but does not identify the L2G selection rule.

The A1 output `QF_Cloud_Mask` screen on these same 452 residual-tail cells reports 1 snow/ice flag, 0 shadow flags, and 8 cirrus flags; cloud-confidence codes are 435 confident-clear, 3 probably-clear, 0 probably-cloudy, and 14 confident-cloudy; cloud-mask quality is 346 medium and 106 high. This is the gridded A1 output mask, not the original `VNP35_L2`/`VJ135_L2` VCM input mask named in A1 provenance. The source VCM files are not locally available, so these output-mask counts cannot establish why L2G selected a pixel.

Reproducible audit: `scripts/audit_a1_selected_pixel_qa_geometry_parity_oct17_20.py`; JSON/Markdown evidence: `docs/release_candidate_2026_11/evidence/A1_SELECTED_PIXEL_QA_GEOMETRY_PARITY_OCT17_20.*`. The audit records SHA-256 for its three input artifacts. The sample is a fixed residual-tail diagnostic, not a representative sample of all Syrian A1 cells. No production values or radiance corrections were changed.


### Exact upstream VCM acquisition gate (17–20 October)

Re-opened all **16 A1 granules** for DOY 290–293 and extracted their comma-delimited `InputPointer` attributes. This yields **39 unique exact VCM inputs**: 22 `VNP35_L2` and 17 `VJ135_L2`. All 39 exact filenames are present in the existing LAADS HEAD inventory with HTTP 200 and known Content-Length. Their combined expected payload is **190,620,669 bytes (190.621 MB decimal)**. At the time of this audit, the project volume had **1,310,007,296 bytes (1.310 GB decimal)** free, enough for this exact subset with a 15% reserve.

This corrects the overly broad 462-file acquisition estimate for the narrower VCM-only question: storage is not the immediate blocker for these 39 files. **GET authorization remains unverified**: HEAD 200 does not establish product-term acceptance, and the prior LAADS readiness record documents a `LICENSE_REQUIRED` gate for `VNP35_L2`/`VJ135_L2`. No GET was attempted and no download was started. Do not treat the independent public CLDMSK product as a substitute for these A1-declared inputs.

Reproducible audit: `scripts/audit_a1_vcm_exact_input_acquisition_readiness_oct17_20.py`; JSON/Markdown evidence: `docs/release_candidate_2026_11/evidence/A1_VCM_EXACT_INPUT_ACQUISITION_READINESS_OCT17_20.*`. The audit reads local A1 pointer attributes and the saved HEAD inventory only; it performs no network request.
