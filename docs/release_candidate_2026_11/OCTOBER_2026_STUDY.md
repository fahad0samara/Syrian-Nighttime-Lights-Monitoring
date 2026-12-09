> **Public repository scope:** this GitHub repository publishes source code and documentation only. The local `data/` and `outputs/` trees, raw NASA granules, generated tables, private evidence inventories and the local closure manifest are intentionally excluded by `.gitignore`. Paths to those artifacts in the reports identify the local evidence store; they are not files distributed in a public clone. No credentials or access tokens are included.
# October 2026 VIIRS and ancillary-data study

This directory contains analysis outputs and reproducible scripts for several October 2026 studies. It is not a continuous daily time series and is not part of the 29-month January 2023-May 2025 monthly release.

## Acquired data windows

| Input family | Period | Files | Status |
|---|---|---:|---|
| Monthly VNP46A3 / VJ146A3 | October 2026 | 4 | HDF5 integrity passed |
| Daily VNP46A2 / VJ146A2 | 1-8 October 2026 | 32 | Acquired; HDF5 integrity passed |
| Upstream daily VNP46A1 / VJ146A1 | 1-8 October 2026 | 32 | Complete; HDF5 integrity passed |
| Upstream daily VNP46A1 / VJ146A1 | 17-20 October 2026 | 16 | Complete; HDF5 integrity passed |
| Original L1B VNP02DNB / VJ102DNB swaths | 17-20 October 2026 | 39 | COMPLETE_VERIFIED; all SHA-256 and HDF5 checks passed |
| Full-resolution geolocation VNP03DNB / VJ103DNB swaths | 17-20 October 2026 | 17 | COMPLETE_VERIFIED; all SHA-256 and HDF5 checks passed |
| MOD-resolution geolocation VNP03MOD / VJ103MOD swaths | 17-20 October 2026 | 17 | COMPLETE_VERIFIED; all SHA-256 and required-array checks passed |
| Public MVCM CLDMSK_L2_VIIRS comparison swaths | 17-20 October 2026 | 13 | COMPLETE_VERIFIED; independent comparison product, not the A1-declared VCM input |

The seven original groups total 157 HDF5/NetCDF files. Adding the 13 public MVCM comparison granules brings the verified total to 170 HDF5/NetCDF files; all 170 passed HDF5/NetCDF open checks and have recorded SHA-256 values. This includes 17 full-resolution DNB geolocation swaths, 17 MOD-resolution geolocation files and 13 separate public CLDMSK comparison files. The MOD geolocation files report PGEVersion 3.0.34 and processing_version v3.0.0. The original A1-declared VCM references are separate: the 17-20 October A1 pointer audit finds 39 unique VCM files (22 VNP35_L2 and 17 VJ135_L2), while the earlier acquisition manifest contained only 17 entries. Those 17 manifest entries remain explicitly LICENSE_REQUIRED (not failed or missing downloads); the other 22 referenced shortnames remain outside that earlier manifest. None of the original VCM files are included in the 170-file integrity count; their original input lineage remains unresolved and no public CLDMSK substitute is treated as equivalent.

## Main analysis streams
- Daily A2 platform comparison, QA sensitivity and spatial outlier diagnostics for 1-8 October.
- Upstream A1 same-date/tile platform comparison for 1-8 October; strict screen covers 8,929,834 repeated pixel observations across 16 date/tile pairs. Weighted mean JPSS-1 minus Suomi-NPP is -0.299467 nW/(cm^2 sr), MAE 1.246500, RMSE 4.829397. Repeated pixel observations are not independent unique locations.
- Upstream A1 same-date/tile comparison for 17-20 October; 142,713 strict Syria pixel pairs. Date-specific residuals change sign; spatial block bootstrap uncertainty does not support a stable correction.
- L1B source-swath acquisition and metadata crosswalk. Acquisition is complete; the 17 full-resolution DNB geolocation swaths support the 17-20 October source-grid comparison for 2,603,262 unique Syria A1 cells. An additional 17 MOD-resolution geolocation files are now acquired and verified for the source-pixel cloud-mask investigation; they are distinct inputs and have not been substituted into the V7 DNB grid comparison.
- A1 output-mask residual-tail screen: all 452 rows were enriched from the A1 QF_Cloud_Mask field. 435 are confident-clear, 3 probably-clear and 14 confident-cloudy; the maximum residual 303.745 occurs in a confident-clear, medium-quality output-mask cell. This is descriptive output-mask context only, not the upstream VCM input mask. A separate public CLDMSK comparison now has 452 matched controls, but it is a distinct MVCM product.
- Ancillary GHSL built-up context and OSM spatial context. Ten GHSL TIFFs opened; two intersect Syria. Use the verified syria.gpkg with 20 layers; exclude the failed HTML response and zero-byte placeholder.

