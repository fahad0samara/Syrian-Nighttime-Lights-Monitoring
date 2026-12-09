# Scientific gate final disposition — 9 December 2026

> **Public repository scope:** this GitHub repository publishes source code and documentation only. The local `data/` and `outputs/` trees, raw NASA granules, generated tables, private evidence inventories and the local closure manifest are intentionally excluded by `.gitignore`. Paths to those artifacts in the reports identify the local evidence store; they are not files distributed in a public clone. No credentials or access tokens are included.


## Purpose
Consolidate the existing snow, dust, LUT, calibration and cross-platform evidence into explicit scientific decisions. This is a read-only disposition of existing evidence: no new acquisition, no reprocessing, no production radiance edits, and no correction factors.

## 1. Snow — association retained; causal attribution rejected as unproven
- The 29-month exact-Syria spatial screen used 116 matched dates, 232 MOD10A1F files and the NOAA IMS reference; the separate systematic IMS screen also aligned 116/116 valid dates.
- Snow-exposure strata show more negative NOAA-20 minus Suomi-NPP residuals in some within-tile/month comparisons. In the 29-month screen, recurrent exposure had a median within-tile/month bias contrast of -0.07745 and frequent exposure -0.17643 nW/cm²/sr versus zero exposure; frequent exposure was available in only six tile-months.
- The relationship is not causal evidence. MOD10A1F and IMS are imperfect, potentially non-independent comparators; IMS is 4 km, MODIS 500 m, only four matched dates/month were sampled, and the signal weakens/reverses under baseline-brightness stratification in the exact-Syria decomposition.
- Decision: close the snow investigation as **ASSOCIATION_ONLY / CAUSAL_EFFECT_NOT_ESTABLISHED**. Keep the snow covariate and limitation in the scientific report. Do not mask snow pixels or adjust radiance.

## 2. Dust — no independent nighttime validation; no causal claim
- The 116-period MCD19A2 screen covers 2023-01-07 through 2025-05-28, 232 granules and 88,042,338 pixel-orbit records. It identifies 21,691 dust-model valid records and 18,283 best-quality dust-model records; the median daily dust-model share of strict records is 0%.
- MCD19A2 aerosol model bits are algorithmic classifications, not mineral-dust ground truth. AOD measures total aerosol loading, and daytime retrievals do not directly measure the nighttime VIIRS aerosol path.
- AERONET has no site inside Syria; nearest Migal is about 4.247 km outside the national boundary. Regional checks support only exploratory aerosol-loading consistency, not mineral-dust attribution to nighttime residuals.
- The 7 April 2025 MERRA-2 DAP4 subset is successfully retrieved for 24 hourly samples and 59 Syrian grid-cell centres, but it is one coarse-grid model-reanalysis event, not independent observation or ground truth.
- Decision: close the current dust investigation as **NOT_INDEPENDENTLY_VALIDATED / CAUSAL_EFFECT_NOT_ESTABLISHED**. Retain the MCD19A2 and MERRA-2 evidence as exploratory context only. Do not correct or filter production radiance based on dust.

## 3. LUT provenance — partially established, monthly lineage not proven
- The NOAA-20/J1 daily A1 crosswalk reconciles all 52 DNB SDR references across eight sampled A1 InputPointers; all metadata snapshots passed SHA-256 verification. It identifies VJ102DNB PGE 3.0.30 and VJ103DNB PGE 3.0.34, with NOAA-20 DNB LUT family versions changing from v3.1.1.9_20240523 to v3.1.1.10_20240814 in the sampled references.
- This is upstream SDR source-LUT provenance for the sampled daily A1 references only. It does not prove the LUT history for every monthly pixel or the monthly PGE556 build.
- The monthly VNP46A3 records expose PGEVersion 2.0.5 but do not establish the 2.0.5-0 versus 2.0.5-1 build distinction or the monthly Land/Water Mask code build. CMR metadata did not expose a corrected-LUT flag or LUT identifier.
- Decision: close the available LUT trace as **PARTIAL_PROVENANCE_ESTABLISHED**. Explicitly record the monthly PGE/LWM build as **UNVERIFIED**. Do not claim that the corrected monthly LUT was used, and do not infer it from the NOAA-20 SDR LUT crosswalk.

## 4. Platform calibration / bias — measured, not causally calibrated
- The exact Syria ADM1 comparison covers 29 months, 58 tile-month records, 31,037,777 valid paired radiance pixels and 30,719,216 strict QA0/common-LWM pairs.
- Exact-Syria pooled NOAA-20 minus Suomi-NPP bias is -0.07556 nW/cm²/sr for valid pairs and -0.07529 for strict pairs; strict MAE is 0.16894 and RMSE 5.85189. Monthly strict bias is negative in 26/29 months, positive in three, with a range from -0.38474 to +0.04263.
- QA0/common-LWM filtering barely changes the pooled mean. Bias varies by surface class and baseline brightness; a single constant additive or multiplicative correction is not supported. Monthly event-window directionality does not isolate a single LUT event as the cause.
- Decision: close the calibration investigation as **BIAS_QUANTIFIED / CAUSAL_ATTRIBUTION_NOT_ESTABLISHED**. Preserve both platform measurements separately. No inter-platform correction factor is authorized.

