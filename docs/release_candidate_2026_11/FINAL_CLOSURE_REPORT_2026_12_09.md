# Final project-wide audit and closure report - 9 December 2026

> **Public repository scope:** this GitHub repository publishes source code and documentation only. The local `data/` and `outputs/` trees, raw NASA granules, generated tables, private evidence inventories and the local closure manifest are intentionally excluded by `.gitignore`. Paths to those artifacts in the reports identify the local evidence store; they are not files distributed in a public clone. No credentials or access tokens are included.


## 1. Executive disposition

**Project status: PARTIALLY_COMPLETE.** The project is substantially broader than the January 2023-May 2025 29-month monthly VIIRS series. The current local inventory covers separate monthly, daily, platform-comparison, snow, aerosol/dust, EarthCARE, provenance, spatial-context and publication-output studies. The work below updates the inventory and validates selected data and analysis paths; it does not convert the project into a single continuous time series or establish a causal calibration correction.

## 2. Full local project inventory

The latest recursive inventory (excluding .git and transient Python/test caches) records:

- Inventory v13 snapshot: 12,902 files / 25.77 GB; 3,245 raster-format files. One pre-existing .part remains in legacy data/raw/rasters (present in v10 and outside the October study); the October-study folder has zero partial downloads.
- 3,245 raster-format files across the project-wide scan.
- 99 study/evidence directories in the evidence-directory index.
- October 2026 study: 238 local files / 8.91 GB.
- October 2026 HDF5/NetCDF integrity v11: 170/170 files opened successfully and SHA-256 recorded; zero open failures.

Authoritative inventory: project_wide_inventory_2026_12_09_v13.json and .md.
Integrity register: new_study_2026_hdf5_integrity_2026_12_09_v13.json.
Study index: docs/PROJECT_STUDY_REGISTER_2026_12_09.md.

## 3. Study streams and their actual coverage

### 3.1 Historical monthly Black Marble

- January 2023-May 2025: 29 months.
- 58 Suomi-NPP VNP46A3 HDF5 source granules.
- 58 polygon-complete NOAA-20 Syria subsets retained as NPZ arrays, with provenance and hashes.
- Exact Syria ADM1 comparison: 31,038,816 pixel-month positions, 31,037,777 valid pairs and 30,719,216 strict QA0/common-Land-Water pairs.
- NOAA-20 minus Suomi-NPP mean: -0.0755568 nW/(cm^2 sr); MAE 0.1695945; RMSE 5.8747124. This residual is non-uniform; no correction factor is validated.
- The older 66.79-million-pair / -0.1368 statistic is from a wider bounding window and must not be described as Syria-only.
- National indicator tables have differing actual coverage: some 17 months, some 12 months. They must not be presented as complete 29-month tables.

### 3.2 October 2026 daily and monthly VIIRS study

- Monthly VNP46A3/VJ146A3: 4 files.
- Daily A1, 1-8 October: 32 files.
- Daily A2, 1-8 October: 32 files.
- Daily A1, 17-20 October: 16 files.
- Original L1B DNB source swaths: 39 locally acquired files passed integrity checks; exact A1 pointer coverage is partial (17/49 VJ102DNB and 22/58 VNP02DNB references present locally).
- Full-resolution VNP03DNB/VJ103DNB geolocation swaths: 17 acquired files passed SHA-256 and HDF5 checks; pointer-level coverage across all 12 A1 dates is partial (8/49 VJ103DNB and 9/58 VNP03DNB references present locally).
- Moderate-resolution VNP03MOD/VJ103MOD geolocation swaths: 17 acquired files passed SHA-256 and HDF5 checks; pointer-level coverage is partial (8/49 VJ103MOD and 9/58 VNP03MOD references present locally).
- All 170 HDF5/NetCDF files in the October study passed open checks and have recorded SHA-256 values.
- These are discontinuous windows, not a continuous 1-20 October daily series. A2 coverage is only 1-8 October.

### 3.3 October A1-to-L1B source-grid diagnostic