## Important limits
- No platform correction factor is justified.
- No causal calibration explanation has been established.
- Snow/dust evidence is not ground truth and does not establish causality.
- A1, A2 and A3 are different products and must not be treated as interchangeable.
- The October 2026 acquisition windows are not continuous and do not support long-term trend claims.
- The 17-20 October source-grid comparison uses full-resolution geolocation swaths and the HDFEOS 15-arc-second upper-left-edge grid registration; it is a nearest-source-pixel diagnostic, not proof of the complete L2G selection algorithm.
- The original A1 VCM pointer inventory for 17-20 October contains 39 unique files (22 VNP35_L2 and 17 VJ135_L2); the earlier manifest covers only 17, leaving 22 referenced VCM files outside that manifest. LAADS metadata does not resolve these original shortnames as current public products; none of the original VCM files were downloaded and no license was accepted by the assistant.
- The A1 QF_Cloud_Mask screen is the A1 gridded output mask, not the original upstream VCM input mask. The new public CLDMSK comparison has matched controls but uses a distinct MVCM product and cannot establish the original A1 cloud-mask causality or the L2G pixel-selection rule.

## Key evidence
- A1_UPSTREAM_GEOLOCATION_VERIFICATION_OCT17_20_V1.json
- A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.json and .csv
- A1_CLOUDMASK_MOD_GEO_ACQUISITION_MANIFEST_OCT17_20.json
- A1_OCT17_20_STAGE_REPORT.md
- A1_UPSTREAM_RAW_RADIANCE_EXACT_SYRIA_QA_OCT17_20.md
- UPSTREAM_A1_OCT01_08_FINDINGS.md
- DAILY_A2_ACQUISITION_STATUS_2026_12_08.md
- A1_OCT17_20_L1B_ACQUISITION_PROGRESS.json
- Project-wide inventory and integrity evidence are under data/readiness/project_closure_2026_11/.


## L1B-to-A1 source-grid diagnostic

The 17-20 October 2026 diagnostic uses 16 A1 granules, 31 A1-to-swath uses, 17 full-resolution VNP03DNB/VJ103DNB geolocation swaths and the local L1B DNB source swaths. It maps 2,625,283 raw source pixels to 2,603,262 unique A1 grid cells inside the exact Syria ADM0 polygon. HDFEOS coordinate vectors represent upper/left cell edges; source pixels are binned using the 15-arc-second grid edges and A1 cell centres are offset half a cell south/east.

For the L1B QA0 matched population, 99.484% of pairs differ by no more than 0.0001 nW/(cm^2 sr), and 99.983% by no more than 1.0. The p99.9 absolute error is 0.411 and the maximum is 303.745 nW/(cm^2 sr). The high correlation/near-zero median must therefore be reported with the long-tail caveat. This validates within-platform source-radiance lineage for this four-day sample only; it does not establish cross-platform calibration equivalence or justify a correction factor.

Reproduction: python scripts/analyze_a1_l1b_to_a1_grid_collocation_oct17_20_v7.py. Evidence: A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V7.json and matching .md.

### Geometry-fingerprinted source-pixel reconstruction of the V7 residual tail

The 452 A1 cells whose V7 nearest-centre residual exceeded 1 nW/(cm^2 sr) were re-examined using eight A1/L1B geometry fields: Sensor_Zenith, Sensor_Azimuth, Solar_Zenith, Solar_Azimuth, Lunar_Zenith, Lunar_Azimuth, Moon_Phase_Angle and Moon_Illumination_Fraction. Matching those fields to the exact L1B source swath named by the A1 DNB pointer produced one unique source-pixel match for all 452 cells (452/452; no ambiguous or unmatched cases) within the original 3x3-cell / 1,000 m search window.