## Overall scientific release decision
The four investigations now have explicit dispositions. Snow and dust are not demonstrated causes; sampled NOAA-20 SDR LUT provenance is partly established but monthly PGE/LWM provenance remains unverified; the inter-platform bias is quantified but not independently calibrated or causally explained.

The original monthly production series remains unchanged. These findings are limitations and interpretation rules for the final release, not reasons to redownload the archive or rebuild the 29-month series.

## Evidence sources
- `noaa20_snpp_ims_spatial_snow_residual_2026_12_06_adm1_complete/summary.json`
- `noaa20_snpp_spatial_dust_snow_residual_2026_12_06_adm1_complete/summary.json`
- `dust_validation_evidence_disposition_2026_12_05_v3/dust_validation_evidence_disposition.json`
- `mcd19a2_syria_116date_dust_model_screen_2023_2025_20261207/mcd19a2_syria_116date_dust_model_screen_summary.json`
- `merra2_20250407_syria_dust_event_subset_20261207/merra2_20250407_syria_dust_event_subset_summary.json`
- `noaa20_sdr_lut_full_inputpointer_crosswalk_2026_12_06/summary.json`
- `noaa20_snpp_lut_event_directionality_reconciliation_2026_12_06/summary.json`
- `exact_syria_platform_bias_decomposition_2026_12_07/summary.json`
- `calibration_reprocessing_lineage_audit_2026_11_25.json`


## 5. October A1/L1B source-grid diagnostic and independent cloud-mask comparison

The V7 source-grid diagnostic uses HDF-EOS latitude/longitude vectors as upper/left cell edges, not pixel centres. It covers 16 A1 granules, 31 A1-to-swath uses, 17 selected full-resolution geolocation swaths and 2,603,262 unique Syria grid cells. For the L1B QA0 nearest-pixel comparison, MAE is 0.001973 nW/(cm² sr), RMSE 0.252809 and Pearson r 0.999749; 99.484% of pairs are within 0.0001 and 99.983% within 1.0 nW/(cm² sr). The long tail remains material: p99.9 absolute error 0.411 and maximum 303.745. This is within-platform source-radiance lineage evidence for four days, not cross-platform calibration validation or proof of the complete L2G within-swath pixel-selection rule.

### Geometry-fingerprinted source-pixel reconstruction of the V7 residual tail

The 452 A1 cells whose V7 nearest-centre residual exceeded 1 nW/(cm^2 sr) were re-examined using eight A1/L1B geometry fields: Sensor_Zenith, Sensor_Azimuth, Solar_Zenith, Solar_Azimuth, Lunar_Zenith, Lunar_Azimuth, Moon_Phase_Angle and Moon_Illumination_Fraction. Matching those fields to the exact L1B source swath named by the A1 DNB pointer produced one unique source-pixel match for all 452 cells (452/452; no ambiguous or unmatched cases) within the original 3x3-cell / 1,000 m search window.

A subsequent full-swath specificity audit tested the same eight-field fingerprints against every eligible pixel in each of the 21 referenced L1B/GEO source-swath groups, without the 3x3-cell or 1,000 m spatial restriction. Eligible pixels required finite in-range geolocation, GEO quality flag 0, L1B DNB QA 0, and non-fill values in all eight geometry fields; each group contained approximately 13.0-13.13 million eligible pixels. At the native packed-value tolerance of 0.5 raw units, all 452 targets had exactly one full-swath match, and that match was the same raw GEO row/column selected by the original local search (452/452). This establishes empirical full-swath uniqueness at native stored precision for these source swaths; it does not prove the internal L2G selection rule.