- 16 A1 granules, 31 A1-to-swath uses and 17 selected full-resolution geolocation swaths.
- 2,625,283 raw source pixels mapped to 2,603,262 unique A1 grid cells inside the exact Syria ADM0 polygon.
- HDFEOS 15-arc-second lat/lon vectors were treated as upper/left grid-edge coordinates; source pixels were binned by those edges and A1 cell centres offset half a cell south/east.
- For the L1B QA0 matched population, 99.484% of pairs differ by no more than 0.0001 nW/(cm^2 sr), and 99.983% by no more than 1.0.
- The error tail remains material: p99.9 absolute error 0.411; maximum 303.745 nW/(cm^2 sr). The high-accuracy bulk must not hide this tail.
- This is within-platform source-radiance lineage evidence for four days. It does not establish cross-platform calibration equivalence or justify a correction factor. The L2G within-swath pixel-selection algorithm is not fully proven by the Granule pointer alone.

Evidence: outputs/new_study_2026/A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V7.json and matching .md. Reproduction script: scripts/analyze_a1_l1b_to_a1_grid_collocation_oct17_20_v7.py.

### Geometry-fingerprinted source-pixel reconstruction of the V7 residual tail

The 452 A1 cells whose V7 nearest-centre residual exceeded 1 nW/(cm^2 sr) were re-examined using eight A1/L1B geometry fields: Sensor_Zenith, Sensor_Azimuth, Solar_Zenith, Solar_Azimuth, Lunar_Zenith, Lunar_Azimuth, Moon_Phase_Angle and Moon_Illumination_Fraction. Matching those fields to the exact L1B source swath named by the A1 DNB pointer produced one unique source-pixel match for all 452 cells (452/452; no ambiguous or unmatched cases) within the original 3x3-cell / 1,000 m search window.

A subsequent full-swath specificity audit tested the same eight-field fingerprints against every eligible pixel in each of the 21 referenced L1B/GEO source-swath groups, without the 3x3-cell or 1,000 m spatial restriction. Eligible pixels required finite in-range geolocation, GEO quality flag 0, L1B DNB QA 0, and non-fill values in all eight geometry fields; each group contained approximately 13.0-13.13 million eligible pixels. At the native packed-value tolerance of 0.5 raw units, all 452 targets had exactly one full-swath match, and that match was the same raw GEO row/column selected by the original local search (452/452). This establishes empirical full-swath uniqueness at native stored precision for these source swaths; it does not prove the internal L2G selection rule.

The eight fields are not eight statistically independent observations. All are stored as int16 with scale_factor 0.01; 0.5 raw units therefore enforces exact equality of packed values. Relaxing the tolerance to 1 raw unit (0.01 degrees for angular fields and 0.01 percentage point for Moon_Illumination_Fraction) produced multiple full-swath candidates for 36/452 targets; at 2 raw units, 348/452 were multiple; at 5 raw units, 450/452 were multiple. In a fixed, evenly spaced 32-target leave-one-field-out sensitivity sample, omitting Sensor_Azimuth produced multiple candidates for 11/32 targets, while omitting any one of the other seven fields left all 32 unique. This indicates redundancy among the geometry fields and particular discriminating value in Sensor_Azimuth in that sample; it is not an exhaustive field-importance analysis. A same-day, same-platform alternate-swath negative control was then run on a complete set of all 452 residual-tail targets. Each target was compared against every available local GEO swath from the same UTC date and platform except its true source swath; each alternate GEO was paired to its L1B file by product/date/HHMM. This yielded 14 alternate swaths and 528 target-control comparisons, with approximately 13.0-13.13 million eligible QA0/non-fill pixels per swath. At exact equality of all eight native packed geometry values (zero raw-unit tolerance), there were 0 false matches in 528 comparisons. This is a useful falsification result for the fixed sample and local inventory, not a universal false-match probability; only alternate swaths available in the local Oct 17-20 inventory were tested.

The reproducible audit is `scripts/audit_a1_l1b_geometry_fingerprint_negative_controls_oct17_20.py`; its machine-readable result and per-input SHA-256 inventory are in `docs/release_candidate_2026_11/evidence/A1_L1B_GEOMETRY_NEGATIVE_CONTROL_OCT17_20.json`, with a readable summary beside it. Accordingly, describe the combined evidence as a native-precision, full-swath geometry fingerprint with strong empirical source-pixel lineage and a clean, bounded alternate-swath negative control, not as eight independent confirmations or proof of the L2G algorithm.