A subsequent full-swath specificity audit tested the same eight-field fingerprints against every eligible pixel in each of the 21 referenced L1B/GEO source-swath groups, without the 3x3-cell or 1,000 m spatial restriction. Eligible pixels required finite in-range geolocation, GEO quality flag 0, L1B DNB QA 0, and non-fill values in all eight geometry fields; each group contained approximately 13.0-13.13 million eligible pixels. At the native packed-value tolerance of 0.5 raw units, all 452 targets had exactly one full-swath match, and that match was the same raw GEO row/column selected by the original local search (452/452). This establishes empirical full-swath uniqueness at native stored precision for these source swaths; it does not prove the internal L2G selection rule.

The eight fields are not eight statistically independent observations. All are stored as int16 with scale_factor 0.01; 0.5 raw units therefore enforces exact equality of packed values. Relaxing the tolerance to 1 raw unit (0.01 in each field declared unit: degrees for angles and percentage points for moon illumination) produced multiple full-swath candidates for 36/452 targets; at 2 raw units, 348/452 were multiple; at 5 raw units, 450/452 were multiple. In a fixed, evenly spaced 32-target leave-one-field-out sensitivity sample, omitting Sensor_Azimuth produced multiple candidates for 11/32 targets, while omitting any one of the other seven fields left all 32 unique. This indicates redundancy among the geometry fields and particular discriminating value in Sensor_Azimuth in that sample; it is not an exhaustive field-importance analysis. A same-day, same-platform alternate-swath negative control was then run on a fixed, evenly spaced 64-target sample drawn from the 452 residual-tail rows. Each target was compared against every available local GEO swath from the same UTC date and platform except its true source swath; each alternate GEO was paired to its L1B file by product/date/HHMM. This yielded 13 alternate swaths and 75 target-control comparisons, with approximately 13.0-13.13 million eligible QA0/non-fill pixels per swath. At exact equality of all eight native packed geometry values (zero raw-unit tolerance), there were 0 false matches in 75 comparisons. This is a useful falsification result for the fixed sample and local inventory, not a universal false-match probability; only alternate swaths available in the local Oct 17-20 inventory were tested.

The reproducible audit is `scripts/audit_a1_l1b_geometry_fingerprint_negative_controls_oct17_20.py`; its machine-readable result and per-input SHA-256 inventory are in `docs/release_candidate_2026_11/evidence/A1_L1B_GEOMETRY_NEGATIVE_CONTROL_OCT17_20.json`, with a readable summary beside it. Accordingly, describe the combined evidence as a native-precision, full-swath geometry fingerprint with strong empirical source-pixel lineage and a clean, bounded alternate-swath negative control, not as eight independent confirmations or proof of the L2G algorithm.


The geometry-identified L1B radiance agrees with A1 within 1e-4 nW/(cm^2 sr) for 449/452 cells. The remaining three identified L1B values are negative while the corresponding A1 values are zero; after applying a non-negative floor for this diagnostic comparison, all 452 agree within 1e-4, with a maximum absolute difference of 6.26e-6. The floor is consistent with the product's non-negative valid range, but the internal clipping operation is not explicitly documented in the available User Guide and remains an inference.

The geometry-identified source pixel differs from the V7 nearest-centre proxy in all 452 cells. Its geolocation centre falls in the same A1 cell for 205 cases and in an adjacent A1 cell for 247. It is farther from the A1 cell centre than the nearest-centre proxy in 402 cases and closer in 50; its sensor zenith is lower/equal/higher in 190/23/239 cases. This explains why a nearest-centre proxy can produce large residuals even when the geometry-identified source radiance agrees with A1. It does not reconstruct the full L2G selection ranking: the NPP_PTDN intermediate pointer was not available, and these results do not prove the exact cloud/quality/geometry decision logic. No radiance correction or production-data change is justified.

Prerequisites: the verified 17-20 October 2026 A1, full-resolution GEO and L1B granules under `data/raw/new_study_2026/`, the Syria ADM0 boundary at `data/raw/boundaries/unzipped/syr_admin0.shp`, and the upstream V7 collocation and selected-swath inventory JSONs named by the scripts. (1) Run `scripts/analyze_a1_l1b_neighbor_pixel_forensics_oct17_20_v1.py` to create `A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.json`; this is the direct input to the fingerprint step. (2) Run `scripts/analyze_a1_l1b_source_geometry_fingerprint_oct17_20_v1.py` to generate the 452-cell geometry-fingerprint JSON/CSV/Markdown. (3) Run `scripts/analyze_a1_l1b_selected_vs_nearest_center_oct17_20_v1.py` to compare identified source pixels with the V7 nearest-centre proxy. (4) Run `scripts/match_a1_l1b_geometry_for_case_control_sample_oct17_20_v1.py` only for the separate 452-case/452-control geometry-matched sample; it also consumes the fingerprint JSON from step 2. The public Git repository excludes the raw granules, boundary and generated evidence JSONs, so a public clone alone cannot execute this chain without separately obtaining those inputs. Evidence: `A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.json`, `A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.json` and `A1_L1B_SELECTED_VS_NEAREST_CENTER_OCT17_20_V1.json`.