The eight fields are not eight statistically independent observations. All are stored as int16 with scale_factor 0.01; 0.5 raw units therefore enforces exact equality of packed values. Relaxing the tolerance to 1 raw unit (0.01 degrees for angular fields and 0.01 percentage point for Moon_Illumination_Fraction) produced multiple full-swath candidates for 36/452 targets; at 2 raw units, 348/452 were multiple; at 5 raw units, 450/452 were multiple. In a fixed, evenly spaced 32-target leave-one-field-out sensitivity sample, omitting Sensor_Azimuth produced multiple candidates for 11/32 targets, while omitting any one of the other seven fields left all 32 unique. This indicates redundancy among the geometry fields and particular discriminating value in Sensor_Azimuth in that sample; it is not an exhaustive field-importance analysis. A same-day, same-platform alternate-swath negative control was then run on a complete set of all 452 residual-tail targets. Each target was compared against every available local GEO swath from the same UTC date and platform except its true source swath; each alternate GEO was paired to its L1B file by product/date/HHMM. This yielded 14 alternate swaths and 528 target-control comparisons, with approximately 13.0-13.13 million eligible QA0/non-fill pixels per swath. At exact equality of all eight native packed geometry values (zero raw-unit tolerance), there were 0 false matches in 528 comparisons. This is a useful falsification result for the fixed sample and local inventory, not a universal false-match probability; only alternate swaths available in the local Oct 17-20 inventory were tested.

The reproducible audit is `scripts/audit_a1_l1b_geometry_fingerprint_negative_controls_oct17_20.py`; its machine-readable result and per-input SHA-256 inventory are in `docs/release_candidate_2026_11/evidence/A1_L1B_GEOMETRY_NEGATIVE_CONTROL_OCT17_20.json`, with a readable summary beside it. Accordingly, describe the combined evidence as a native-precision, full-swath geometry fingerprint with strong empirical source-pixel lineage and a clean, bounded alternate-swath negative control, not as eight independent confirmations or proof of the L2G algorithm.


The geometry-identified L1B radiance agrees with A1 within 1e-4 nW/(cm^2 sr) for 449/452 cells. The remaining three identified L1B values are negative while the corresponding A1 values are zero; after applying a non-negative floor for this diagnostic comparison, all 452 agree within 1e-4, with a maximum absolute difference of 6.26e-6. The floor is consistent with the product's non-negative valid range, but the internal clipping operation is not explicitly documented in the available User Guide and remains an inference.

The geometry-identified source pixel differs from the V7 nearest-centre proxy in all 452 cells. Its geolocation centre falls in the same A1 cell for 205 cases and in an adjacent A1 cell for 247. It is farther from the A1 cell centre than the nearest-centre proxy in 402 cases and closer in 50; its sensor zenith is lower/equal/higher in 190/23/239 cases. This explains why a nearest-centre proxy can produce large residuals even when the geometry-identified source radiance agrees with A1. It does not reconstruct the full L2G selection ranking: the NPP_PTDN intermediate pointer was not available, and these results do not prove the exact cloud/quality/geometry decision logic. No radiance correction or production-data change is justified.

Prerequisites: the verified 17-20 October 2026 A1, full-resolution GEO and L1B granules under `data/raw/new_study_2026/`, the Syria ADM0 boundary at `data/raw/boundaries/unzipped/syr_admin0.shp`, and the upstream V7 collocation and selected-swath inventory JSONs named by the scripts. (1) Run `scripts/analyze_a1_l1b_neighbor_pixel_forensics_oct17_20_v1.py` to create `A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.json`; this is the direct input to the fingerprint step. (2) Run `scripts/analyze_a1_l1b_source_geometry_fingerprint_oct17_20_v1.py` to generate the 452-cell geometry-fingerprint JSON/CSV/Markdown. (3) Run `scripts/analyze_a1_l1b_selected_vs_nearest_center_oct17_20_v1.py` to compare identified source pixels with the V7 nearest-centre proxy. (4) Run `scripts/match_a1_l1b_geometry_for_case_control_sample_oct17_20_v1.py` only for the separate 452-case/452-control geometry-matched sample; it also consumes the fingerprint JSON from step 2. The public Git repository excludes the raw granules, boundary and generated evidence JSONs, so a public clone alone cannot execute this chain without separately obtaining those inputs. Evidence: `A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.json`, `A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.json` and `A1_L1B_SELECTED_VS_NEAREST_CENTER_OCT17_20_V1.json`.

The independent public MVCM CLDMSK comparison covers 452 tail cases, 452 matched controls and 13 verified public comparison granules. Aggregate clear/adjacency associations were observed, but they weakened or became inconsistent by platform/day and were not significant in the same-surface-only sensitivity. Within cases, the geometry-selected pixel was not significantly clearer or less cloud-adjacent than its nearest-centre alternative. Public MVCM CLDMSK is not the original A1-declared VNP35_L2/VJ135_L2 VCM input and is not treated as an equivalent substitute. The original VCM pointer set contains 39 unique references for 17–20 October; the earlier manifest held only 17, with 22 additional references outside it. The original mask lineage remains incomplete.

The focused regression set after these corrections passed **46 tests, 0 failures and 1 third-party deprecation warning**. The previously recorded full suite remains 963 passed, 0 failed, 0 errors and 16 warnings; it was not rerun after the final documentation-only update.

No raw input, production radiance, mask or correction factor was changed. No snow, dust or cross-platform correction is authorized.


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