The geometry-identified L1B radiance agrees with A1 within 1e-4 nW/(cm^2 sr) for 449/452 cells. The remaining three identified L1B values are negative while the corresponding A1 values are zero; after applying a non-negative floor for this diagnostic comparison, all 452 agree within 1e-4, with a maximum absolute difference of 6.26e-6. The floor is consistent with the product's non-negative valid range, but the internal clipping operation is not explicitly documented in the available User Guide and remains an inference.

The geometry-identified source pixel differs from the V7 nearest-centre proxy in all 452 cells. Its geolocation centre falls in the same A1 cell for 205 cases and in an adjacent A1 cell for 247. It is farther from the A1 cell centre than the nearest-centre proxy in 402 cases and closer in 50; its sensor zenith is lower/equal/higher in 190/23/239 cases. This explains why a nearest-centre proxy can produce large residuals even when the geometry-identified source radiance agrees with A1. It does not reconstruct the full L2G selection ranking: the NPP_PTDN intermediate pointer was not available, and these results do not prove the exact cloud/quality/geometry decision logic. No radiance correction or production-data change is justified.

Prerequisites: the verified 17-20 October 2026 A1, full-resolution GEO and L1B granules under `data/raw/new_study_2026/`, the Syria ADM0 boundary at `data/raw/boundaries/unzipped/syr_admin0.shp`, and the upstream V7 collocation and selected-swath inventory JSONs named by the scripts. (1) Run `scripts/analyze_a1_l1b_neighbor_pixel_forensics_oct17_20_v1.py` to create `A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.json`; this is the direct input to the fingerprint step. (2) Run `scripts/analyze_a1_l1b_source_geometry_fingerprint_oct17_20_v1.py` to generate the 452-cell geometry-fingerprint JSON/CSV/Markdown. (3) Run `scripts/analyze_a1_l1b_selected_vs_nearest_center_oct17_20_v1.py` to compare identified source pixels with the V7 nearest-centre proxy. (4) Run `scripts/match_a1_l1b_geometry_for_case_control_sample_oct17_20_v1.py` only for the separate 452-case/452-control geometry-matched sample; it also consumes the fingerprint JSON from step 2. The public Git repository excludes the raw granules, boundary and generated evidence JSONs, so a public clone alone cannot execute this chain without separately obtaining those inputs. Evidence: `A1_L1B_NEIGHBOR_PIXEL_MATCH_FORENSICS_OCT17_20_V1.json`, `A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.json` and `A1_L1B_SELECTED_VS_NEAREST_CENTER_OCT17_20_V1.json`.

### 3.4 Snow and cryosphere studies

- 2,646 MOD10A1F daily HDF4 files.
- 29 MOD10CM monthly files.
- 120 NOAA IMS files.
- Sentinel-2 event cross-checks, GHCN-D/ISD and SYNOP snow/ice semantics work, and selected VIIRS snow-event residual studies are retained.
- The 29-month spatial snow screen shows associations that vary with brightness stratification and sampling. Snow exposure is not ground truth; no causal platform effect or snow correction is established.

### 3.5 Aerosol and dust studies

- 232 systematic MCD19A2 C6.1 granules plus two pilot granules.
- AERONET SDA Level 2.0 regional observations from 16 sites; none is inside Syria.
- Two event-specific MERRA-2 subsets; there is no continuous monthly MERRA-2 archive covering the full project period.
- MAIAC/AOD and dust-model screens, EarthCARE ATLID/ATL_AER pilots and profile comparisons.
- The AERONET v2 interim reprocessing masks six -999 coarse-AOD sentinel values as missing; corrected summary has zero negative coarse-AOD values after masking. Use the corrected v2 interim CSV/summary, not the older acquisition-stage raw CSV.
- MCD19A2 algorithmic dust labels and MERRA-2 model reanalysis are contextual evidence, not Syrian ground truth. EarthCARE dust classifications are exploratory and have temporal/spatial limitations. Dust causality for the nighttime VIIRS residual remains unresolved.

### 3.6 Ancillary spatial and contextual data

- GHSL: 10 TIFF tiles opened; only two intersect Syria, eight are outside the country.
- OSM: verified syria.gpkg has SHA-256 match, SQLite quick_check=ok and 20 layers. The separate JSON response is an HTML/XML error, not feature JSON; a zero-byte GeoPackage placeholder is not usable. Both are preserved as provenance and excluded from analysis.
- Other outputs include governorate/national indicators, PIP threshold sensitivity, LinkedIn-ready maps/visuals, and a September 2025 LAADS archive-listing study. They remain separate outputs with their own data lineage and coverage.