## A1 pointer inventory and independent public CLDMSK comparison (17-20 October)

The corrected HDF-EOS pointer parser now inventories 1,417 pointer rows across the 48 A1 granules in the 12-date October 1-20 study window. It identifies 1,067 unique referenced filenames. For October 17-20, A1 pointers name 22 VNP35_L2 and 17 VJ135_L2 files, not just the 17 files in the earlier VCM acquisition manifest. The manifest therefore under-covered the original VCM pointer set by 22 unique files. The same pointer audit identifies 49 NPP_CMN, 49 NPP_PTDN and 98 NPP_DNBN radiance/angle intermediate references; these exact shortnames do not resolve as public LAADS product metadata.

A public Collection 2 MVCM CLDMSK comparison was acquired for the 13 source swaths represented in the 452-row geometry-fingerprinted residual sample. All 13 files (673,317,282 bytes) passed SHA-256 and HDF5/NetCDF open checks. The files use VNP02MOD/VNP03MOD or VJ102MOD/VJ103MOD inputs and are not the A1-declared VNP35_L2/VJ135_L2 masks.

The comparison contains 452 tail cases and 452 controls. Controls were selected within the same A1 granule and L1B source swath, within the same broad A1-radiance bin, with nearest-centre residual <=0.1 nW/(cm^2 sr) and at least 1 km from the case. All 904 rows obtained a unique eight-field geometry match and zero-floored radiance agreement <=1e-4 nW/(cm^2 sr). The 1,808 selected/nearest-centre pixel locations were mapped to the public CLDMSK grids; all were within 1 km, and the decoded cloud-confidence byte agreed with Integer_Cloud_Mask at every mapped location.

Aggregate matched results: clear classification was 406/452 cases versus 384/452 controls (exact McNemar OR 1.76, p=0.0183); cloud adjacency was 95/452 versus 130/452 (OR 0.62, p=0.0049). Conditional logistic models adjusted for surface type and log radiance gave OR 1.79 (95% CI 1.12-2.86, p=0.0146) for clear classification and OR 0.61 (95% CI 0.43-0.87, p=0.0056) for adjacency. However, the effects are weaker or inconsistent by platform/day and are not significant in the 309-pair same-surface-only sensitivity. Within the 452 cases, the geometry-selected pixel was not significantly clearer or less cloud-adjacent than its nearest-centre alternative (p=0.791 and p=0.607). This is not evidence that cloud screening caused the L2G source-pixel choice.

No snow/ice or ancillary snow-map flags were positive in the 904 geometry-selected case/control pixels. This is specific to the October 17-20 sample and the independent public MVCM product; it does not replace the 29-month IMS/MOD10A1F snow analysis. The MVCM Cloud_Mask fields used here do not provide a dust-specific flag, and the NOAA VIIRS aerosol-detection EDR is daytime-only, not a same-time dust mask for these nighttime DNB swaths. Dust remains unresolved for this sample.

Reproduction:
- scripts/audit_a1_upstream_pointer_references_oct01_20_v2.py
- scripts/crosswalk_a1_vcm_public_cldmsk_oct17_20_v1.py
- scripts/acquire_public_cldmsk_for_a1_residual_sample_oct17_20_v1.py
- scripts/sample_a1_l1b_case_control_cells_for_cldmsk_oct17_20_v1.py
- scripts/match_a1_l1b_geometry_for_case_control_sample_oct17_20_v1.py
- scripts/map_public_cldmsk_to_a1_case_control_sample_oct17_20_v1.py
- scripts/analyze_public_cldmsk_case_control_sensitivity_oct17_20_v1.py

Key report: A1_PUBLIC_CLDMSK_CASE_CONTROL_INTERPRETATION_OCT17_20_V1.md