## 4. Repairs and audit updates applied

1. Corrected the project-wide raster classification so VNP03DNB, VJ103DNB, VNP03MOD and VJ103MOD geolocation swaths are classified as geolocation data, not unclassified or aerosol/dust data.
2. Rebuilt the project-wide inventory and expanded the October HDF5/NetCDF integrity register to 170 files, including the additional 17 VNP03MOD/VJ103MOD geolocation inputs.
3. Added regression tests for the 17 full-resolution and 17 MOD-resolution geolocation swaths, 39 L1B files, HDFEOS grid-edge registration, A1 output-mask screen and explicit VCM license gate.
4. Updated the project study register, October study README, project README, roadmap and reproducibility checkpoint to reflect the full study scope and actual acquisition windows.
5. Reconciled AERONET sentinel-value handling and recorded the corrected v2 interim output as authoritative.
6. Preserved raw source inputs, failed-response evidence and prior inventory snapshots. No raw VIIRS source file or production radiance output was modified, and no correction factor was applied.

## 5. Verification

- Full repository test suite after the MOD geolocation and cloud-mask-gate regression additions: 963 passed, 0 failed, 0 errors, 16 warnings in 114.54 seconds.
- The suite was run with PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 because the shared Python environment has a third-party plugin import issue. The 16 warnings are existing third-party deprecations and legacy invalid-escape SyntaxWarnings.
- Focused inventory, source-collocation and AERONET tests: 19 passed.
- Focused A1 pointer inventory, public CLDMSK acquisition, geometry-matched controls, pixel collocation and sensitivity tests: 11 passed; new scripts also passed Ruff and py_compile.
- New inventory, source-collocation, MOD geolocation, A1 output-mask and focused regression-test files pass Ruff checks and Python compilation.
- Repository-wide Ruff remains non-clean: 404 findings; 62 files require formatting. This is recorded as a remaining maintenance backlog, not hidden by the passing tests.
- The shared Python environment has 11 dependency conflicts in unrelated installed applications; clean-environment installation and full end-to-end reproduction remain unproven.

## 6. Open release gates

- Exact PGE556 2.0.5 sub-build suffix remains unconfirmed in available metadata.
- The corrected A1 pointer inventory identifies 39 unique original VCM files (22 VNP35_L2 and 17 VJ135_L2) for 17-20 October; the earlier manifest contained only 17 entries (8+9), leaving 22 referenced VCM files outside the manifest. Direct original-mask attribution remains blocked.
- Cause of the non-uniform NOAA-20/Suomi-NPP platform residual remains unresolved.
- Independent snow and dust ground validation remains incomplete.
- October daily acquisition windows remain discontinuous; no long-term trend claim is supported by this study.
- The L1B-to-A1 comparison is a four-day source-lineage diagnostic with a documented long error tail, not a complete L2G pixel-selection proof.
- The 17 VCM files in the earlier manifest remain license-gated (8 VJ135_L2 and 9 VNP35_L2), while the full A1 pointer inventory identifies 22 additional unique VCM references not represented there. LAADS metadata probes do not resolve these original shortnames as current public products. No original VCM file was downloaded and no license was accepted.
- Repository-wide Ruff cleanup and a clean, reproducible environment remain outstanding.

**Final disposition:** retain PARTIALLY_COMPLETE. The project is not limited to 29 months, and its multiple studies and outputs are now indexed together. It is not scientifically justified to declare platform harmonization complete, assign a universal correction, or claim ministry/operational approval.



## 7. Closure artifact manifest

The local authoritative manifest advanced to v456 on 9 December 2026: 5,229/5,229 entries verified, zero missing files, zero hash mismatches, and a valid SHA-256 sidecar. The v456 manifest and its closure_status.json pointer are part of the private local evidence store and are intentionally excluded from this public source repository; they are not implied to be present in a public clone.


## 8. Follow-up acquisition: MOD geolocation and cloud-mask gate (9 December 2026)

- Acquired the 17 MOD-resolution geolocation granules referenced by the 17-20 October A1 source-swath mapping: 8 VJ103MOD (JPSS-1 / NOAA-20 family) and 9 VNP03MOD (Suomi-NPP). Total verified bytes: 937,584,313.
- Independent verification passed 17/17: SHA-256 matches the acquisition manifest, expected file size, HDF5 open, latitude/longitude/quality/land-water datasets present with matching shapes, and DNB-to-MOD granule filename crosswalk. No partial files remain.
- All 17 files report PGEVersion 3.0.34 and processing_version v3.0.0. Their source metadata records distinct platform-specific calibration/geolocation LUT names; equal PGE version does not imply identical LUT or calibration.
- The earlier 17-file VCM manifest (73,208,693 expected bytes) was not a complete representation of A1 pointer lineage: the corrected pointer audit finds 39 unique VCM references for 17-20 October. The 22 additional references were not in that manifest. The old 17 remain LICENSE_REQUIRED; no file is treated as corrupted or missing, and no license acceptance was performed.
- A separate descriptive screen extracted the A1 output field QF_Cloud_Mask for the 452-cell residual-tail sample: 435 confident-clear, 3 probably-clear and 14 confident-cloudy; quality classes were 346 medium and 106 high. Snow/ice bit was set in 1 row, cirrus in 8 and shadow in 0.
- The A1 QF_Cloud_Mask screen is the A1 gridded output mask, not the original upstream VCM mask consumed during L2G. A separate public MVCM CLDMSK comparison now has 452 matched controls and 1,808 selected/nearest-centre pixel collocations. It shows aggregate clear/adjacency associations but no significant selected-vs-nearest-centre difference within cases; it is not evidence that cloud screening caused the L2G source-pixel choice.
- Evidence: outputs/new_study_2026/A1_UPSTREAM_GEOLOCATION_VERIFICATION_OCT17_20_V1.json; outputs/new_study_2026/A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.json; data/raw/new_study_2026/upstream_cloudmask_inputs/A1_CLOUDMASK_MOD_GEO_ACQUISITION_MANIFEST_OCT17_20.json.
- Release remains PARTIALLY_COMPLETE. No radiance correction or raw VIIRS modification was made.\n

## 9. A1 pointer coverage and independent public CLDMSK case-control follow-up

The HDF-EOS pointer parser was corrected for the distinct delimiters used by InputPointer, InputPointer_CM and InputPointer_L2G fields. Across 48 A1 granules and 1,417 pointer rows it identifies 1,067 unique referenced filenames. For 17-20 October, the original VCM pointer set contains 39 unique files (22 VNP35_L2 and 17 VJ135_L2); the earlier manifest covered only 17, leaving 22 unique references outside it. The same pointer inventory identifies 49 NPP_CMN, 49 NPP_PTDN and 98 NPP_DNBN radiance/angle intermediate references. The public LAADS product metadata endpoint does not resolve these intermediate shortnames; this is a catalog probe, not proof that no alternate archive exists.

Thirteen public Collection 2 MVCM CLDMSK granules were acquired for the 13 source swaths represented in the 452-row geometry-fingerprinted tail sample. All 13 files (673,317,282 bytes) passed SHA-256 and HDF5/NetCDF open checks. Their metadata identifies MOD-resolution inputs (VNP02MOD/VNP03MOD or VJ102MOD/VJ103MOD), not the A1-declared VNP35_L2/VJ135_L2 source mask. The public CLDMSK product is an independent comparison layer and is not substituted for the original VCM.

A matched sample was built with 452 tail cases and 452 controls from the same A1 granule, L1B source swath and broad A1-radiance bin. Controls had nearest-centre absolute residual <=0.1 nW/(cm^2 sr) and were at least 1 km from their case. All 904 rows obtained a unique eight-field geometry match and zero-floored radiance agreement <=1e-4 nW/(cm^2 sr). Both the geometry-selected and nearest-centre source pixels were mapped to the independent CLDMSK grid: 1,808/1,808 locations were within 1 km, and the decoded cloud-confidence field matched Integer_Cloud_Mask at all 1,808 points.

The aggregate case/control clear and adjacency associations were statistically detectable, but not robust across individual platform/day strata and not significant in the 309-pair same-surface-only sensitivity. Within the 452 cases, the geometry-selected source pixel was not significantly clearer or less cloud-adjacent than the nearest-centre alternative. Therefore the independent public mask does not establish that cloud screening drove the L2G pixel-selection rule. No snow/ice or ancillary snow-map flags were positive in the 904 geometry-selected sample pixels; this is sample-specific and does not replace the 29-month IMS/MOD10A1F snow audit.

The public MVCM Cloud_Mask fields used here do not provide a dust-specific flag. NOAA VIIRS aerosol-detection EDR is daytime-only and cannot provide a same-time dust mask for these nighttime DNB observations. Same-pass dust attribution remains unresolved. No correction factor was applied, and no production data were changed.

Reproduction report: outputs/new_study_2026/A1_PUBLIC_CLDMSK_CASE_CONTROL_INTERPRETATION_OCT17_20_V1.md. Sensitivity JSON, 1,808-row pixel detail CSV, 904-row pair CSV, acquisition manifest, pointer inventory and all scripts are retained under outputs/new_study_2026, data/raw/new_study_2026 and scripts.


## 10. Full A1 upstream pointer coverage across the 12 acquisition dates

A corrected exact-filename audit was run against all 48 local A1 granules for 1-8 and 17-20 October: 1,417 pointer rows and 1,067 unique filenames across 14 attribute/product-family groupings. It confirms that the October study is not yet a complete A1 upstream acquisition, despite the integrity success of the files already downloaded.

| Product family | Unique references | Exact local matches | Missing locally |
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

The 39 local L1B files are integrity-verified but do not cover every unique InputPointer DNB granule across the 12 dates. The same applies to the 17 full-resolution and 17 MOD-resolution geolocation files: the files acquired are sound, but the exact-name pointer inventory shows only partial coverage. Missing local files are not assumed unavailable from all archives.

Across the full 12-date window, A1 references 58 VNP35_L2 and 49 VJ135_L2 unique original VCM granules. The 17-20 October subset contains 22 VNP35_L2 and 17 VJ135_L2 (39 unique files); the earlier 17-file manifest was incomplete. No original VCM, NPP_CMN, NPP_PTDN or NPP_DNBN intermediates are local. The 13 public CLDMSK files are independent MVCM comparison inputs and cannot substitute for these A1-declared source products.

The pointer coverage artifacts are retained in outputs/new_study_2026/A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.* with reproduction script scripts/audit_a1_upstream_pointer_local_coverage_oct01_20_v1.py and test tests/test_a1_upstream_pointer_local_coverage_oct01_20_v1.py. The project remains PARTIALLY_COMPLETE; no correction factor or production-data change was made.


## 11. Final 9 December regression and publication checkpoint

After the closure documentation and manifest-pointer regression correction, the focused A1/L1B, public CLDMSK, geolocation, platform-bias, project-inventory and closure-documentation set passed **46 tests, 0 failures**, with one third-party dateutil deprecation warning. The regression test now follows the authoritative manifest pointer instead of pinning a historical version number. This targeted run does not replace the separately recorded full-suite checkpoint of **963 passed, 0 failed, 0 errors and 16 warnings**; the full suite was not rerun after the final documentation-only correction.

The local v456 artifact manifest independently verified 5,229 entries with zero missing paths and zero hash mismatches. It is not included in this public source-only repository because its contents inventory local/private evidence and generated outputs.

**Public-clone test result:** the clean source-only worktree completed the full test suite with **434 passed, 531 skipped, 0 failed and 16 warnings** in 47.80 seconds. Evidence-backed modules skip explicitly when their private input/evidence paths are absent; the same hook is inactive in the private project workspace. The latest hosted GitHub Actions run [48371036536](https://github.com/fahad0samara/Syrian-Nighttime-Lights-Monitoring/actions/runs/48371036536) also passed the hash-locked install, `pip check`, exact dependency comparison (**68/68**) and public-clone tests (**434 passed, 531 skipped, 0 failed, 15 warnings** in 13.73 seconds). The 39 newly published Python files pass targeted Ruff check and Ruff format.

**Public-clone limitation:** the October 2026 evidence-dependent tests are marked to skip when the local `data/raw/new_study_2026` and `outputs/new_study_2026` trees are absent. A public clone therefore cannot reproduce the private-data numerical results from source code alone. Reproduction requires the registered input granules, Syria boundary, acquisition manifests and output/evidence files retained in the local project.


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
