# Current reproducibility and release checkpoint — 12 December 2026

Historical checkpoint retained for audit trail: Authoritative closure checkpoint - 9 December 2026 (superseded by this 12 December 2026 decision).

**Project closure: CLOSED_WITH_LIMITATIONS. Scientific release: PARTIALLY_COMPLETE.** The latest full repository suite passed 977 tests (0 failures/errors; 16 warnings) on 10 December; the focused closure/documentation suite passed 19/19 on 12 December. This verifies the current shared workstation interpreter, not a clean deployment environment. The project has no canonical dependency specification/lockfile; the static audit found 17 external import roots and 37 transitive packages, while pip check reported 11 shared-environment conflicts, no cached wheels were available, and only about 360 MB of disk space remained. A clean install was not attempted because it would require package downloads and risk the 1.5 GiB safety floor.

The 58/58 paired monthly NOAA-20/Suomi-NPP metadata records expose PGE556 2.0.5 / ProcessVersion 002; NASA PCR VNP 25-001 confirms installation on 18 March 2025 and SNPP monthly reprocessing, but neither PCR nor granule metadata maps the tested 2.0.5-0/-1 sub-build to individual granules. The Issue 871 downstream chain is now verified: 104/104 A2 and 4/4 A3 DAS records retrieved, all 92 A1 issue-window granules named by the August/September monthly A3 composites, and 4/4 local A3 HDF InputPointer sets match DAS exactly. Their 210 linked SDR records include 146 older-LUT and 64 later-LUT references; per-pixel radiometric impact remains unquantified. The platform residual's physical cause is closed as not identifiable from the current archive. Historical audit entries below are dated evidence snapshots; older OPEN labels are not current where the 12 December closure reconciliation explicitly supersedes them.

- **Project-wide inventory:** v13 inventory snapshot: 12,902 files / 25.77 GB; 3,245 raster-format files. One pre-existing .part remains in legacy data/raw/rasters (already present in v10 and outside the October study); the October study has zero partial downloads. The 29-month archive is not the whole project.
- **Historical monthly Black Marble:** January 2023-May 2025; 58 Suomi-NPP VNP46A3 HDF5 granules and 58 polygon-complete NOAA-20 Syria NPZ subsets. National indicators retain their actual 17- or 12-month coverage labels; they are not complete 29-month tables.
- **October 2026 study:** 238 raw local files / 8.91 GB; 170 HDF5/NetCDF files have SHA-256 records and passed open checks. This includes 39 L1B DNB swaths, 17 full-resolution DNB geolocation swaths, 17 MOD-resolution geolocation swaths and 13 independent public CLDMSK comparison granules. The A1 pointer audit finds 39 unique original VCM files (22 VNP35_L2, 17 VJ135_L2); the earlier manifest contained only 17. Daily windows remain discontinuous: A1 on 1-8 and 17-20 October; A2 on 1-8 October only.
- **A1-to-L1B source-grid diagnostic:** 16 A1 granules, 31 A1-to-swath uses and 2,603,262 unique Syria grid cells. 99.484% of QA0 matched radiance pairs differ by at most 0.0001 nW/(cm^2 sr); p99.9 is 0.411 and the maximum is 303.745. The high-accuracy bulk and long outlier tail must both be reported. This is within-platform source-lineage evidence, not cross-platform calibration validation.
- **A1 source-pixel / cloud-mask follow-up:** 452 geometry-fingerprinted tail cases and 452 matched controls have unique eight-field source-geometry matches; 13 independent public CLDMSK swaths map 1,808 selected/nearest-centre pixels. Aggregate clear/adjacency associations do not translate into a selected-vs-nearest-centre difference within cases; this is not the original VCM.
- **Platform comparison:** exact Syria ADM1 footprint: 31,038,816 pixel-month positions, 31,037,777 valid pairs and 30,719,216 strict QA0/common-LWM pairs. NOAA-20 minus Suomi-NPP mean is -0.0755568 nW/(cm^2 sr); MAE 0.1695945; RMSE 5.8747124. Bias is non-uniform; no correction is validated.
- **Snow / cryosphere:** MOD10A1F, MOD10CM, NOAA IMS, Sentinel-2, GHCN-D/ISD, SYNOP and selected VIIRS event residual studies are catalogued. Associations remain descriptive; no snow correction or causal attribution is supported.
- **Aerosol / dust:** MCD19A2, regional AERONET SDA, event-specific MERRA-2, MAIAC and EarthCARE ATLID/ATL_AER evidence are catalogued. AERONET sentinel values are masked in the corrected v2 interim output. These sources do not establish Syrian ground-truth dust causality.
- **Processing provenance:** PGE/LUT/Issue 871, source-granule crosswalks, daily/monthly metadata, and the 2025 three-platform A2 pilot remain separate evidence streams. The exact monthly PGE556 2.0.5 sub-build is not exposed by available metadata.
- **PIP:** retain all nine thresholds as sensitivity scenarios; do not designate a universal lit/urban cutoff. Percentages are pixel-count shares, not population or area shares.
- **Verification:** full repository suite after the 10 December inventory reconciliation and documentation synchronization: 977 passed, 0 failed, 0 errors, 16 warnings in 135.74 seconds. Repository-wide Ruff: 404 existing findings; 62 files still require formatting. The new inventory, geolocation, output-mask and regression files pass targeted Ruff and compilation checks.
- **Release limitations:** platform-bias cause, exact PGE556 sub-build provenance, original VCM/NPP_PTDN-to-L2G pixel-selection linkage and same-time nighttime dust validation remain unresolved. The snow association is documented by the 29-month IMS/MOD10A1F audit but does not justify a correction factor. The old VCM manifest covers only 17 of 39 unique references; no original VCM substitute was downloaded or accepted. No cross-platform, snow or dust correction factor is applied; ministry approval and operational readiness are not established.

## Project-wide inventory and study register - 9 December 2026

Full project-wide closure report: data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_09.md.




A recursive inventory covers data, outputs, scratch, docs, scripts and tests (excluding .git and transient Python/test caches). The v13 inventory snapshot records **12,902 files / 25.77 GB**, including **3,245 raster-format files**. It is a read-only project-wide recount and includes the 13 new public CLDMSK comparison granules. One pre-existing partial file remains in legacy data/raw/rasters; it was already present in v10 and is outside the October study. The October-study folder has zero partial downloads. The machine-readable inventory is data/readiness/project_closure_2026_11/project_wide_inventory_2026_12_09_v13.json; the readable report is the matching .md.

The project contains multiple separate study streams:
- **Historical monthly Black Marble:** January 2023?May 2025, 29 months; 58 Suomi-NPP VNP46A3 source granules and 58 polygon-complete NOAA-20 OPeNDAP Syria subsets (NPZ arrays), plus governorate and national indicators with explicitly different month coverage.
- **October 2026 new study:** 238 raw local files / 8.91 GB across daily VIIRS A1/A2 windows, monthly VNP46A3/VJ146A3, L1B DNB swaths, full-resolution and MOD-resolution geolocation, GHSL built-up tiles, OSM context and boundaries. All **170 HDF5/NetCDF files** have computed SHA-256 values and passed HDF5 open checks, including 39 L1B DNB swaths, 17 full-resolution DNB geolocation swaths and 17 MOD-resolution VJ103MOD/VNP03MOD geolocation files. Daily A1/A2 coverage remains discontinuous and must be described separately. Integrity evidence: data/readiness/project_closure_2026_11/new_study_2026_hdf5_integrity_2026_12_09_v13.json. The original VCM pointer audit finds 39 unique files (22 VNP35_L2 and 17 VJ135_L2); the earlier manifest covers only 17, and no original VCM files were downloaded.
- **A1-to-L1B source-grid diagnostic (17-20 October):** 16 A1 granules, 31 A1-to-swath uses, 17 full-resolution geolocation swaths and 2,603,262 unique Syria grid cells. 99.484% of QA0 matched radiance pairs differ by at most 0.0001 nW/(cm^2 sr), but p99.9 is 0.411 and the maximum is 303.745; this is source-lineage evidence, not cross-platform calibration validation. No correction factor is justified.
- **Snow references:** 2,646 MOD10A1F daily files, 29 MOD10CM monthly files, 120 NOAA IMS files, Sentinel-2 event cross-checks, GHCN-D/ISD and SYNOP snow/ice semantics work, plus VIIRS snow-event residual studies for selected 2024/2025 dates.
- **Aerosol/dust references:** 232 systematic MCD19A2 C6.1 granules plus two pilot granules; regional AERONET SDA Level 2.0 observations from 16 sites (none inside Syria); two event-specific MERRA-2 subsets; EarthCARE ATLID/ATL_AER pilots and profile comparisons. These sources have different spatial, temporal and physical meanings; none alone establishes dust causality for the nighttime platform residual.
- **Platform and processing comparisons:** 29-month NOAA-20/Suomi-NPP Syria polygon comparison, daily three-platform A2 pilot, daily A1/A2 event comparisons, LUT/PGE provenance crosswalks, Issue 871 and PCR lineage work.
- **Additional outputs:** 473 files in outputs/new_study_2026, alongside LinkedIn visuals and a September 2025 LAADS archive-listing study.

The 29-month archive is therefore one major study within a larger project, not the entire project. No combined 20- or 30-year harmonized series is claimed. Older inventories remain historical snapshots; inventory v13 is the current post-acquisition snapshot and supersedes v10 for live project and October-study counts. Raw source files were preserved; all 39 selected L1B swaths, 17 full-resolution DNB geolocation swaths and 17 MOD-resolution geolocation files are verified.

## Release disposition

The project remains PARTIALLY_COMPLETE because exact PGE556 sub-build provenance, independent snow/dust validation and causal platform-bias attribution remain unresolved. Publish only as a qualified research/release candidate. Do not claim validated cross-platform harmonization, causal dust/snow attribution, ministry approval or operational readiness. Do not apply a cross-platform, snow or dust correction. Earlier no-overlap / no-NOAA-20 statements in this document are historical checkpoints, not current status.

---
# Reproducibility and Audit SOP â€” Release Candidate (2026-11)

### 7 December 2026 closure checkpoint

- MERRA-2 acquisition scope clarification (7 December 2026): one event-specific daily M2T1NXAER.5.12.4 granule for 2025-04-07 was queried through authenticated Earthdata Cloud DAP4 for three Syria-bounded variables only. This does not mean the monthly aerosol series or CAMS EAC4 archive was acquired; the systematic multi-event dust-validation gate remains open. See data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/.

- Full repository suite: **958 passed, 0 failed, 0 errors**, 16 warnings in 144.50 seconds. The focused snow-residual/source-inventory suite passed **17/17**. Repository-wide Ruff remains non-clean: 404 lint findings and 62 files requiring formatting. The eight closure-manifest finalizer scripts pass focused Ruff check, Ruff format check and Python compilation.
- Daily VIIRS snow-event residual analysis: three event slices (9 February 2024, 8 February 2025 pre-validity boundary, and late-validity-day sensitivity), 29 input artifacts and 123,302 cell-level IMS residual records. Unadjusted A1 snow-minus-clear cell residuals are negative in all three slices, but the contrast changes after baseline-radiance stratification: 5/5 brightness bins are positive in each pre-boundary event; the late 2025 sensitivity has 3 positive and 2 negative bins, with 4/5 confidence intervals crossing zero. A2 contrasts are inconsistent. A snow-specific platform effect is not established; no snow correction was applied.
- The refreshed read-only source inventory records **3,010 raster files** across the scanned roots, including 6 VJ146A1, 6 VJ146A2, 16 VNP46A1 and 8 VNP46A2 granules. The inventory is a bounded local-file scan, not ground truth or proof that no other external reference exists.
- Evidence: data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/ and data/readiness/project_closure_2026_11/independent_validation_source_inventory_2026_12_06_v1/. Reproduction scripts and focused tests are recorded in the evidence directories.
- Local VNP46A3 HDF5 metadata inventory: 58/58 files across 29 months expose SUOMI-NPP, PGE556 and PGEVersion 2.0.5; production timestamps span 2025-04-29 to 2026-03-05, all after PCR 25-001 effective date 2025-03-18. Metadata does not expose the 2.0.5-0 versus 2.0.5-1 suffix; use of the land-water-mask fix is therefore unconfirmed. Evidence: data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07/.
- Event-specific MERRA-2 cross-check for 7 April 2025: authenticated Earthdata Cloud OPeNDAP DAP4 subsets of DUEXTTAU, DUCMASS and DUSMASS; 59 grid-cell centres inside Syria. At 06:30 UTC (15 minutes before the MAIAC 06:45 orbit), Syria area-weighted DUEXTTAU was 0.4168; daily mean 0.4000; maximum hourly mean 0.5575. DUCMASS was 7.204e-4 kg m-2 and DUSMASS 3.229e-7 kg m-3 at 06:30. This strengthens the event-specific regional dust hypothesis alongside AERONET coarse-mode AOD500=0.4308, but MERRA-2 is model reanalysis, AERONET is outside Syria, and neither establishes causality for the 29-month cross-platform bias. No correction applied. Evidence: data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/
- Expanded MCD19A2 C6.1 Syria screen: 116 sampled 8-day periods (four per month), 232 granules and 88,042,338 pixel-orbit records. Strict clear-land best-quality dust-model labels total 18,283 (0.056%). The 7 April 2025 period contributes 13,212 labels (72.3%); the four largest periods contribute 94.0%, and Rural Damascus plus Homs account for 81.6%. All 13,212 labels on 7 April occur in one daytime orbit at 06:45 UTC. A same-day AERONET overpass match at Tel Aviv University (100.6 km outside Syria; 7.43-minute offset) has coarse-mode AOD500=0.4308, while the matched MAIAC pixel is background model, not dust. This is regional coarse-aerosol context, not chemical dust ground truth or direct validation of Syrian dust labels. The dust-residual gate remains open; no correction was applied. Evidence: data/readiness/project_closure_2026_11/mcd19a2_syria_116date_dust_model_screen_2023_2025_20261207/ and data/readiness/project_closure_2026_11/mcd19a2_syria_116date_dust_event_concentration_20261207/
- Raw inputs and production outputs were not modified. Release remains PARTIALLY_COMPLETE; calibration-LUT provenance and independent dust/snow validation gates remain open.


## Reproducing the complete Syria ADM1 spatial residual screen ? 6 December 2026

The complete source subset was acquired with:

```powershell
python scripts/acquire_noaa20_syria_monthly_polygon_subsets.py
```

This produces 58 NOAA-20 OPeNDAP array subsets for January 2023-May 2025, the two acquisition-time governorate masks, and a source inventory under `data/readiness/project_closure_2026_11/noaa20_syria_polygon_subsets_2023_01_2025_05_2026_12_05/`. It downloads no full granules and refuses to overwrite an existing output directory. The earlier `noaa20_syria_monthly_subsets_...` bounding-window set is incomplete for the northern h22v05 ADM1 edge and must not be used as the full-Syria spatial input.

The spatial audit was run with:

```powershell
python scripts/audit_noaa20_snpp_spatial_dust_snow_residual_20261206.py
```

The audit independently rasterizes the 14 ADM1 polygons on the exact VIIRS geographic windows, compares those masks with the acquisition-time mask files, and requires exactly 1,070,304 Syria pixel centers per month. It verifies all 58 NOAA-20 NPZ hashes, checks SNPP HDF5 sizes, rechecks all 232 matched MCD19A2 sample hashes against their sidecars, and records SHA-256 fingerprints for the 232 MOD10A1F sample files. Snow is sampled on four dates/month and requires at least two valid direct observations per pixel. The versioned output is `data/readiness/project_closure_2026_11/noaa20_snpp_spatial_dust_snow_residual_2026_12_06_adm1_complete/`. Both scripts refuse to overwrite existing evidence; use a fresh working copy or a deliberately new versioned output path for a rerun.

MERRA-2 GES DISC access requires pre-authorizing the `NASA GESDISC DATA ARCHIVE` application in Earthdata Login: **Applications ? Authorized Apps ? Approve More Applications**, then search for the application and authorize it. See the [official Earthdata pre-authorization guide](https://urs.earthdata.nasa.gov/documentation/for_users/how_to_preauth_app). No MERRA-2 EULA was accepted and no MERRA-2 file was downloaded in this audit.


## Syria ADM1-complete spatial residual screen ? 6 December 2026

- Replaced the earlier bounding-window NOAA-20 subset for Syria-only spatial work with 58 polygon-complete OPeNDAP arrays covering 29 months. The independently rebuilt 14-governorate pixel-center mask matches the acquisition masks exactly: h21v05 837,282 pixels plus h22v05 233,022, total **1,070,304 Syria pixel centers per month** (31,038,816 pixel-months). All 58 NOAA-20 NPZ hashes verify.
- The earlier bounding-window subset omitted **13,487 northern h22v05 Syria pixel centers per month** (1.26% of the ADM1 mask). Its 66,816,000 positions remain historical bounding-window statistics, not complete Syria coverage. The old pilot outputs are retained with explicit supersession notes.
- The new spatial screen has 29 months/58 tile-month rows and **30,719,216 strict QA0 + common Land/Water residual pixel-month pairs** inside Syria. SNPP HDF5 sizes verify for 58/58 files; 232 MCD19A2 sample-file hashes were rechecked against their acquisition sidecars; 232 MOD10A1F sample-file SHA-256 fingerprints were recorded.
- Snow is co-sampled on four dates per month (116 dates total), and pixels need at least two valid direct observations. This classifies 23,918,553 pixel-month observations (77.86% of strict residual pairs), including 51,494 snow-positive observations. Within tile-month comparisons against zero-snow exposure show median bias deltas of -0.052 nW/cm^2/sr for occasional exposure (9/12 negative), -0.077 for recurrent exposure (24/26 negative), and -0.176 for frequent exposure (6/6 negative). This is a sparse spatial association, not causal proof or a full daily snow climatology.
- MCD19A2 spatial AOD/residual Spearman rho has median -0.047 across 58 tile-months (36 negative, 22 positive), a weak mixed association. Algorithmic dust-class comparison is sparse: only 11/58 tile-months have at least 30 dust cells; median dust-minus-non-dust bias is -0.0117 (7/11 negative, 4/11 positive). All 232 MCD19A2 granules have `ScienceQualityFlag=Not Investigated`; AOD is not dust-specific ground truth. 474 MCD19A2 1-km cells are shared across adjacent VIIRS tile windows, so summed tile-mapped record totals may include cross-tile duplicates.
- Independent dust/snow validation remains OPEN. MERRA-2 GES DISC token authentication succeeds, but its S3-credential endpoint redirects to Earthdata Login OAuth authorization for `NASA GESDISC DATA ARCHIVE`; no S3 credentials or MERRA-2 data were obtained and no EULA was accepted. EarthCARE ATLID orbit 01206D (14 August 2024) is acquired and integrity-verified; its in-country dust classifications remain a pilot signal, not independent ground validation. A read-only 2024 STAC/CMR screen found 30 nighttime EarthCARE tracks intersecting eastern governorates; the 11 August 2024 22:56 UTC candidate crosses Al-Hasakeh (116.9 km) and Deir-ez-Zor (155.8 km), with same-date SNPP/NOAA-20 daily VIIRS A1/A2 granules listed in CMR. The candidate HDF/VIIRS granules have not been downloaded and no profile/pixel/time collocation is established; nearby MAIAC dust context is 3 best-quality records on 7 August and 2 on 14 August in Deir-ez-Zor, not same-time validation. No radiance correction, raw VIIRS granule modification, or production-output change was made.


## 1. Scope

> EXECUTION SAFETY ? read before running any command. This document contains historical examples as well as current checks. Do not execute acquisition, download, production-processing, or rebuild commands as part of routine closure verification. They can access external services, consume credentials, create or replace derived files, or require separate license acceptance. In particular, do not run process_pilot_pipeline.py, any acquire_*.py script, or any script that writes fixed-path release/production outputs unless a separately approved, backed-up run plan exists. The separately authorized LAADS subset acquisition described in this checkpoint is complete. Do not infer permission for other services, new terms, or future acquisitions.

### Safe command tiers

1. Tier A ? non-production verification: PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q; targeted ruff check, ruff format --check, and compile checks on explicitly named source/test files; read-only inspection of existing CSV/GeoPackage/HDF5 files. Tests may create temporary test files, but are not production processing.
2. Tier B ? audit/build scripts that write evidence: these are NOT automatically safe or additive. Earlier static audits found multiple scripts writing directly to fixed CSV/JSON/Markdown paths using mode w, pandas to_csv, or Path.write_text, without an existing-file refusal. Examples include audit_project_monthly_inventory.py, audit_all_months_raw_raster_recalculation.py, audit_national_raw_raster_recalculation.py, audit_snow_covered_layer_29_months.py, audit_mask_rounding_semantics.py, audit_raw_granule_mask_integrity.py, audit_national_temporal_metric_consistency.py, audit_radiance_tail_influence.py, audit_quality_strata_temporal_stability.py, audit_temporal_quality_confounding.py, audit_jan2024_qa1_spatial_concentration.py, audit_jan2024_qa_snow_landwater_intersections.py, audit_release_candidate_temporal_coverage.py, audit_tile_boundary_spatial_integrity.py, audit_hdf_subdataset_georeferencing_mosaic_grid.py, and build_schema_harmonized_tables.py. Do not rerun these against the live workspace. A future rerun requires a separate working copy or an explicitly new versioned output directory and a verified backup. Importing some older scripts may execute top-level code; do not import them as a way to inspect them.
3. Tier C ? external acquisition or production processing: every acquire_*.py, process_pilot_pipeline.py, and any command that downloads data, uses .env/EARTHDATA_TOKEN, accepts terms, or writes historical production paths. DO NOT RUN without separate explicit approval and a verified backup/rollback plan.

The command lists below are a historical audit catalogue, not a single executable recipe. A script described as an audit may still write files. Inspect its output paths before running it. No clean-environment end-to-end rerun is claimed.

This SOP describes the audit tools added during the closure review. It does not claim that the historical processing pipeline can currently be rerun end-to-end from a clean environment.

## Current authoritative reproducibility checkpoint

- **Project closure:** CLOSED_WITH_LIMITATIONS (12 December 2026); scientific release status remains PARTIALLY_COMPLETE. The 29-month platform comparison, snow screen, dust screen and LAADS access inquiry are complete at the evidence available. The physical cause is closed as not identifiable from the current archive; no cross-platform/snow/dust correction is supported.
- **Monthly PGE556:** 58/58 paired NOAA-20/Suomi-NPP month-tile records expose PGE556 2.0.5 / NPP_PR46A3 2.0.0 / ProcessVersion 002. NASA PCR VNP 25-001 confirms installation on 18 March 2025 and SNPP monthly/yearly C2 reprocessing, but the public PCR and granule metadata do not identify 2.0.5-0 versus 2.0.5-1 per granule. No existing email confirms the suffix.
- **SNPP Issue 871:** the downstream InputPointer chain is now confirmed for the August/September 2024 monthly composites. Authenticated DAS retrieval succeeded for 104/104 A2 and 4/4 A3 granules; all 92 A1 issue-window granules are named by the monthly A3 products; 4/4 local A3 HDF InputPointer sets match DAS exactly. The 210 linked SDR records include 146 older-LUT v3.1.0.35_20240809 and 64 later-LUT v3.1.0.36_20240913 references. This establishes input identity, not per-pixel radiometric contribution or causal impact. NOAA-20 daily SDR source-LUT crosswalk separately resolves 52/52 references across eight sampled A1 tiles and 182 source LUT files.
- **Reproduction:** no canonical project dependency spec/lockfile; 11 shared-environment pip-check conflicts; no cached wheels; about 360 MB free. Clean isolated installation and end-to-end rerun were not attempted. The latest full suite is 977 passed (10 December); focused closure/documentation tests are 19/19 (12 December). This is not a clean deployment-environment claim.
- Current closure artifact manifest: data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_12_v467.json (5390/5390 entries verified; SHA-256 sidecar valid; v466 retained as parent checkpoint; pointer in closure_status.json).

- **Sentinel-2 / IMS snow cross-check (2025 event):** `python scripts/audit_sentinel2_ims_snow_crosscheck_20250207_20261206.py` reproduces the selected 2025-02-07 IMS event. Sentinel-2 covers 101/152 Syrian IMS snow-cell centres; 1,871,639 pixels are SCL class 11 and 1,478,433 also meet NDSI >= 0.4. This is cross-sensor corroboration only, not ground truth or direct VIIRS residual validation. Evidence: `data/readiness/project_closure_2026_11/sentinel2_ims_snow_crosscheck_20250207_20261206/`.

- **Release status:** `PARTIALLY_COMPLETE`. This is a bounded historical release candidate, not an operational service, a ministry-approved product, or evidence of ministry readiness. No ministry approval or endorsement is claimed.
- **Latest full test suite:** PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q --tb=short - **977 passed, 0 failed, 0 errors**, 16 warnings (10 December 2026) in **135.74 seconds**. Runtime in seconds is recorded in closure_status.json under validation.latest_full_suite.duration_seconds.
- **EarthCARE?VIIRS profile-level matchup:** run `python scripts/audit_earthcare_viirs_profile_pixel_collocation_20240811_20261206.py`. The versioned v3 evidence CSV contains 277 EarthCARE profiles and actual nearest valid SNPP/NOAA-20 A1/A2 pixel matches. It preserves per-pixel A1 UTC_Time, distance, raw and decoded cloud QA, A2 corrected and gap-filled NTL, mandatory QA and snow flag. SNPP A1 median absolute offset is 10.4595 minutes (42/277 within 10 minutes; 277/277 within 15); NOAA-20 is 34.4569 minutes (0/277 within 15). Median spatial distance is 166.52 m (p95 247.20 m). A2 is daily and has no instantaneous time. Dust probability is 54% median across 287 dust bins (59% median of profile medians). The earlier aggregate-screen count of zero SNPP profiles within 10 minutes is superseded by the direct per-pixel UTC_Time join. Temporal offsets confound platform differences; this one-orbit matchup does not establish dust causality or a correction. Evidence: `data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_v3_20261206/`.
- **EarthCARE nighttime candidate screen:** reproduce with `python scripts/audit_earthcare_viirs_night_pass_candidates_20261206.py`. The read-only STAC/CMR screen found 30 nighttime tracks intersecting eastern governorates and selected the 11 August 2024 22:56 UTC pass (Al-Hasakeh 116.9 km; Deir-ez-Zor 155.8 km); CMR lists eight same-date SNPP/NOAA-20 daily A1/A2 granules. The EarthCARE/VIIRS data have not been downloaded and no profile/pixel/time collocation is claimed. MAIAC dust context is 3 best-quality Deir-ez-Zor records on 7 August and 2 on 14 August, not same-time corroboration. Evidence: `data/readiness/project_closure_2026_11/earthcare_viirs_night_pass_candidates_2026_12_06/`.
- **NOAA-20/SNPP pixel-month classification:** 464 selected-site records, 463 strict interior pairs; 135 strict high-error records at the diagnostic threshold 500 across 14 recurring sites. The Aug-Oct 2024 window contains 14 such records, but no site is restricted to that window. Monthly PGE556 build/pixel-contribution lineage remains unknown; upstream SDR LUT inputs are now known for all 52 selected daily references. This is not causal event attribution. Six regression tests passed; no raw or production changes. Evidence: `data/readiness/project_closure_2026_11/noaa20_pixel_month_provenance_classification_2026_12_06/`.
- **NOAA-20 full daily SDR source-LUT crosswalk:** all 52 unique VJ102DNB/VJ103DNB InputPointer references from eight sampled VJ146A1 daily tiles reconciled; 36 metadata-only DAS requests succeeded and 16 existing snapshots reused. The 182 source-LUT references and all 52 SHA-256 hashes verify. J1 LUT transition .9 to .10 is directly observed; NASA issue 871 remains SNPP-specific. The monthly PGE556 2.0.5-0/-1 build suffix remains unconfirmed. No SDR payloads or production files changed. Evidence: `data/readiness/project_closure_2026_11/noaa20_sdr_lut_full_inputpointer_crosswalk_2026_12_06/`; script `scripts/audit_noaa20_sdr_lut_full_inputpointer_crosswalk_20261206.py`; 10 regression tests pass.
- **SNPP issue-window directionality reconciliation:** 29 monthly observations across 58 tile rows. August?October 2024 NOAA-20-minus-SNPP bias remains negative for both all-valid and strict QA0/same-LWM/interior populations; event median is more negative than the 26-month non-event median. This does not support the SNPP-only issue as the dominant Syrian bias explanation, but it does not establish zero impact or causality. See `data/readiness/project_closure_2026_11/noaa20_snpp_lut_event_directionality_reconciliation_2026_12_06/`; nine regression tests pass.
- MERRA-2 hourly aerosol subset (6 December 2026): NASA GES DISC application authorization is confirmed; authenticated OPeNDAP DMR and ASCII requests returned HTTP 200. A Syria bounding-box subset for 2024-08-13 contains 24 hourly means and 4,056 grid-cell values each for DUEXTTAU, DUCMASS and DUSMASS (12,168 scalar values total). The 503 MB granule was not downloaded in full. Direct S3 list/get remain denied by bucket policy, but OPeNDAP subset reads work. MERRA-2 is model reanalysis, not independent ground truth; the dust hypothesis screen is complete at the current evidence level and does not support a national residual attribution; no VIIRS correction or production change was made. Evidence: `data/readiness/project_closure_2026_11/merra2_hourly_aerosol_syria_pilot_2026_12_06/`.
- **Dust/snow national monthly residual screen:** 29 months joined across paired tile-level radiance bias, MCD19A2 aerosol/dust and MOD10A1F snow summaries. Correlations are weak at monthly levels and first differences; this does not exclude localized effects. MCD19A2 dust class is sparse and all granules are `Not Investigated`; MOD10A1F has missing/zero-valid days; NOAA IMS is not ground truth. The earlier aggregate screen predated the polygon-complete paired arrays; spatial residual analysis is now available in the ADM1-complete screen documented above. MERRA-2 authenticated OPeNDAP subset access is now confirmed for a one-day Syria grid sample; full granule not downloaded. Dust validation remains open. Evidence: `data/readiness/project_closure_2026_11/noaa20_bias_dust_snow_monthly_screen_2026_12_06/`; nine regression tests pass.
- **Spatial NOAA IMS / MOD10A1F snow residual cross-check:** 116 systematic IMS dates were aligned to valid dates and matched to 232 MOD10A1F files; 1,410,593 same-date 4 km cell-days yield sensitivity 54.7%, precision 23.9%, specificity 99.85%, kappa 0.332. Snow-positive prevalence is only 2,713 cell-days, so overall accuracy is prevalence-dominated. Spatially, frequent-snow cell-months have more negative NOAA-20-minus-SNPP bias than zero-snow cell-months in all nine eligible months for both IMS and MOD10A1F, but frequent-snow samples are sparse (390 and 216 cell-months). This is a descriptive cross-sensor association, not causal attribution or independent ground validation. Evidence: `data/readiness/project_closure_2026_11/noaa20_snpp_ims_spatial_snow_residual_2026_12_06_adm1_complete/`; script `scripts/audit_noaa20_snpp_ims_spatial_snow_residual_20261206.py`; eight tests pass.
- **Single-granule verifier overwrite guard:** the fixed raw granule and audit JSON already existed. `scripts/verify_single_granule.py` now refuses execution before HTTP inspection/download if either target exists and creates the audit report exclusively. One regression test passed; Ruff, formatting and bytecode compilation passed. The verifier was not run and no network or data writes occurred. Evidence: `data/readiness/project_closure_2026_11/single_granule_verification_overwrite_guard_2026_12_06/`.
- **Empty-directory resume guard:** four behavioral tests verify non-empty destination rejection and byte-identical evidence preservation, plus the empty-directory resume branch for two legacy audits.
- **Final read-only 2023 audit overwrite guard:** the fixed audit JSON already existed. The script now refuses to run before source/disk inspection and uses exclusive report creation. Existing audit preserved; regression test 1/1 passed. The audit was not executed and no data/network writes occurred. Evidence: `data/readiness/project_closure_2026_11/final_read_only_audit_overwrite_guard_2026_12_06/`.
- **NASA CMR inventory overwrite guard:** both fixed 2023 JSON/CSV inventories already existed. The script now refuses before CMR access if either exists; the save function repeats the check and uses exclusive creation. Existing inventories preserved; two regression tests passed. No CMR request was made. Evidence: `data/readiness/project_closure_2026_11/nasa_cmr_inventory_overwrite_guard_2026_12_06/`.
- **VNP46A1/A2 CMR event metadata output guard:** retained the pre-query existing-output refusal and changed final report creation to exclusive mode `x` to close the check/write race. Existing report is preserved; regression test 1/1 passed. The audit was not run and no network request occurred. Evidence: `data/readiness/project_closure_2026_11/vnp46a1_a2_cmr_event_metadata_overwrite_guard_2026_12_06/`.
- **VNP46 L1B LUT lineage output guard:** existing fixed JSON/CSV reports are now protected by an early dual-output preflight before HDF5 reads and exclusive creation. Regression tests 2/2 passed; existing reports preserved. The audit was not run and no HDF5 inputs were read. Evidence: `data/readiness/project_closure_2026_11/vnp46_lut_lineage_output_overwrite_guard_2026_12_06/`.
- **Phase 4C.4 preflight snapshot overwrite guard:** the fixed snapshot now refuses overwrite before preflight work and uses exclusive creation; the existing snapshot remains byte-identical. Regression test 1/1 passed.
- **Boundary-validation output overwrite guard:** the existing GeoPackage and boundary manifest are both protected by a startup collision check before source reads; two regression tests passed and existing evidence remains unchanged.
- **MOD10A1F daily snow outputs:** the h20v05+h21v05 882-day series and 14-governorate daily/monthly tables are in `data/readiness/project_closure_2026_11/mod10a1f_daily_summary_2023_2025/`. The 47-check independent reconciliation has zero mismatches. Use `scripts/build_mod10a1f_daily_governorate_summaries_safe.py` for a future rebuild; it uses the shared staged-output publisher and refuses an existing output set. Do not execute the historical core builder directly. The indicator remains exploratory and is not an independent snow reference or VIIRS correction.
- **MCD19A2 aerosol sample:** the 116-date/232-granule systematic sample and its integrity/quality rollups are in `data/readiness/project_closure_2026_11/mcd19a2_8day_sample_2023_2025/`. Its AOD and algorithmic dust-model class are exploratory only; the dust residual gate remains open.
- **MCD19A2 integrity-gate correction:** all 232 sample granules and sidecars pass size/SHA-256 verification with zero partial files or rollup errors. A false gate caused by comparing an empty list to integer zero was corrected. This repairs checklist logic only; independent dust validation remains open. See `data/readiness/project_closure_2026_11/mcd19a2_integrity_gate_logic_reconciliation_2026_12_05.json`.
- **MCD19A2 one-record dust-count difference:** the additional best-quality dust-model record is a water pixel (surface mask 01) in Homs on 7 April 2025. It is correctly excluded from the strict clear-land count; no calculation correction is needed. See `data/readiness/project_closure_2026_11/mcd19a2_dust_model_water_exclusion_reconciliation_2026_12_05.json`.
- **NOAA Syrian ground-snow station check:** official NCEI GHCNh lists 15 SY-coded stations, but all their period-of-record files end by 1967 and contain zero valid snow-depth values; GHCN-Daily Syria lists temperature and precipitation only. SENSOTO aggregate snow-depth counts remain unreconciled and are not treated as validation. The snow gate remains open. See `data/readiness/project_closure_2026_11/ghcnh_syria_snow_depth_availability_audit_2026_12_05.json`.
- **NOAA/NSIDC IMS / MOD10A1F snow cross-check:** 120 existing 4 km GeoTIFFs were reprocessed using the NSIDC filename-date + 1 day valid-date rule; all 120 source hashes and sizes verified. The corrected 1,680-row crosswalk covers 120 valid dates and all 14 governorates. The four files labeled as targeted for MOD10A1F zero-direct dates are one day later than those target dates and do not provide same-day coverage. Direct MOD10A1F pooled Spearman rho=0.3180 (n=1,602), with date/governorate residual rank r=0.1883; strict QA0 rho=0.3617 / 0.2571; gapfilled rho=0.3923 / 0.2762. IMS is a separate operational multisensor comparator, not ground validation; the snow screen is closed for the platform-bias hypothesis; independent in-country ground validation remains NOT_INDEPENDENTLY_VALIDATED. Evidence: data/readiness/project_closure_2026_11/noaa_ims_mod10a1f_snow_crosscheck_2026_12_05/.
- **VNP46A3 LUT/event exposure reconciliation:** all 1,368 daily input references across 24 monthly tile granules parsed; 92 VNP46A1 and 104 VNP46A2 tile/date inputs fall within NASA LDOPE 871 windows. Five directly inspected L1B source granules show .35 mixed LUT families on 2024-08-13 and .36 in four later samples; 5/196 daily VNP46 source references inspected. NASA does not identify .36 as the confirmed corrective LUT. NASA records SNPP geolocation degradation beginning 2024-09-24 22:44Z and a final outage from 2024-09-26 00:00Z to 2024-09-27 17:30Z. Monthly inputs include Sep 24/25 for both A1/A2 tiles; A1 also includes Sep 27 but not Sep 26, while A2 lists neither Sep 26 nor Sep 27 (6 A1 and 4 A2 tile/date references in the broader degraded-date window; 2 A1 and 0 A2 in final-outage dates). This is date-level input overlap, not intraday or pixel-level impact. Gate remains OPEN_LUT_REPROCESSING_AND_PIXEL_IMPACT_UNCONFIRMED. Evidence: data/readiness/project_closure_2026_11/vnp46a3_lut_event_exposure_reconciliation_2026_12_05_v2/.
- **PM10 ground-sensor spatial check:** SENSOTO/OpenAQ/EEA/Luftdaten metadata returned 106 sensors in the Syria bounding rectangle, but zero within the official 14 ADM1 polygons. Its displayed OpenAQ/EEA station counts are not in-country station counts. No PM10 measurements were downloaded; the dust gate remains open. See `data/readiness/project_closure_2026_11/openaq_pm10_syria_spatial_coverage_audit_2026_12_05.json`.
- **Acquisition/credential boundary:** the 120-file NOAA/NSIDC IMS sample is already acquired and hash-verified; no CAMS EAC4 or MERRA-2 files are present. LAADS access is now authenticated for constrained NOAA-20 OPeNDAP subsets; no full granules were downloaded. MERRA-2 GES DISC token authentication succeeds, but S3 credential exchange redirects to Earthdata Login OAuth application authorization for `NASA GESDISC DATA ARCHIVE`. No S3 credentials, MERRA-2 data or EULA acceptance resulted.
- **Command-reference audit:** a read-only scan of this SOP found 43 documented `python scripts/...` or `python tests/...` command references; all 41 target paths exist in the current checkout. This only checks path existence. It does not validate current arguments, dependencies, output safety, or scientific correctness, and it does not authorize running the commands.
- **Dependency and clean-room limitation:** no canonical `requirements.txt`, `pyproject.toml`, Conda environment, Pipfile, Poetry lock, or `uv.lock` is present. A read-only AST scan covered 360 Python files in `scripts/` and `tests/` with zero parse errors. It found 51 top-level import roots: 31 standard-library roots, 12 installed third-party roots, and 8 local project-module roots; no unresolved third-party import root was identified. This is static import evidence, not proof of complete runtime dependencies. The observed interpreter is CPython 3.13.2, 64-bit Windows. Selected installed package versions are environment observations only (for example: NumPy 2.1.3, pandas 2.2.3, GeoPandas 1.1.4, Shapely 2.1.1, Rasterio 1.5.1, h5py 3.16.0, PyHDF 0.11.7, PyArrow 24.0.0, pytest 8.4.2, Ruff 0.14.10, and pyproj 3.7.2). They are not a dependency lock or a supported installation recipe. `.env.example` contains only an empty Earthdata token placeholder; `.env` was read only by the authenticated LAADS OPeNDAP subset pilot; the token was not logged or persisted in evidence. The 6 December GES DISC OAuth diagnostic loaded it only in process memory; the temporary `earthaccess` environment was isolated under the OS temp directory and removed no project dependencies. A clean-environment installation and end-to-end processing rerun have **not** been demonstrated.
- **Optional HTTP Content-Length and existing-file evidence repair (4 December 2026):** ten monthly acquisition scripts spanning April 2024-January 2025 now preserve missing HTTP Content-Length as null, validate supplied headers, and distinguish pre-existing local files from newly downloaded files. Full suite 580 passed, 0 failed; focused guard suite 177 passed. Historical ledgers/raw data were not modified. Evidence: data/readiness/project_closure_2026_11/vnp46a3_optional_content_length_evidence_integrity_2026_12_04.md and data/readiness/project_closure_2026_11/vnp46a3_remaining_months_transfer_status_reconciliation_2026_12_04.md.
- **VNP46A3 CMR/HTTP reconciliation (4 December 2026):** the August 2024-January 2025 review reconciles 12 granules across six months; the remaining April-July 2024 and February-May 2025 review reconciles 16 granules across eight months. Fourteen of those sixteen have exact HTTP Content-Length/stream/on-disk equality; April 2024 files were already present and this phase made no HTTP request. June 2024 retains a documented CMR snapshot disagreement; July 2024 report-generation logic now uses the correct concept-ID field and exact estimated_bytes. Both addenda preserve historical reports and do not claim file corruption from approximate CMR sizes.
- **Acquisition status/report guard repair (4 December 2026):** January report wording is now conditional on the actual authentication-blocker flag; February/March success requires complete tile-by-dataset HDF5 metadata rows and complete passing integrity rows. HDF5 report metadata is data-driven. Historical January report preserved with a reconciliation addendum. Focused suite 152 passed; full suite 555 passed, 0 failed, 13 warnings. No live acquisition or raw/production modification. Evidence: `data/readiness/project_closure_2026_11/vnp46a3_acquisition_final_status_report_gate_2026_12_04.md`.
- **PIP sensitivity denominator/spatial-footprint audit (4 December 2026):** the 29-month tables use valid pixel counts, not area-weighted land area. The smallest rasterized ADM1 footprint is SY01 (652 pixels; approximately 116.7 km^2); its percentages require small-denominator caution. National valid-pixel denominator ranged from 1,070,197 to 1,070,304. The generator now emits rasterized-mask pixel counts and valid-radiance coverage fields with explicit pixel-count/area caveats. Existing published tables were preserved; raw HDF5 was read only for the separate versioned rebuild and was not modified. Evidence: `data/readiness/project_closure_2026_11/pip_sensitivity_denominator_spatial_audit_2026_12_04.md`.
- Versioned PIP sensitivity output (4 December 2026): `data/processed/release_candidate_2026_11/pip_sensitivity_qualified_2026_12_04/` contains 3,654 governorate rows, 261 national rows, and metadata. Original fields match the prior tables row-for-row; new columns expose rasterized mask pixel counts and valid-radiance coverage (99.916392% to 100%). Pixel percentages are not area-weighted; SY01 remains a 652-pixel small-denominator case.
- QA ? Land/Water indicator sensitivity (4 December 2026): all 29 months / 58 granules reconstructed into 13,050 joint-stratum rows. QA and surface classes remain separate; partition counts/sums/PIP and national-vs-governorate totals reconcile with zero mismatches. QA0 vs all-valid national PIP differs by at most 0.0206 percentage points; January 2024 mean radiance is the largest QA sensitivity (-1.2204%). Water has sparse governorate-month denominators: 174/406 zero pixels and 78/406 only 1?9 pixels. Evidence: `data/readiness/project_closure_2026_11/qa_lwm_indicator_sensitivity_29_months_2026_12_04.md`.
- Temporal indicator population/denominator audit (4 December 2026): 9/9 checks confirm the 29-month national and 406-row governorate temporal series remain unstratified all-valid-radiance series; QA0-only means remain separate, and LWM land/water/coastal/unknown strata remain distinct. National PIP >1 percentages reconcile to valid-pixel denominators. The temporal CSVs lack inline population labels, so the new sidecar contract must accompany downstream use. Historical temporal CSVs were not rewritten. Evidence: `data/readiness/project_closure_2026_11/temporal_indicator_semantics_audit_2026_12_04.md`.
- **Remaining scientific limitations:** monthly PGE556 build suffix and complete monthly input-LUT/LWM lineage remain OPEN_NOT_CONFIRMED; independent in-country snow/dust ground references remain OPEN_NOT_INDEPENDENTLY_VALIDATED; the NOAA-20/SNPP 29-month comparison itself is COMPLETE, with heterogeneous residual cause not uniquely identified and no correction supported. The historical OPEN_NO_OVERLAP_DATA label is superseded by the completed 29-month exact-Syria comparison. QA/Num field separation and bounded Land/Water/Class 5 accounting semantics are resolved within their stated scope.
- **Safe verification boundary:** routine closure verification is limited to the full test suite, targeted static checks on explicitly named files, and read-only inspection. The command catalogue below is historical and is **not** a single executable recipe. Audit/build scripts may create or replace evidence; acquisition scripts may access external services or credentials; production scripts may write fixed-path outputs. Do not execute those commands against the live workspace. Any future rerun requires a separately reviewed working copy, explicit output-path preflight, and verified backup/rollback plan. No downloads, credential use, license acceptance, acquisition, or production processing are authorized by this SOP for future work. The completed LAADS subset acquisition was a separately authorized, versioned evidence task.
- **Preservation:** no raw HDF5 granules or accepted historical production CSV/GeoPackage outputs were regenerated as part of this reproducibility documentation audit.
- **Previous platform checkpoint:** `OPEN_NO_OVERLAP_DATA` was the pre-authorization state. It is superseded by the earlier bounding-window comparison below; the ADM1-complete spatial screen is documented above, but the scientific comparability gate remains open.
- **NOAA-20/SNPP QA and Land/Water transition crosswalk:** 183,652 QA transitions and 497,012 Land/Water transitions were identified across 66,816,000 pixel-month cells. QA0 radiance differences remain class-dependent, including the separately retained coastal class 5. No correction or production change was applied; platform comparability remains open. See `data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/noaa20_syria_monthly_subset_qa_lwm_crosswalk.md`.
- **NOAA-20/SNPP Land/Water spatial-edge audit:** all 485,126 disagreements among mutually valid mask classes fall within one pixel of a class boundary in at least one product; zero are more than one pixel from both boundaries. This supports a boundary-placement/rasterization explanation but does not establish which mask is correct or explain radiance bias. Fill-versus-valid differences are excluded from this valid-class edge test. No production changes. See `data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/noaa20_lwm_mismatch_spatial_edge_audit.md`.
- **NOAA-20/Suomi-NPP earlier bounding-window comparison (not complete ADM1 coverage):** NOAA-20 VJ146A3 earlier bounding-window monthly subset comparison (January 2023-May 2025): 58/58 tile-month subsets (h21v05+h22v05), 66,816,000 pixel-month cells, 66,786,526 valid paired radiance pixels. Pixel-weighted pooled Pearson r=0.890178, systematic-sample Spearman r=0.760098 (n=1,170,417), bias NOAA-20 minus SNPP=-0.137568 and MAE=0.243711. On pixels with QA=0 on both platforms: n=66,542,007, Pearson r=0.894632, bias=-0.136794, MAE=0.242376. QA flags disagree on 183,652 cells (0.2749%); Land/Water classes disagree on 497,012 cells (0.7439%). Radiance bias persists where Land/Water classes agree (bias=-0.137108) and where both QA flags are 0 (bias=-0.136794). Coastal class 5 remains separate (n=600,615; bias=-0.546151; MAE=0.939614). Monthly bias is not constant: June 2024 is slightly positive (+0.016235), while November 2023 is -0.450453. This was a bounding-window consistency audit, not independent validation; no correction, mask change, or production output was applied. The 58 spatial subsets are compressed NPZ files (about 59 MB total); full granules were not downloaded. NOAA-21 VJ246A3 was not found in the scoped CMR search. Platform comparability remains open pending independent review and a calibration decision. See `data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/`.

- Expanded MCD19A2 C6.1 Syria screen: 116 sampled 8-day periods (four per month), 232 granules and 88,042,338 pixel-orbit records. Strict clear-land best-quality dust-model labels total 18,283 (0.056%). The 7 April 2025 period contributes 13,212 labels (72.3%); the four largest periods contribute 94.0%, and Rural Damascus plus Homs account for 81.6%. All 13,212 labels on 7 April occur in one daytime orbit at 06:45 UTC. A same-day AERONET overpass match at Tel Aviv University (100.6 km outside Syria; 7.43-minute offset) has coarse-mode AOD500=0.4308, while the matched MAIAC pixel is background model, not dust. This is regional coarse-aerosol context, not chemical dust ground truth or direct validation of Syrian dust labels. The dust-residual gate remains open; no correction was applied. Evidence: data/readiness/project_closure_2026_11/mcd19a2_syria_116date_dust_model_screen_2023_2025_20261207/ and data/readiness/project_closure_2026_11/mcd19a2_syria_116date_dust_event_concentration_20261207/.

- Event-specific MERRA-2 cross-check for 7 April 2025: authenticated Earthdata Cloud OPeNDAP DAP4 subsets of DUEXTTAU, DUCMASS and DUSMASS; 59 grid-cell centres inside Syria. At 06:30 UTC (15 minutes before the MAIAC 06:45 orbit), Syria area-weighted DUEXTTAU was 0.4168; daily mean 0.4000; maximum hourly mean 0.5575. DUCMASS was 7.204e-4 kg m-2 and DUSMASS 3.229e-7 kg m-3 at 06:30. This strengthens the event-specific regional dust hypothesis alongside AERONET coarse-mode AOD500=0.4308, but MERRA-2 is model reanalysis, AERONET is outside Syria, and neither establishes causality for the 29-month cross-platform bias. No correction applied. Evidence: data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/

- Monthly NOAA-20 PGE metadata crosswalk: reproduction script scripts/audit_noaa20_monthly_opendap_metadata_crosswalk_20261207.py. Authenticated read-only OPeNDAP DAS metadata was retrieved for all 58 monthly NOAA-20 granules and paired with all 58 local SNPP granules. PGE556 2.0.5 / NPP_PR46A3 2.0.0 / ProcessVersion 002 is confirmed for all pairs; build suffix 2.0.5-0/-1 remains unexposed. No full HDF5 granules were downloaded.
- Exact Syria platform residual: 31,037,777 valid pairs and 30,719,216 strict QA0/common-LWM pairs inside the exact Syria ADM1 mask; mean difference -0.07556 nW/cm^2/sr. The wider 66.79M statistic is not the Syria denominator.
- PIP threshold policy: all nine thresholds remain descriptive scenarios; no universal cutoff is designated. See data/readiness/project_closure_2026_11/pip_threshold_release_decision_2026_12_07/.
- Historical gate label OPEN_NO_OVERLAP_DATA belongs to the 3 December checkpoint and is superseded by the 29-month overlap screen. Current platform disposition is PLATFORM_COMPARISON_COMPLETE_CAUSAL_MECHANISM_UNRESOLVED; keep the two platform series separate and apply no correction.

## 2. Environment
The environment details above are observations from the current workstation, not a portable environment specification. Do not infer a pip installation command or dependency pins from the installed package list. The test suite was run with third-party pytest plugin auto-loading disabled because an externally installed plugin dependency caused collection failure in the default environment.

## 3. Reproduce monthly inventory
From the project root:
python scripts/audit_project_monthly_inventory.py

Outputs:
- data/readiness/project_closure_2026_11/monthly_availability_matrix.csv
- data/readiness/project_closure_2026_11/processed_file_gaps.csv
- data/readiness/project_closure_2026_11/monthly_inventory_summary.json

## 4. Reproduce structural checks
python scripts/audit_monthly_output_structure.py

Outputs:
- monthly_csv_structural_audit.csv
- monthly_gpkg_integrity_audit.csv

The script checks CSV parsing, empty cells, SQLite GeoPackage integrity, feature layer count and feature count.

## 5. Reproduce aggregate arithmetic checks
python scripts/audit_monthly_semantic_reconciliation.py

Output:
- monthly_semantic_reconciliation.csv

The checks only compare fields present in both national and governorate files. They do not recalculate raster statistics from raw HDF5.

## 6. Reproduce full raw-to-output closure audits
From the project root:
python scripts/audit_all_months_raw_raster_recalculation.py
python scripts/audit_national_raw_raster_recalculation.py
python scripts/audit_viirs_spatial_pilot_parity.py
python scripts/audit_snow_covered_layer_29_months.py
python scripts/reconcile_snow_covered_summaries.py
python scripts/build_schema_harmonized_tables.py
python scripts/validate_schema_harmonized_tables.py
python scripts/build_national_raw_summary_29_months.py
python scripts/build_temporal_diagnostics_29_months.py
python scripts/build_pip_threshold_sensitivity.py
python scripts/audit_radiance_raw_value_domain.py
python scripts/audit_mask_rounding_semantics.py
python scripts/audit_raw_granule_mask_integrity.py
python scripts/audit_monthly_source_semantics.py

The raw-raster and parity audits read existing HDF5/processed outputs and write only to data/readiness/project_closure_2026_11/. Schema-harmonization, national raw-summary, temporal-diagnostic and PIP sensitivity scripts write additive products only to data/processed/release_candidate_2026_11/. Neither workflow overwrites production tables.

## 7. Run tests
From the project root in PowerShell:
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
python -m pytest -q

Historical initial-SOP result (25 November 2026): 121 passed, 0 failed, with one external python-dateutil deprecation warning. This is retained as a dated historical checkpoint; see the authoritative 4 December 2026 checkpoint above for the current suite result.

## 7A. Historical closure validation snapshot â€” 25 November 2026

At the 25 November 2026 checkpoint, an earlier full test suite passed 118 tests with zero failures and one external `python-dateutil` deprecation warning. The targeted indicator suite passed 21 tests. This is historical and is superseded by the authoritative 4 December 2026 checkpoint near the top of this SOP. Targeted Ruff check, Ruff format check and py_compile passed for the modified indicator source/test files. Repository-wide Ruff still reports pre-existing findings in legacy scripts; no broad auto-fix was applied. The closure artifact manifest contains 371 entries and all 371 SHA-256 hashes were independently verified. Corrected-LUT provenance and independent snow/aerosol validation remain unresolved; status is `PARTIALLY_COMPLETE`.

## 7B. Harmonized percentage and missingness audit

The six harmonized tables were rechecked with the schema validator and existing reconciliation scripts. Governorate percentage formula comparisons passed within 0.00501 percentage points; national percentage families were checked separately. National/governorate arithmetic checks passed 522/522. Missing PIP values and national quality num_zero_pct remain null where source population/denominator information is unavailable. See DATA_QUALITY.md for metric-specific denominator and coverage rules.

## 8. Earthdata access test
python tests/test_verify_earthdata_access.py

The test suite uses mocked HTTP responses for authenticated endpoint behavior. Passing tests do not prove live credentials or live data download. The script's integrity check recognizes one exact documented metadata-only boundary GeoPackage hash drift; all other mismatches remain failures.

## 9. Preservation
Do not overwrite raw HDF5, historical audit outputs, old manifests or production CSV/GPKG files during closure. Create new versioned outputs and manifests. Do not expose credentials or tokens in command lines, logs or documentation.

## 10. Open reproducibility limitations
- The historical monthly processing workflows are not yet unified.
- The QA=0/known-land PILOT_CANDIDATE indicator track is distinct from the core all-valid-radiance monthly metrics.
- The Snow-Covered layer has a 29-month numeric summary and reconciliation audit; this does not validate snow-cover classification or residual snow contamination in the Snow-Free layer.
- The existing cross-month consistency review covers Januaryâ€“March 2023 only.
- No scheduled jobs, external accounts or subscriptions are part of this SOP.


## 11. Reproduce QA Ã— Land/Water population audit
Run:
```powershell
python scripts/audit_qa_landwater_population_29_months.py
```
The script reads the existing raw VNP46A3 HDF5 granules and the existing ADM1 boundary GeoPackage. It writes only:
- `data/readiness/project_closure_2026_11/qa_landwater_population_29_months.csv`
- `data/readiness/project_closure_2026_11/qa_landwater_population_29_months_summary.json`

It does not modify raw HDF5, historical production CSV/GeoPackage outputs, or the release-candidate processed tables. The audit uses pixel-center assignment and must be interpreted within that spatial method.


## 12. Reproduce Snow/QA/Num/platform audit
Run:
```powershell
python scripts\audit_snow_qa_num_platform_29_months.py
```
The script reads only existing VNP46A3 Collection 2 HDF5 granules and the existing ADM1 boundary GeoPackage. It writes:
- `data/readiness/project_closure_2026_11/snow_qa_num_platform_29_months.csv`
- `data/readiness/project_closure_2026_11/snow_qa_num_platform_29_months_summary.json`

Structural checks cover 29 months, 406 governorate-month rows and DNB_Platform class partitioning. QA/Num disagreements are emitted as explicit findings; they do not cause the script to silently recode or overwrite the source. No raw HDF5 or production output is modified.


## 13. NOAA-20 paired pilot acquisition (blocked pending license acceptance)
The optional pilot script is `scripts/acquire_noaa20_vj146a3_2025_05_pilot.py`. It uses only the already-configured Earthdata token and targets the May 2025 h21v05/h22v05 VJ146A3 files. LAADS archive listing succeeds, but file downloads redirect to an explicit license page. The script detects this and stops without accepting terms, downloading files, or creating partial files. Retry only after the user has explicitly accepted the required NASA/LAADS terms.


## 14. Reproduce NASA LDOPE event-window screening
Run from the project root:
```powershell
python scripts\audit_known_calibration_event_2024.py
```
The audit screens NASA LDOPE events overlapping the local archive, reads HDF5 metadata for the affected month/tile pairs, and attaches already-derived monthly QA/Num/radiance context. Current result: 12 event records, 12 review months, 24/24 expected VNP46A3 granules found. It does not prove spatial event impact or whether daily inputs were reprocessed. It writes only `data/readiness/project_closure_2026_11/known_calibration_event_2024_vnp46a3_audit.json`; raw HDF5 and historical production outputs are read-only.

## 15. Current S-NPP data-delivery horizon
NOAA final Update #4 states S-NPP science-product delivery ceased on 2026-11-02 at 15:40 UTC. Historical archive availability is separate from ongoing delivery. NOAA-20/NOAA-21 products must be treated as successor-platform series until product availability, calibration and temporal comparability are independently validated. See the event-audit JSON and release-candidate DATA_QUALITY.md.


## 16. Reproduce independent QA/Num reader cross-tab
Run from the project root:
```powershell
python scripts\audit_qa_num_cross_tab_spatial.py
```
The script checks all 29 month pairs / 58 HDF5 granules. It compares the QA and Num SDS arrays read by h5py against the same SDS arrays read through GDAL/Rasterio, then tabulates QA=1 & Num>3 combinations by tile and month over the union of the 14 Syria ADM1 masks. Collection 2.0 defines QA=1 as Poor quality; Num is a separate observation count, so these are descriptive cross-tab values, not conflicts. Expected result: 3,705 combinations; 2,074 in h21v05 and 1,631 in h22v05; 58/58 QA arrays and 58/58 Num arrays identical between readers; all cross-tab pixels have valid radiance. Outputs are additive audit CSV/JSON files. No raw HDF5 or historical production outputs are modified.


## VNP46A3 monthly InputPointer event-lineage audit

Run the read-only parser:

```powershell
python scripts/audit_vnp46a3_inputpointer_event_overlap.py
```

The script refuses to overwrite its versioned `_v2` evidence outputs. It reads only HDF5 global metadata and writes three new files under `data/readiness/project_closure_2026_11/`. It does not modify raw HDF5, historical production outputs, or existing evidence. The resulting date overlap and missing-input records are screening evidence only; they do not prove event causality, corrected calibration, or Syria spatial impact.


## MAIAC MCD19A2 one-day aerosol pilot

Acquire the two Syria-intersecting Collection 6.1 tiles for 2024-08-13 using the existing `EARTHDATA_TOKEN` in `.env`:

```powershell
python scripts/acquire_mcd19a2_pilot.py
python scripts/acquire_mcd19a2_pilot_h20.py
python scripts/audit_mcd19a2_pilot.py
```

The acquisition scripts query public CMR metadata, require a successful binary preflight, refuse to overwrite files, verify HDF4 signature/size, and never follow a terms-acceptance workflow. The audit reads HDF4 via PyHDF, reads the grid geometry from each file's StructMetadata, transforms Syria ADM1 polygons to the MODIS sinusoidal CRS, and reports both per-governorate and per-orbit QA counts. It writes versioned `_v3` evidence (v2 is retained as a preliminary run and superseded after explicit glint-bit filtering) and does not change VNP46A3 or historical production outputs.

## MERRA-2 monthly aerosol pilot access check

```powershell
python scripts/acquire_merra2_monthly_aerosol_pilot.py
```

The August 2024 M2TMNXAER metadata query and preflight succeeded, but the data GET returned an explicit `EULA Acceptance Failure`. The script stops without following the acceptance URL or writing a partial file. Re-run only after the user independently accepts the GES DISC EULA.


### MAIAC pilot rollup reconciliation

After the v3 audit, reconcile the governorate and per-orbit outputs:

```powershell
python scripts/validate_mcd19a2_pilot_rollups.py
```

The validator checks the 14 governorate rows against 72 orbit/governorate rows, including pixel-orbit footprint totals and all shared QA/model count fields. It writes a new validation JSON and refuses to overwrite prior evidence.


## Project test suite

Run from the project root:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
pytest -q
```

The Python environment has an optional third-party LangSmith pytest plugin import failure during automatic plugin discovery (a `requests_toolbelt` compatibility issue). Disabling external plugin autoload allows the project's own test suite to run; the initial run on 25 November 2026 completed with 121 passed, 0 failed and one external `python-dateutil` deprecation warning. This result is superseded by the authoritative 4 December 2026 checkpoint near the top of this SOP.


## Independent snow cross-product series

```powershell
python scripts/acquire_mod10cm_monthly_series.py
python scripts/audit_mod10cm_monthly_series.py
python scripts/compare_mod10cm_vnp46a3_snow_crossproduct.py
```

The acquisition script queries NSIDC CMR for the exact 29 target months, verifies each HDF4 signature, byte length and SHA-256, reuses the existing February 2024 pilot granule, and refuses to overwrite prior evidence. The audit creates 406 governorate-month rows and a 29-row monthly summary. The comparison joins these with the existing VNP46A3 Snow_Covered QA/Num audit.

Daily pilot diagnostic:

```powershell
python scripts/acquire_mod10a1_snow_pilot.py
python scripts/audit_mod10a1_snow_pilot.py
python scripts/diagnose_mod10a1_snow_pilot_codes.py
```

The 2024-02-13 MOD10A1 daily pilot is cloud-limited and must not be used as the primary monthly snow estimate.


## Land_Water_Mask class-5 semantics reconciliation

```powershell
python scripts/validate_landwater_class5_semantics.py
```

The validator checks the 29-month governorate-level surface partitions against the national raw summary, including class-5 Coastal counts. It does not change or recode any raster values.


## VNP46A3 event-window daily-input production lineage

```powershell
python scripts/diagnose_vnp46a3_event_input_production_lineage.py
```

This read-only diagnostic reconciles all 24 monthly InputPointer lists to the extracted daily-input CSV, checks whether NumberofInputGranules equals the VNP46A2 pointer count, and summarizes daily-input production dates for NASA event windows. Later production timestamps do not prove which calibration LUT was used.


## VNP46A3 monthly reprocessing-metadata inventory

```powershell
python scripts/inspect_vnp46a3_reprocessing_metadata.py
```

This read-only check inventories reprocessing, PGE, algorithm and science-quality attributes in all local monthly VNP46A3 HDF5 granules. It cannot identify LUT provenance if the attribute is absent, and it does not inspect daily inputs that are not locally acquired.


## NASA CMR UMM event-input metadata audit

Run from the project root:

```powershell
python scripts/audit_vnp46a1_a2_cmr_event_metadata_v3.py
python scripts/update_closure_status_cmr_event_metadata.py
```

The audit queries the public CMR UMM metadata endpoint for the VNP46A1 and VNP46A2 calibration-event windows, matches producer granule IDs to the local VNP46A3 InputPointer extraction, and checks filename production timestamps against CMR `ProductionDateTime`. It stores metadata only and refuses to overwrite existing evidence. It does not use an Earthdata token, request download URLs, or download product files. A CMR match and PGE version do not identify the calibration LUT.


## LAADS API-V2 file metadata probe

Run from the project root:

```powershell
python scripts/probe_laads_v2_file_metadata.py
python scripts/update_closure_status_laads_v2_metadata.py
```

The script selects one local event-window InputPointer granule for each of VNP46A1 and VNP46A2 and requests file catalogue metadata through the public LAADS API-V2 `content/details` POST endpoint. It does not send a token, call the archive/download endpoint, or retrieve HDF5 payloads. The endpoint does not expose the HDF5 global provenance attributes needed to verify the calibration LUT.


## 17. Environment reproducibility boundary ? 25 November 2026

The repository root does not currently contain a canonical requirements.txt, pyproject.toml, environment.yml, Pipfile, or equivalent fully pinned environment definition. The README's broad minimum-version notes are not a reproducible lock. The verified result therefore applies to the existing Python 3.13 Windows environment only; a clean-machine installation and end-to-end rerun have not been demonstrated. Do not invent package pins from the currently installed environment and do not describe the project as clean-environment reproducible until a reviewed dependency specification and clean setup test exist.

process_pilot_pipeline.py is not a safe verification command. Its monthly processing function writes a GeoTIFF to a fixed path under data/processed/rasters/ using Rasterio write mode; an existing file at that path may be replaced. Production processing remains outside this SOP's safe command tiers.


## 18. Audit-script output collision finding ? 25 November 2026

A static AST/source review of the current audit and build scripts found repeated fixed-path output writes. Several scripts create the shared closure directory with exist_ok=True and then open existing evidence with mode w, call DataFrame.to_csv without an exclusive-create guard, or call Path.write_text directly. These operations replace an existing file. The finding includes (but is not limited to) the audit scripts enumerated in Tier B above. The schema harmonization builder also writes fixed release-candidate CSV/JSON/README paths and must be treated as a rebuild, not a read-only validation.

Operational consequence: the existing evidence is preserved as-is; no listed audit/build script is to be rerun in the live workspace. The closure manifest builder is a deliberate exception when used to refresh the manifest after documented edits; it deterministically replaces only the manifest file. For future audit reruns, use a verified working copy or new versioned output directory and compare results before promotion. This static review did not execute those scripts and does not prove every script in the repository has the same behavior.


## 19. Import-safety finding ? 25 November 2026

The static review also found that several older audit/build scripts have no main guard and perform data reads, output-directory creation, calculations, and/or file writes at module import time. Examples include audit_project_monthly_inventory.py, audit_all_months_raw_raster_recalculation.py, audit_national_raw_raster_recalculation.py, audit_snow_covered_layer_29_months.py, build_schema_harmonized_tables.py, validate_schema_harmonized_tables.py, audit_national_governorate_reconciliation.py, audit_mask_rounding_semantics.py, audit_raw_granule_mask_integrity.py, audit_monthly_source_semantics.py, audit_jan2024_qa1_spatial_concentration.py, audit_jan2024_qa_snow_landwater_intersections.py, and audit_raw_qa_num_radiance_harmonized_reconciliation.py. Do not import these modules from notebooks, tests, or helper scripts. Only invoke scripts deliberately from a separate working copy after output-path review. This was a static source finding; no imports were executed as part of the audit.


## 20. Fail-closed audit output guards ? 25 November 2026

Added scripts/safe_audit_outputs.py with ensure_outputs_absent(paths). It rejects duplicate output declarations and raises FileExistsError before calculations or writes if any declared destination already exists. It creates no directories or files. Unit tests verify absent-path behavior, duplicate declarations, and preservation of existing file contents.

The guard is integrated into these eight main-guarded audit scripts:
- audit_national_temporal_metric_consistency.py
- audit_radiance_tail_influence.py
- audit_quality_strata_temporal_stability.py
- audit_temporal_quality_confounding.py
- audit_release_candidate_temporal_coverage.py
- audit_national_governorate_aggregation_comparability.py
- audit_tile_boundary_spatial_integrity.py
- audit_hdf_subdataset_georeferencing_mosaic_grid.py

Six analysis functions now accept an optional output_dir so tests can write to isolated temporary directories. Their default remains the existing closure directory, where the preflight guard will refuse overwrite. Tests that inspect accepted baseline evidence remain read-only.

Targeted verification after the change: 18 passed; Ruff check and format check passed for all 14 changed Python files; py_compile passed. Full suite: 121 passed, 0 failed, one external python-dateutil deprecation warning.

This is a partial hardening, not a repository-wide guarantee. Older scripts listed in Sections 18?19 still have fixed-path overwrite and/or import-time side-effect risks and remain prohibited from live-workspace reruns. Tile/HDF main functions currently use their fixed closure paths and fail closed when those outputs already exist. No audit scripts were run to regenerate accepted evidence.


## 21. Import-safe raw-granule mask audit ? 25 November 2026

Refactored scripts/audit_raw_granule_mask_integrity.py so importing the module no longer scans HDF5 files, checks/creates output directories, or writes evidence. All data access and output generation now occur only inside main(), invoked by the standard __main__ guard. The shared fail-closed output guard runs at the beginning of main(), before source data are opened. The former import-time existence check was removed.

Added tests/test_raw_granule_mask_integrity_import_safety.py. Targeted safety tests: 4 passed. Ruff check, Ruff format check, and py_compile passed for the helper, refactored audit, and new test. Full suite: 122 passed, 0 failed, one external python-dateutil deprecation warning.

The audit itself was deliberately not executed; this verifies import safety and code integrity, not a fresh HDF5 result. Existing raw granules and accepted outputs remain unchanged.


## 22. Import-safe monthly inventory audit ? 25 November 2026

Refactored scripts/audit_project_monthly_inventory.py so importing it no longer creates the closure directory, scans raw HDF5 filenames, inspects processed folders, or writes CSV/JSON. All execution now occurs inside main() behind the standard __main__ guard. The shared fail-closed output preflight checks all three output paths before the first directory scan.

Added tests/test_project_monthly_inventory_import_safety.py. Combined targeted safety tests: 5 passed. Ruff check, Ruff format check, and py_compile passed for the five checked Python files. Full suite: 123 passed, 0 failed, one external python-dateutil deprecation warning. The audit was not run and no existing inventory evidence was regenerated.

## 23. Import-safe snow-covered-layer audit â€” 25 November 2026

Refactored scripts/audit_snow_covered_layer_29_months.py so importing the module performs no boundary-file reads, HDF5 scans, rasterization, calculations, or evidence writes. Data-dependent imports and all audit work now occur inside main() behind the standard __main__ guard. The shared fail-closed output preflight checks both CSV/JSON destinations before opening source data. The calculation definitions and snow-covered-layer interpretation are retained; valid zero values remain included, exact float32 -999.9 and non-finite values remain excluded, and the output remains a diagnostic rather than a snow classification or ground-truth product.

Added tests/test_snow_covered_layer_audit_import_safety.py. Combined targeted import/output safety tests: 6 passed. Ruff check, Ruff format check, and py_compile passed for the changed script and test. The HDF5 audit itself was not executed; no granules or accepted audit outputs were modified. The most recently confirmed full-suite result remains 123 passed, 0 failed, with one external python-dateutil deprecation warning; a full-suite rerun after this change has not yet been confirmed.

## 24. Import-safe mask-rounding audit â€” 25 November 2026

Refactored scripts/audit_mask_rounding_semantics.py so importing the module only defines constants and helper functions; it no longer scans monthly processed folders, reads harmonized CSVs, creates the closure directory, or writes audit evidence. All execution now occurs inside main() behind the standard __main__ guard. The shared fail-closed output preflight checks both output paths before the first input-folder scan. The arithmetic checks and denominator rules were retained.

Added tests/test_mask_rounding_audit_import_safety.py. Targeted mask-rounding and shared output-safety tests: 7 passed. Ruff check, Ruff format check, and py_compile passed for the changed script and test. The audit was not executed; source tables and accepted evidence were not modified. Full-suite status remains the last confirmed 123 passed, 0 failed, one external deprecation warning; a post-change full-suite result is not yet confirmed.

Full suite re-verification after the mask-rounding import-safety change: **125 passed, 0 failed**, one external python-dateutil deprecation warning (25 November 2026). This supersedes the earlier 123-test count for the current workspace state.

## 25. Import-safe monthly source-semantics audit â€” 25 November 2026

Refactored scripts/audit_monthly_source_semantics.py so importing the module does not enumerate monthly scripts, read source contents, calculate hashes, create the closure directory, or write JSON/Markdown evidence. The static source review now runs only inside main() behind the standard __main__ guard. The shared fail-closed output preflight checks both report destinations before enumerating inputs. The audit remains a static review and does not execute monthly processing scripts.

Added tests/test_monthly_source_semantics_import_safety.py. Combined targeted tests for monthly-source import safety, mask-rounding import safety, snow-layer import safety, and shared output guards: 6 passed. Ruff check, Ruff format check, and py_compile passed. The static source audit was not executed and no evidence was regenerated. The latest full-suite result before this change was 125 passed, 0 failed, one external python-dateutil deprecation warning; full-suite verification after this refactor is pending.

## Current verification superseding older chronological test counts ? 3 December 2026

The complete test suite was rerun after the November import-safety changes: **155 passed, 0 failed**, with one external python-dateutil deprecation warning. Ruff check, Ruff format check (272 files), and compileall all passed. This is the current workspace verification; older test counts above are retained as chronological history. No raw HDF5, historical production output, or accepted audit evidence was regenerated by these checks. The release remains PARTIALLY_COMPLETE.


## 26. Legacy import-time output side effects deferred ? 3 December 2026

A focused AST review found 20 older scripts that created output directories at module import time. `quality_assessment_2023.py` also configured root logging with `filemode="w"` and attached a root console handler during import, which could truncate its log and alter the importing process logger without an explicit run. These operations have been moved into the scripts' explicit execution functions. Each original source file has a dated `.20261203_import_safety.bak` backup.

`tests/test_legacy_script_import_safety.py` imports all 20 scripts in a subprocess from a temporary working directory and verifies that no files/directories are created and root logger handlers remain unchanged. The targeted test passed; the complete suite passed **201 tests, 0 failures, 0 errors** (one external `python-dateutil` deprecation warning; 71.41 seconds).

This closes the specific import-time directory/logging side effects in these 20 scripts only. It does not certify every script in the repository as import-safe, nor does it add execution-time overwrite protection to the historical scripts. Do not rerun fixed-path legacy scripts against the live workspace without separate output-path review and preservation of existing evidence. No historical processing script was executed during this remediation; raw HDF5 and production outputs were not modified. Release remains `PARTIALLY_COMPLETE`.


## 27. Monthly 2025 spatial-pilot overwrite-guard repair ? 3 December 2026

A review of the January, February, March and May 2025 monthly production scripts found that each excluded its own execution log from the destination-directory conflict check, then opened that log in write mode. A directory containing only the old log could therefore pass preflight and lose the prior log on rerun. The four scripts now use `preflight_output_directories()`, which blocks every existing directory entry and any file occupying a directory path. April 2025 already had the correct all-entry guard.

Twelve parameterized tests cover the four repairs (empty destinations accepted, existing execution log blocks reuse and remains byte-identical, and non-directory destination rejected). Combined focused Phase 4DO/monthly tests: 15 passed. Full suite: **213 passed, 0 failed, 0 errors** in 59.97 seconds, with one external `python-dateutil` deprecation warning.

No monthly production script was run. Existing output directories for the four affected months were inventoried and their current file hashes recorded in `phase4d_monthly_overwrite_guard_audit_2026_12_03.json`. No production CSV/GeoPackage, raw HDF5, source input, or existing log was modified. This is a targeted repair, not a complete overwrite-safety certification of all project scripts. Release remains `PARTIALLY_COMPLETE`.


## 28. Execution-log overwrite-guard audit across 2024?2025 scripts ? 3 December 2026

A repository-wide search found 14 additional 2024 acquisition, audit, readiness and spatial-pilot scripts that excluded their own execution-log filename from destination collision checks. Those exclusions have been removed so any existing log is counted as a conflict. Combined with the four 2025 monthly scripts repaired earlier, 18 scripts now protect their execution logs from this rerun path. The four 2025 scripts use explicit all-entry preflight helpers; the 14 2024 scripts retain their existing preflight flow but now inventory every entry.

Regression coverage: 14 AST checks for the 2024 scripts and 12 behavior checks for the 2025 scripts. With the Phase 4DO reconciliation checks, 29 focused tests passed. The full suite passed **228 tests, 0 failures, 0 errors** in 50.41 seconds; one external `python-dateutil` deprecation warning and two pre-existing invalid-escape `SyntaxWarning`s in `acquire_2024_11_4cy.py` were reported.

No production script was executed and no existing production output or execution log was modified. This is a targeted fix for a specific shared pattern, not a complete overwrite-safety certification of all 233 scripts. Release remains `PARTIALLY_COMPLETE`.


## Scientific gate consistency checkpoint ? 4 December 2026

A read-only consistency audit reconciled the six scientific gate dispositions between `closure_status.json` and the scientific release-gate report, verified eight listed evidence-file size/SHA-256 pairs, and checked that open gates were not represented as closed. Result: **15/15 checks passed**; focused regression tests: **4 passed**. This does not constitute new scientific validation. `all_preconditions_pass` describes the audit prerequisites, not closure of the scientific gates. See `data/readiness/project_closure_2026_11/scientific_gate_consistency_audit_2026_12_04.md`.

## Final verification after scientific gate consistency checkpoint ? 4 December 2026

The full repository test suite was rerun after the scientific gate consistency, monthly warning-count reconciliation, Class 5 semantic/percentage and April recheck-priority and scientific-gate output-safety tests were added: **375 passed, 0 failed, 0 errors** in 103.00 seconds. Eight warning instances remain: one external `python-dateutil` deprecation warning and seven legacy invalid-escape `SyntaxWarning` occurrences. The gate consistency audit itself passed 15/15 checks and its four focused tests passed. This is a verification of code and evidence consistency only; it does not close any of the four remaining open scientific gates. The release remains `PARTIALLY_COMPLETE`. No raw HDF5, production outputs, or accepted scientific evidence were changed by the verification.


## Monthly validation warning-count reconciliation ? 4 December 2026

The June, July, August, September and October 2023 readiness warning counts were reconciled against source summaries and logs/detail CSVs. No counted warning-count mismatch was found in these five months. June has two WARNING checks and four NOT_AVAILABLE checks; the third explanatory note in `warnings_detail` is product-design context. September has seven warning rows summarized into three operational categories; October has five warning rows summarized into two categories. The earlier script wording implying a June count mismatch was corrected. Four evidence-backed interpretation tests and two existing safety tests passed. See `data/readiness/project_closure_2026_11/monthly_validation_status_warning_reconciliation_2026_12_04.md`.


## Class 5 report-semantic correction ? 4 December 2026

The v5 monthly report copy set contains 29 reports. Nineteen reports with Class 5 references carry the required interpretation-under-review note; fourteen reports had 22 overconfident confirmed-Coastal-label occurrences corrected. Numeric token sequences remain identical to v4. Source reports, v4 copies, production CSV/GeoPackages and raw HDF5 were not modified. Three Class 5 regression tests were added. See `data/readiness/project_closure_2026_11/monthly_validation_class5_semantics_reconciliation_2026_12_04.md`.


## Class 5 percentage reconciliation ? 4 December 2026

Fourteen national Class 5 percentage statements (May 2023?June 2024) were reconciled against monthly CSV `total_pixels` denominators. Thirteen matched; June 2023 was corrected in the v6 copy from 0.84% to 0.82% because 8,817 / 1,070,304 = 0.8238%. Thirty-three governorate-level percentages from January?April 2023 matched. Source reports, v5 copies, production CSV/GeoPackages and raw HDF5 were not modified. Three percentage regression tests were added. See `data/readiness/project_closure_2026_11/monthly_validation_class5_percentage_reconciliation_2026_12_04.md`.


## April 2025 Phase4DO.4 recheck reconciliation ? 4 December 2026

The original Phase4DO.4 audit recorded two tracking failures. A later recheck recalculated from the same raw HDF5 and boundary inputs and passed all three tracking pixels, with zero national radiance, governorate radiance and QA/Num failures. The earlier failure result is superseded. The status-audit script now prioritizes `_recheck` evidence, and a new v2 audit output records the updated evidence. See `data/readiness/project_closure_2026_11/monthly_validation_april_2025_phase4do4_recheck_2026_12_04.md`.


The scientific gate audit writer was hardened on 4 December 2026 to refuse overwriting either existing output and to preflight the JSON/Markdown pair before writing. Regression tests cover preservation and fresh-pair creation. Latest full suite before MOD10CM QA-key audit: **375 passed, 0 failed, 0 errors** in 103.00 seconds. See `data/readiness/project_closure_2026_11/scientific_gate_audit_output_safety_fix_2026_12_04.md`.


## MCD19A2 AOD valid-range guide cross-check ? 4 December 2026

The official NASA MODIS-Land C6.1 V3.1 guide repeats the internal conflict: Section 2 states maximum AOD 6.0, while Table 5.3 lists raw 8000. Local granules declare 6000 and the pilot maximum is 4000, so the existing pilot has zero range-policy population impact. Use per-granule SDS metadata and keep NASA clarification open. See `data/readiness/project_closure_2026_11/mcd19a2_aod_range_official_guide_crosscheck_2026_12_04.md`.


## MOD10CM Collection 6.1 QA-key consistency audit ? 4 December 2026

The MOD10CM `Snow_Spatial_QA` mapping was cross-checked against the NSIDC C6.1 User Guide and the embedded HDF metadata in all 29 monthly granules. All 29 acquisition-manifest hashes match; all 29 files declare `0=good quality`, `1=other quality`, `valid_range=[0,1]`, and `_FillValue=255`. The current LAADS file-spec page displays the reverse key, which conflicts with the dataset-specific User Guide and the local granule attributes. No local QA reversal bug was found; no QA mapping or snow metric was changed. A read-only audit and regression tests were added. See `data/readiness/project_closure_2026_11/mod10cm_qa_key_consistency_audit_2026_12_04.md`.

Latest full repository suite after this audit: **379 passed, 0 failed, 0 errors** in **98.73 seconds**. Eight warning instances remain: one external `python-dateutil` deprecation and seven existing legacy invalid-escape syntax warnings. Ruff check, Ruff format check, and Python compilation passed. The release remains `PARTIALLY_COMPLETE`; no scientific gate was closed by this metadata consistency audit.


## MCD19A2 AOD range-policy correction ? 4 December 2026

A policy mismatch was found in the v3 pilot script: the published C6.1 User Guide range `[-100, 8000]` was primary, while the project decision required per-granule SDS `valid_range` `[-100, 6000]` to be primary. The script now fails closed if either AOD SDS lacks a valid per-granule range, applies those attributes for primary validity and dust-model counts, and keeps the User Guide range as sensitivity-only. New v4 outputs were generated; v3 was preserved. The raw maximum was 4000 with zero values above 6000; strict records remain 414,899 and dust-model best-quality records remain 6. All shared v3/v4 values match across 14 governorates and 72 orbit-governorate rows. See `data/readiness/project_closure_2026_11/mcd19a2_range_policy_implementation_reconciliation_2026_12_04.md`.

Latest full repository suite after the policy correction: **384 passed, 0 failed, 0 errors** in **97.90 seconds**. Eight warning instances remain: one external `python-dateutil` deprecation and seven legacy invalid-escape syntax warnings. Ruff check, Ruff format check, and Python compilation passed. The independent dust validation gate remains open; six MAIAC dust-model records are algorithmic classifications, not independent dust observations.


## Snow, calibration-lineage and Class 5 integrity recheck ? 4 December 2026

The read-only recheck verified all 29 Snow-Covered monthly arithmetic and quantile invariants, all 116 existing summary reconciliation checks, and 406 unique QA/platform plus cross-product governorate-month records. Class 5 has 14 governorate aggregates across 29 months (258,654 of 31,038,816 pixel-months; 0.833324%), not 406 governorate-month rows; surface and QA0 partition errors remain zero. Calibration lineage reconciles 92/92 VNP46A1 and 104/104 VNP46A2 anomaly-window inputs to CMR, but CMR does not expose the corrected LUT identifier. The three new regression tests cover these invariants. Full suite: **387 passed, 0 failed, 0 errors** in **121.00 seconds**. Independent dust/snow validation, corrected-LUT provenance, and cross-platform comparability remain open. No raw or production data were modified.


## VNP46A3 acquisition provenance and downloader manifest safety ? 4 December 2026

The 2023 acquisition inventory and download manifest reconcile 24/24 unique granules; all 24 SHA-256 hashes and byte sizes match local raw files. The full local archive contains 58 monthly granules; 34 are later-month files outside the 2023 inventory scope. Each of the 58 raw files has exactly one processing metadata record, with matching filename period / `PGE_StartTime` and `NumberofInputGranules` / VNP46A2 pointer count. The 3,426 daily InputPointer IDs are unique. Missing dates previously counted against a theoretical full-calendar comparator (42 A1, 60 A2) remain unresolved, but are not asserted as missing-required inputs because completeness for every calendar day is not a validated requirement.

The downloader fixed-manifest writer was hardened: destination preflight now occurs before authentication/network activity, existing final or `.tmp` files are preserved, and a new manifest is written exclusively to a staged file before promotion. Three regression tests cover these cases. Focused downloader suite: **21 passed**; Ruff check, Ruff format check and py_compile passed. The downloader was not executed. No raw or production data changed. See `data/readiness/project_closure_2026_11/vnp46a3_acquisition_provenance_and_manifest_safety_2026_12_04.md`. Release remains `PARTIALLY_COMPLETE`.


Full repository suite after the downloader manifest safety repair and closure-status synchronization: **390 passed, 0 failed, 0 errors** in 115.50 seconds. Eight warnings remain (one external python-dateutil deprecation and seven existing legacy invalid-escape SyntaxWarnings). The test suite was run with plugin autoload disabled because the installed external LangSmith pytest entry point has a missing `requests_toolbelt.adapters.ssl` dependency.


Acquisition no-overwrite promotion hardening (2026-12-04): six acquisition scripts now use atomic same-directory hard-link promotion that refuses to replace an existing final path. Regression tests cover normal promotion, a competing destination appearing after preflight, and cross-directory rejection. Full repository suite after this repair: **393 passed, 0 failed, 0 errors** in 105.18 seconds. Ruff check, Ruff format check, and Python compilation passed for the eight changed/new Python files. No acquisition/network activity was performed.


Expanded acquisition no-overwrite hardening (2026-12-04): all 24 executable acquisition callers now use the shared atomic same-directory hard-link promotion helper. This includes the 17 monthly VIIRS scripts, both branches of the 2023 resumable downloader, and six auxiliary pilot downloaders. Direct-script and package import modes are supported. Four new regression tests and updated AST safety tests pass; targeted suite: 50 passed. Full repository suite: **394 passed, 0 failed, 0 errors** in 137.25 seconds. Ruff check, Ruff format check, and Python compilation passed. No acquisition/network activity was performed.

## 2026-12-04 ? Phase 4E.1 output overwrite guard

Fixed `scripts/audit_4e_1.py`: a pre-existing audit output directory now blocks execution instead of merely logging a warning and continuing to overwrite fixed-name evidence. Regression coverage added. Full suite: **395 passed, 0 failed, 0 errors**. Existing 12 historical audit files were preserved. Evidence: `data/readiness/project_closure_2026_11/audit_4e_1_fixed_output_guard_2026_12_04.md` and `.json`. Release remains **PARTIALLY_COMPLETE**.

## 2026-12-04 ? Legacy audit output guards

Fail-closed output-directory protection was added to Phase 4M.1, 4O.1, 4Q.1, and 4BB.1 audits. The 13 existing Phase 4M.1 evidence files were preserved. Regression tests added. A full-suite run exposed and led to correction of a stale nested manifest pointer; see `data/readiness/project_closure_2026_11/legacy_audit_output_guard_and_manifest_sync_2026_12_04.md`.


## 2026-12-04 ? Exclusive monthly run-directory guards

`spatial_pilot_2024_08.py`, `spatial_pilot_2024_09.py`, and `audit_2024_07_4cn1.py` now reserve run/output directories exclusively and create execution logs with exclusive mode. Do not treat the historical scripts as safe to rerun against production destinations; this repair changes collision behavior only. Latest full suite: 402 passed, 0 failed, 0 errors (98.37 seconds; eight existing warnings).


## 2026-12-04 ? Later spatial-pilot and audit directory guards

October 2024?May 2025 spatial-pilot scripts now use exclusive output-directory creation and exclusive execution-log creation. Phase 4CM.1 uses collision-safe audit-run allocation; Phase 4DO.1 rejects any existing audit directory and creates its log exclusively. Latest full suite: 412 passed, 0 failed, 0 errors (131.40 seconds; eight existing warnings). No production processing was run.


## 2026-12-04 ? Legacy 2023 directory collision guards

Five 2023 spatial pilots, three readiness preflights, and the quality-assessment runner now reserve output directories exclusively. This prevents reruns from reusing populated or empty historical destinations and prevents truncating the existing quality-assessment log. Existing evidence was preserved; no production script was run. Full suite: 421 passed, 0 failed, 0 errors (117.66 seconds; nine warnings).


## 2026-12-04 ? Phase 3 and early preflight directory guards

June?August 2023 readiness preflights and Phase 3.1/3.2 now reserve their output directories exclusively. Existing Phase 3 reports and August readiness evidence were preserved. No production script was run. Latest full suite: 426 passed, 0 failed, 0 errors (108.68 seconds; ten warnings).


## 2026-12-04 ? Legacy reconciliation and Phase 4 runner directory guards

January?March 2023 reconciliation scripts and five early Phase 4 runners/audits now reserve fixed output directories exclusively. Existing reconciliation, Phase 4D.2, and Phase 4E evidence was preserved. No production script was run. Latest full suite: 434 passed, 0 failed, 0 errors (136.32 seconds; thirteen warnings).


## 2026-12-04 ? Phase 4DO/4DR/4W fixed evidence-directory guards

Six legacy audit/preflight scripts now exclusively reserve their fixed evidence directories before any output write. Existing evidence was preserved; no production/audit script was run. Latest full suite: 440 passed, 0 failed, 0 errors (107.63 seconds; thirteen warnings).

## Retrospective provenance receipts and environment inventory ? 4 December 2026

Three retrospective file-provenance receipts were added under `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/` for PIP threshold sensitivity, temporal diagnostics, and the six schema-harmonized table families. Their current source, input, and output byte sizes/SHA-256 hashes were independently rechecked with zero mismatches (63, 6, and 137 file records respectively). The receipts explicitly mark original command, execution timestamp, and original runtime environment as `NOT_RECORDED`; they document current byte identity only and are not original execution receipts. No builder was rerun and no CSV/HDF5/production output was changed.

A separate read-only environment inventory in the same directory covers 360 Python files, 51 import roots (31 standard-library, 8 local, 12 third-party), zero AST parse errors, and no unresolved third-party import roots in the observed workstation. No dependency specification or lockfile was found. Installed versions are observations, not pins; no clean-room install or end-to-end rebuild is claimed. The project root has no Git metadata directory, so commit/working-tree provenance is unavailable. No packages were installed or removed, and no network, credentials, or `.env` contents were accessed.

These retrospective records improve present-day file traceability but do not close scientific gates or the clean-environment reproducibility limitation. Release remains `PARTIALLY_COMPLETE`.

## Python environment compatibility check ? 4 December 2026

A read-only `python -m pip check` returned exit code 1 and reported 11 dependency-conflict lines plus three invalid distribution remnants (`~aker`, `~illow`, `~jango`). The conflicts are in workstation-wide installed packages; none of the 12 direct third-party import roots identified in the project's 360-file static scan appears as a conflicting package name in this output. This is only a direct-import screen, not a complete transitive dependency analysis. The external LangSmith pytest plugin issue is consistent with the broader LangChain/LangSmith mismatch; project tests continue with third-party plugin autoload disabled. No package was installed, removed, upgraded or downgraded, and no invalid remnants were deleted. Do not repair the global environment blindly. Clean-room installation and a project dependency lock remain unproven. See `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/pip_check_environment_compatibility_2026_12_04.md` and `.json`.

## Direct dependency and import-path audit ? 4 December 2026

A bounded AST scan covered 457 Python files (255 scripts, 105 tests, 97 other project files) with zero parse errors. Ten third-party import roots are used directly in the scripts tree: GeoPandas, h5py, NumPy, pandas, PyHDF, pyproj, Rasterio, requests, SciPy, and Shapely. `pytest` and `affine` appear in the tests tree only (affine is also a Rasterio transitive dependency). All 12 imports passed a current-workstation smoke test under Python 3.13.2. The two PIP/national raw-summary builders directly import GeoPandas, h5py, NumPy and Rasterio; temporal diagnostics and schema harmonization use standard-library/local helpers in their builder entrypoints.

The 29 import-safety test files now pass 46/46 tests. Their first isolated run exposed two failures in `update_closure_status_mcd19a2_range_discrepancy.py` because a top-level helper import failed when the script was loaded by file path from the repository root. The script now prefers the package import and falls back for direct script execution. A direct-script import smoke check also passed without calling `main()`. The full suite after this correction passed 510 tests, with 13 warnings, in 112.60 seconds.

This does not resolve the missing dependency lockfile or workstation-wide `pip check` conflicts. No packages were changed, and no clean-room install or end-to-end rebuild is claimed. See `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/project_direct_dependency_audit_2026_12_04.md` and `.json`.

## Installed dependency-closure metadata check ? 4 December 2026

A recursive check of installed package metadata from the 10 production import roots and two test-only roots traversed 29 distributions and evaluated 36 active `Requires-Dist` edges for the current Python 3.13.2 / Windows environment. It found zero missing distributions and zero installed-version/specifier mismatches. All 11 lines reported by the whole-workstation `pip check` involve packages outside this observed project dependency closure. This narrows the interpretation: the project's current installed direct dependency closure is internally satisfied, while the global workstation environment remains inconsistent. The metadata check does not exercise dynamic imports, optional extras or other platform markers, and it does not prove a clean-room install or end-to-end rebuild. No packages changed. See `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/project_dependency_closure_check_2026_12_04.md` and `.json`.

## Dynamic imports and external process paths ? 4 December 2026

A bounded AST review of the 255 Python files under `scripts/` found one dynamic source-module loader and eight actual subprocess call sites. The dynamic loader is the high-tail monthly trajectory audit, which imports its temporal-persistence source inside its build function and is covered by a passing focused test. Three acquisition launchers use `sys.executable` to invoke January?March 2024 acquisition scripts; five historical preflights call `git status`. Git is present on the workstation PATH. No explicit `gdalinfo`, `ogr2ogr`, `ogrinfo`, `qgis`, or `qgis_process` CLI invocation was found; Rasterio's GDAL library dependency remains relevant.

The 67-test focused group for dynamic loading, fixed-output/backup guards, and legacy import safety passed with zero failures. Acquisition launchers were not executed; `.env` was not read; no credentials, network, Git subprocess, builder, or production output was touched. This remains a static operational-path audit, not a proof of every runtime branch. See `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/operational_path_audit_2026_12_04.md` and `.json`.

## VNP46A3 acquisition-script safety repairs ? 4 December 2026

Static review identified and repaired three transfer/output safety gaps: March Phase 4AA now refuses any pre-existing output directory before writing fixed-name evidence; existing March raw granules must match trusted Phase 4AA size/SHA-256 anchors (both current files were read-only verified); and February/March reject HTTP 206 because neither requests byte ranges. January's 206 handling remains protected by exact expected full-granule byte-size validation. Focused acquisition regression tests passed **87/87**. The full suite after these code repairs passed **514/514** in 101.58 seconds, with 13 warnings. No launcher or downloader was executed, no credentials/network were accessed, and no raw or production data was modified. See `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/vnp46a3_acquisition_script_guard_repair_2026_12_04.md` and `.json`. New downloads still do not have a provider-supplied checksum embedded in the February/March scripts; local SHA-256 and HDF5 structural validation are not equivalent to independent provider checksum verification.

## VNP46A3 pre-promotion HDF5 validation repair ? 4 December 2026

A static control-flow audit found that the January, February and March 2024 acquisition scripts did not consistently validate HDF5 structure before final-path promotion. February/March performed the five-dataset and 2400?2400 shape checks only after the `.part` file had already been promoted into `data/raw/rasters/`; January relied on byte size and did not perform equivalent local HDF5 checks. January's transfer exception handler also left a partial `.part` file. All three scripts now validate a readable HDF5 container, the expected `HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields` group, all five required datasets and exact 2400?2400 dimensions while the payload is still staged. January also validates existing same-size granules before accepting them and removes `.part` files on transfer exceptions. The later detailed metadata inspection remains as a second evidence pass. Synthetic fixture tests cover valid, missing-dataset, wrong-shape and corrupt containers. Focused tests: **94 passed**; full suite: **521 passed, 0 failed, 0 errors, 13 warnings** in 102.87 seconds. No launcher/downloader, network, credentials, raw HDF5 or production output was touched. The checks are structural, not scientific pixel validation or provider checksum verification. Evidence: `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/vnp46a3_pre_promotion_hdf5_validation_repair_2026_12_04.md` and `.json`.

## VNP46A3 pre-promotion full-chunk readability guard ? 4 December 2026

A synthetic HDF5 fault-injection test found that a file with valid metadata and dimensions but a corrupted compressed dataset chunk passed the metadata-only validator; directly reading that chunk raised an HDF5 `OSError`. The validator in the January, February and March 2024 acquisition scripts now reads every required dataset in 256-row windows while it is still staged as `.part`, forcing all allocated chunks to be read before SHA-256 calculation and no-overwrite promotion. Tests cover valid sparse HDF5, missing dataset, wrong dimensions, corrupt container and deliberately corrupted gzip/Fletcher32 chunk for all three scripts. Focused safety group: **97 passed**; full suite: **524 passed, 0 failed, 0 errors, 13 warnings** in 102.00 seconds. Ruff check on all touched scripts/tests passed. No launcher/download, network, credentials, raw HDF5 or production output was touched. This proves allocated-chunk readability, not scientific pixel correctness, calibration, LUT provenance, or independent provider checksum. Evidence: `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/vnp46a3_pre_promotion_full_chunk_read_guard_2026_12_04.md` and `.json`.

## VNP46A3 HTTP transfer length/status guard ? 4 December 2026

January's full-object downloader now rejects unsolicited HTTP `206 Partial Content` because it does not issue Range requests. All three January?March scripts use strict `Content-Length` parsing: absent is allowed; present values must be non-empty ASCII decimal integers, and the staged byte count must match?including a declared zero. January's independent exact expected-size check remains mandatory; February/March catalog sizes are approximate and are not treated as exact. Regression tests cover absent, zero, leading-zero, blank, whitespace, negative, signed, decimal, alphanumeric and non-ASCII digit headers. Focused safety suite: **100 passed**; full suite: **527 passed, 0 failed, 0 errors, 13 warnings** in 101.92 seconds; Ruff passed. No network, credentials, launchers, downloads, raw HDF5 or production outputs were touched. `Content-Length` is not an independent provider checksum. Evidence: `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/vnp46a3_http_transfer_length_status_guard_2026_12_04.md` and `.json`.

## VNP46A3 HTTP response/session lifecycle guard ? 4 December 2026

The January?March 2024 acquisition scripts now close each obtained streaming HTTP response in a per-granule `finally` block, including status branches, `continue` paths and exceptions; each requests Session is explicitly closed after its acquisition loop. This repairs January's missing explicit response close and February/March's close-only-after-success behavior. Existing staging cleanup, full HDF5 chunk-read validation and no-overwrite promotion remain intact. Focused acquisition safety suite: **103 passed**; full suite: **530 passed, 0 failed, 0 errors, 13 warnings** in 102.16 seconds; Ruff passed. Regression is structural/AST-based and no real HTTP was used. No raw HDF5 or production output changed. Evidence: `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/vnp46a3_http_response_session_lifecycle_guard_2026_12_04.md` and `.json`.

## VNP46A3 staged-file flush/fsync guard ? 4 December 2026

The January?March 2024 acquisition scripts now explicitly call `f.flush()` and `os.fsync(f.fileno())` after streaming and before closing, size checks, full HDF5 chunk validation, SHA-256 calculation and no-overwrite promotion. This strengthens the staged-file durability boundary before a payload can enter the raw destination. Focused acquisition safety suite: **106 passed**; full suite: **551 passed, 0 failed, 0 errors, 13 warnings** in 102.67 seconds; Ruff passed. The regression checks AST ordering and does not simulate power loss or hardware failure. `fsync` requests an OS file flush, not an absolute hardware durability guarantee. No network/download or raw/production changes occurred. Evidence: `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/vnp46a3_staged_file_flush_fsync_guard_2026_12_04.md` and `.json`.

## VNP46A3 atomic-promotion interruption recovery ? 4 December 2026

The shared no-overwrite hard-link promotion now has a narrowly scoped recovery path for interruption after destination-link creation but before `.part` removal. Before rejecting an existing staging name, January?March 2024 acquisition scripts verify whether the stage and destination are both regular, non-symlink files referring to the same underlying file via `os.path.samefile()`. Only that proven duplicate staging name is removed. Different files, symlinks, or stage-only states remain untouched. If staging unlink fails after the destination link is created, the destination is treated as committed only after the same-file check; the leftover staging name is recoverable on the next run. Focused acquisition tests: **111 passed**; full suite: **551 passed, 0 failed, 0 errors, 13 warnings** in 102.67 seconds; Ruff passed. Fault injection tested unlink failure and recovery, but did not simulate hard process termination or power loss. No Windows directory-handle flush protocol or absolute power-loss durability is claimed. Evidence: `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/vnp46a3_atomic_promotion_interruption_recovery_2026_12_04.md` and `.json`.

## January 2024 acquisition final-status reconciliation ? 4 December 2026

A correctness defect was fixed in `scripts/acquire_2024_01.py`: the previous final status considered only authentication blockers and could report `ACQUIRED_AND_VERIFIED` even when a target granule row had `FAILED_HTTP_*`, `FAILED_EXCEPTION`, or `FAILED_SIZE_MISMATCH`. The new `all_targets_verified()` gate requires exactly one row for each expected tile and permits only `EXISTING_VERIFIED` or `DOWNLOADED_AND_VERIFIED`. Missing, duplicate, extra, or failed rows now force final status `FAILED`. The summary includes target count, manifest row count and explicit gate status. Focused acquisition tests: **118 passed**; full suite: **551 passed, 0 failed, 0 errors, 13 warnings** in 102.67 seconds; Ruff passed. No launcher, network, credentials, raw HDF5 or production output was accessed or changed. Direct CSV/JSON deliverable-write atomicity remains a separate audit item. Evidence: `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/vnp46a3_january_final_status_reconciliation_2026_12_04.md` and `.json`.

## VNP46A3 acquisition deliverable atomic-write guard ? 4 December 2026

The January, February and March 2024 acquisition scripts previously wrote final CSV/JSON/Markdown deliverables directly, and February/March also wrote execution logs and SHA-256 manifests directly. January's live execution log was streamed into its final filename. Added `atomic_write_bytes()` / `atomic_write_text()` in `scripts/safe_acquisition_io.py`: same-directory staging, complete write, flush, file `fsync`, then atomic `os.replace`; failed stages are cleaned and a prior destination remains intact. Migrated all 12 static deliverables across the three months. January's live log now streams to `.part`, flushes and `fsync`s, then is published with no-overwrite hard-link promotion. Focused suite: **122 passed**; full suite: **551 passed, 0 failed, 0 errors, 13 warnings** in 102.67 seconds; Ruff passed. Fault injection verified replace failure preserves the previous file and removes the failed stage. This is per-file atomicity, not a multi-file transaction or directory-entry power-loss guarantee. A crash during January live logging leaves a `.part` file and blocks silent rerun. No launcher, network, credentials, raw HDF5 or production output was accessed or changed. Evidence: `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/vnp46a3_acquisition_deliverable_atomic_write_guard_2026_12_04.md` and `.json`.

## VNP46A3 CSV atomicity and interruption-recovery re-audit ? 4 December 2026

A re-audit corrected the previous atomic-write report: seven direct CSV writes had been missed. They are now migrated too, bringing the total to **19 atomic static deliverables** across January, February and March 2024, plus January's separately staged live execution log. All `DataFrame.to_csv()` calls in the three acquisition scripts are regression-tested as direct payloads to `atomic_write_text()`. Focused acquisition safety tests: **124 passed**; full suite: **551 passed, 0 failed, 0 errors, 13 warnings** in 102.67 seconds; Ruff passed.

Interruption handling remains deliberately fail-closed: a raw `.part` without destination is preserved and blocks retry; only same-inode destination/stage pairs are automatically reconciled. Existing January/February/March evidence output directories block rerun rather than silently resuming or overwriting partial evidence. Manual review is required for interrupted evidence packages. Atomicity is per file, not across the whole package. No acquisition launcher, network, credentials, raw HDF5 or production output was accessed or changed. Evidence: `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/vnp46a3_acquisition_csv_atomicity_interruption_recovery_2026_12_04.md` and `.json`.

## VNP46A3 January?March 2024 acquisition ledger/raw-file reconciliation ? 4 December 2026

A read-only reconciliation compared all six January, February and March target granules against their source-manifest rows, summary JSON references, local byte sizes and SHA-256 values. **6/6 raw granules exist and match both size and SHA-256; 6/6 manifest rows map to the expected tiles and summaries; zero target `.part` files, missing files, duplicate/extra product-date granules, or hash mismatches were found.** February and March deliverable SHA-256 manifests enumerate all six other files in each phase directory; **12/12** recorded file size/hash checks pass. January has no separate deliverable SHA manifest; its source manifest contains both granule hashes. The different month-level status strings (`ACQUIRED_AND_VERIFIED` vs `ACQUIRED_AND_VALIDATED`) are vocabulary differences, not data mismatches. The audit is local ledger-to-file reconciliation, not independent NASA checksum or scientific validation. No live acquisition, network, credentials, raw HDF5 or production output was accessed or changed. Evidence: `scratch/science_gate_recheck_20261204/retrospective_provenance_receipts/vnp46a3_jan_mar_acquisition_ledger_raw_reconciliation_2026_12_04.md` and `.json`.


- Script execution-context and safe-write audit (4 December 2026): corrected the temporal diagnostics builder to derive the project root from `__file__` rather than a workstation-specific absolute path. Eight targeted scripts passed AST parsing. Temporal diagnostics and temporal-semantics evidence use staged output publication; the atomic writer uses same-directory temp + fsync + replace. The QA/LWM sensitivity builder still has a documented partial-directory interruption risk; it was not rerun or modified. Evidence: `data/readiness/project_closure_2026_11/script_execution_context_safe_write_audit_2026_12_04.md`. Focused validation: 24 passed; release remains PARTIALLY_COMPLETE.

- Staged output-set recovery audit (4 December 2026): verified forward recovery after partial promotion, cleanup recovery, promotion of a flushed temporary journal, and fail-closed behavior for corrupt outputs, orphan staging directories, malformed temporary journals, unsafe names, and unexpected staged entries. Added two regression tests for orphan/malformed states. Recovery tests: 21 passed. Orphan/malformed states are preserved for manual inspection; no project output directory was recovered or modified. Evidence: `data/readiness/project_closure_2026_11/staged_output_set_recovery_state_audit_2026_12_04.md`.

## Closure-status integrity audit ? 5 December 2026

Added a duplicate-key-rejecting closure-status auditor and five regression tests. The pre-publication check passed 6/6: release remains PARTIALLY_COMPLETE, duplicated manifest pointers agree, v236 verifies 2,238/2,238 files, seven recent evidence pairs exist and parse, and full/focused test records remain distinct. The audit does not rewrite historical records or change scientific gates. Five tests passed; Ruff, format and py_compile passed. Evidence: `data/readiness/project_closure_2026_11/closure_status_integrity_audit_2026_12_05.md`.

## Scientific gate evidence integrity audit ? 5 December 2026

A local audit verified all eight evidence files referenced by the scientific gate reconciliation against recorded byte sizes and SHA-256 hashes (8/8 match). All six gate keys and dispositions remain unchanged: calibration LUT provenance, independent snow residual validation, independent dust residual validation, and cross-platform comparability remain open; Class 5 semantics and QA/Num field separation remain resolved within their audited scope. `all_preconditions_pass` is not equivalent to all scientific gates being closed. Release remains PARTIALLY_COMPLETE. Four regression tests passed; Ruff, formatting and compilation checks passed. Evidence: `data/readiness/project_closure_2026_11/scientific_gate_evidence_integrity_audit_2026_12_05.md`.


## AERONET Migal / MCD19A2 ground-AOD collocation

- Raw daily and all-point SDA Level 2.0 responses: data/raw/aerosol/aeronet_migal_sda_level2_daily_2023_2025/; verify both SHA-256 values against source_manifest.json.
- The audit is offline and read-only with respect to source and production data: python scripts/audit_aeronet_migal_maiac_collocation_20261205.py --output-dir scratch/aeronet_migal_maiac_collocation_reproduction_NEW. Choose a new, nonexistent output directory.
- It samples the Migal location from the 116 existing MCD19A2 C6.1 h20v05 granules at pixel row 811, column 1170; keeps only clear-land best-quality AOD_QA observations; matches the nearest AERONET solar Level 2.0 observation within 30 minutes of the orbit interval midpoint; adjusts AERONET AOD500 to 550 nm using the reported total Angstrom exponent; and collapses to one closest match per date.
- 50 unique date pairs; 81 orbit-level matches; 28 orbit slices skipped because matching time metadata was absent. All 96 retained MAIAC observations use aerosol model 0 (background), with zero dust-model observations. This is regional daytime AOD consistency only, not dust-specific or nighttime VIIRS validation.



## MCD19A2 ScienceQualityFlag semantics

- Local metadata check: 232/232 MCD19A2 C6.1 sample granules have ScienceQualityFlag=Not Investigated, AutomaticQualityFlag=Passed, and AutomaticQualityFlagExplanation="output file is created and good".
- NASA LDOPE states that Not Investigated is the default ScienceQualityFlag for Land products; it may be updated by the science team for products, versions, domains, granules or tiles. This value is not a failure and is not a pass; it means no product-specific science assessment is recorded in that metadata field.
- Official source: https://landweb.modaps.eosdis.nasa.gov/help/sciqaflag. The flag must remain documented but must not be used as the sole reason to reject the product or as independent validation.



## VNP46A3 Syria calibration-event exposure

- The 58 monthly granules (29 months ? h21v05/h22v05) have InputPointer strings that reconcile exactly to the daily-input ledger.
- The NASA calibration event windows overlap 19 August dates in both daily products, 27 September VNP46A1 dates, 28 September VNP46A2 dates, and five October VNP46A2 dates.
- A Syria pixel-center footprint summary finds no simple national mean collapse in August?October 2024 relative to July, but this descriptive monthly composite statistic and high QA0 percentages do not establish that the calibration issue had no effect.
- Corrected-LUT lineage and pixel-level original-versus-reprocessed comparison remain unavailable. Do not alter production outputs based on this screening.
- Evidence: data/readiness/project_closure_2026_11/vnp46a3_syria_calibration_exposure_2026_12_05/.



## Local daily-file LUT metadata probe

- Local sample: 10 VNP46A1 and 2 VNP46A2 granules. VNP46A1 ReprocessingActual/Planned are literal placeholders; ScienceQualityFlag is absent and explanation unknown. VNP46A2 sample has no reprocessing/science-quality fields.
- Later production timestamps and PGE versions do not prove corrected-LUT use. The sample is sparse and not the full event-window input set.
- Evidence: data/readiness/project_closure_2026_11/vnp46a3_syria_calibration_exposure_2026_12_05/vnp46a3_local_daily_input_lut_metadata_probe_2026_12_05.md.



## GHCN-Daily Syrian snow-depth follow-up

- The official GHCN-Daily station/element inventory contains seven Syria-coded SNWD station rows; two nonmissing 2023 values were found (Hama 391 mm and Damascus International 871 mm).
- Both source flags are S (GSOD) and reconcile to the corresponding GSOD SNDP values. Each station has only one nonmissing GSOD snow-depth day in 2023, with warm temperatures, zero precipitation, no encoded weather phenomenon, and same-day MOD10A1F direct snow-free observations in the point-centred 3?3 neighborhood.
- Treat these values as anomalous and uncorroborated, not ground truth. The separate GHCNh archive audit remains unchanged. Snow-residual validation remains open.
- Evidence: data/readiness/project_closure_2026_11/ghcnd_syria_snow_depth_followup_2026_12_05/.



## Original ISD synoptic-source reconciliation (5 December 2026)

- Read the original-format NOAA ISD Global Hourly station-year CSVs for Hama (40030099999) and Damascus International (40080099999) directly into memory; no source files were retained locally.
- FM-12 AJ1 records contain Hama snow-depth fields of 39 cm on 16 and 19 November 2023 and a Damascus field of 87 cm on 9 December 2023. Unit conversion reproduces the GSOD SNDP values of 15.4 and 34.3 inches respectively; these are not independent archive confirmations.
- The AJ1 condition code is 3 (Trace) while numeric depth is 39/87 cm and snow-depth QC is 1 (passed all QC). WMO 4Esss groups 40039/40087 carry E-prime 0 (ground predominantly covered by ice). These source-level conflicts prevent acceptance as validated snow observations.
- Treat the records as source-traceable but scientifically unresolved. Keep the independent snow-residual gate open; no VIIRS production change.
- Evidence: data/readiness/project_closure_2026_11/ghcnd_syria_isd_original_synoptic_reconciliation_2026_12_05/.



## OGIMET raw SYNOP archive cross-check (5 December 2026)

- Retrieved archived raw WMO SYNOP telegrams for Hama (40030) and Damascus International (40080) for the exact target observations.
- Hama 2023-11-16 06Z and 2023-11-19 00Z carry group 40039 in Section 3 after 333 (the latter has no GSOD SNDP). Damascus 2023-12-09 06Z carries 4//// in Section 1 and 40087 in Section 3 after 333; preserve the distinction.
- WMO E-prime 0 means ground predominantly covered by ice rather than snow. The 39/87 cm depth codes do not prove a snowpack. NOAA ISD AJ1 code 3=Trace remains inconsistent with the numeric depths despite QC=1.
- OGIMET documents getsynop as an archive of raw SYNOP telegrams; it republishes the same WMO message and is not an independent station observation.
- Keep the independent snow-residual gate open. No VIIRS production correction. Evidence: data/readiness/project_closure_2026_11/ogimet_synop_archive_reconciliation_2026_12_05/.


Additional raw Hama SYNOP on 19 November 2023 00Z also contains 40039 (39 cm) in Section 3, matching the ISD AJ1 field; GSOD has no SNDP value for that date. This is a repeated observation in the same station stream, not independent corroboration.



## Damascus International AWOS/METAR context (9 December 2023)

- The separate OSDI airport AWOS/METAR stream reports 12?C/11?C, 9999 m visibility, FEW030/SCT100 and no present-weather precipitation code at 06Z, matching the FM-12 SYNOP air temperature.
- Twenty-two retained hourly METAR messages range from 10?C to 18?C and contain no explicit snow/ice or present-weather precipitation codes. Half-hourly NIL slots mean this is not a continuous record.
- Syrian AIP GEN 3.5 identifies an AWOS at Damascus International. This is a separate reporting stream at the same airport, not a spatially independent site.
- METAR does not measure snow depth or ground cover. Use as weather-context evidence only, not snow ground truth. Snow residual gate remains open; no VIIRS production correction.
- Evidence: data/readiness/project_closure_2026_11/osdi_metar_awos_context_2023_12_09/.



## AOD / VIIRS cross-check field coverage audit (5 December 2026)

- The 406-row month ? governorate key grid is complete (29 months ? 14 governorates; no duplicate keys), but radiance fields are not uniformly available.
- Positive-radiance share/count are missing for all 14 governorates in January?June 2023 (84 rows); the n=322 correlation covers July 2023?May 2025 only.
- Zero-radiance percentage is missing for all 14 governorates in January?July 2023 (98 rows); its n=308 correlation covers August 2023?May 2025 only.
- Q0 percentage is available only January?July 2023; PIP-lit-greater-than-1 percentage is available only April?May 2025.
- Two gap-filled snow-fraction values are missing for Damascus in August 2023 and June 2024.
- These are systematic temporal coverage gaps, not random missingness. Do not impute or call those associations full-period. Reason for the field-availability break is not established.
- Evidence: data/readiness/project_closure_2026_11/aod_viirs_crosscheck_field_coverage_2026_12_05/.



## Full regression suite checkpoint (5 December 2026)

- Full test command: PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q --tb=short.
- Final rerun: **658 passed, 0 failed, 0 errors**, 15 warnings, in 95.05 seconds.
- Warnings: one upstream python-dateutil deprecation and 14 legacy invalid-escape SyntaxWarnings in existing tests.
- A first run exposed one existing exact-wording assertion after the dust-gate text update; the required wording was restored, the focused regression group passed (16/16), and the full suite was rerun cleanly.
- This test result verifies software regression behavior; it does not close the independent dust, snow, LUT, or platform-comparability scientific gates.



## VNP46 calibration LUT provenance reconciliation (5 December 2026)

- Existing NASA CMR UMM records reconcile **196/196** local event-window daily InputPointer granules: 92 VNP46A1 and 104 VNP46A2.
- Filename production timestamps exactly match CMR ProductionDateTime for all 196 records.
- CMR PGEVersion is 2.0.14 for all 92 A1 records and 2.0.5 for all 104 A2 records. The returned CMR UMM metadata has no LUT identifier field.
- Five selected VNP02DNB L1B samples directly expose LUT filenames: 2024-08-13 uses v3.1.0.35_20240809; selected later dates use v3.1.0.36_20240913. This is a sample, not a complete L1B crosswalk for the 196 daily VNP46 records.
- PGEVersion, ProductionDateTime, and later provider update dates are not proof that the corrected LUT was used. The calibration LUT gate remains **OPEN_NOT_CONFIRMED**.
- Focused regression tests: **16 passed, 0 failed**. No network access, downloads, license acceptance, raw-data changes, or production corrections.



## Full regression suite checkpoint ? VNP46 LUT audit (5 December 2026)

- Full suite after the CMR/LUT provenance audit: **662 passed, 0 failed, 0 errors**, 15 warnings, in 92.17 seconds.
- Includes four new regression tests for the 196-record CMR reconciliation.
- Warnings remain one upstream python-dateutil deprecation and 14 existing invalid-escape SyntaxWarnings.
- Passing tests do not close calibration LUT provenance: CMR UMM does not expose a LUT identifier and the five direct L1B samples are not a complete crosswalk.



## Platform-comparability access refresh (5 December 2026)

- Current free disk space measured at **7.197 GB**. The NOAA-20 full 58-granule set is estimated at **4.762 GB**, leaving approximately **2.435 GB**, above the 1.5 GB safety floor by about 0.935 GB. This estimate excludes staging/temporary overhead.
- Storage is no longer the immediate blocker on this simple estimate. LAADS OPeNDAP still returns an Earthdata Login response for anonymous and existing-token requests; LAADS application approval was still pending at that historical checkpoint; the later 6 December polygon-complete subset acquisition supersedes that status.
- Local VNP46A3 covers 29 months ? two Syria tiles (58 granules). The local platform audit reports all 31,038,816 footprint pixels as Suomi-NPP class 0, with zero NOAA-20/NOAA-21 pixels and no local NOAA-20 pilot granules.
- NOAA-21 VJ246A3 remains not found in the recorded CMR searches. This is not proof of absence from every distribution channel.
- Focused tests: **22 passed, 0 failed**; Ruff and py_compile checks pass. Platform comparability remains **OPEN_NO_OVERLAP_DATA**.



## Full regression suite checkpoint ? platform access refresh (5 December 2026)

- Full suite after the platform access/storage refresh: **666 passed, 0 failed, 0 errors**, 15 warnings, in 92.46 seconds.
- Includes four new regression tests for current storage estimates, LAADS authorization gating, and local platform overlap status.
- Warnings remain one upstream python-dateutil deprecation and 14 existing invalid-escape SyntaxWarnings.
- Passing tests do not establish cross-platform comparability; no NOAA-20/21 data have been acquired and the scientific gate remains open.



## AERONET Migal / MAIAC match-window sensitivity (5 December 2026)

- Recomputed the existing 50 date-level AOD550 pairs at nested absolute time-delta limits: 5 min = 45 pairs, 10 min = 48, 15 min = 49, 20/30/60 min = 50.
- Spearman rho is 0.7821 at 5 minutes and 0.7796 at 30 minutes; the association is numerically stable across the tested windows.
- All 50 matched MAIAC observations use the background aerosol model (class 0); none use the MAIAC dust model. AERONET coarse-mode SDA is a size-mode indicator, not chemically specific mineral dust. Migal is outside Syria, and 2025 has only four matched dates.
- This strengthens the regional daytime AOD consistency result only. It does not validate dust attribution or nighttime VIIRS residuals. Dust gate remains **OPEN_NOT_INDEPENDENTLY_VALIDATED**.
- Focused tests: **16 passed, 0 failed**. No source/production data changes or VIIRS corrections.



## Full regression suite checkpoint ? AERONET match sensitivity (5 December 2026)

- Full suite after the AERONET match-window sensitivity audit: **670 passed, 0 failed, 0 errors**, 15 warnings, in 89.00 seconds.
- Includes four new regression tests for nested temporal matching windows and the dust-validation limitation.
- Warnings remain one upstream python-dateutil deprecation and 14 existing invalid-escape SyntaxWarnings.
- Dust-residual validation remains open; this regional daytime AOD sensitivity check is not dust-specific and does not validate nighttime VIIRS residuals.


### NOAA-20 OPeNDAP spatial subset audit (5 December 2026)

Reproduce with `python scripts/audit_noaa20_opendap_spatial_subset_pilot.py`. The script reads the existing `EARTHDATA_TOKEN` from `.env` without logging it, verifies CMR Syria coverage and retrieves six small 50?50 city-centred subsets only. It refuses to overwrite an existing evidence directory, downloads no full granules, accepts no terms, and does not modify production data.

- **NOAA-20 OPeNDAP subset pilot:** the reproducible read-only pilot script is `scripts/audit_noaa20_opendap_spatial_subset_pilot.py`. It reads the existing Earthdata token from `.env` without printing it, verifies CMR Syria coverage and retrieves only six 50?50 city patches. It does not download full granules, accept terms, or modify production data.

- **Earlier bounding-window NOAA-20/SNPP evidence (not complete ADM1 coverage):** `scripts/acquire_noaa20_syria_monthly_opendap_subsets.py` retrieves only the 58 Syria spatial subsets using OPeNDAP DODS binary constraints; `scripts/audit_noaa20_syria_monthly_subset_results.py` independently verifies hashes and computes pooled/month/tile/QA metrics; `scripts/diagnose_noaa20_snpp_mask_differences.py` quantifies quality and Land/Water confusion. All scripts refuse to overwrite existing output sets.


## NOAA-20/Suomi-NPP strict QA0 common-mask interior comparison (5 December 2026)

- Reproduce with `python scripts/audit_noaa20_strict_qa0_common_lwm_interior.py`. This is a read-only analysis of the existing 58 NOAA-20 spatial subsets and matching local Suomi-NPP HDF5 granules; it verifies each NOAA-20 subset's recorded size and SHA-256 before use and refuses to overwrite its three evidence outputs.
- Population: radiance valid on both platforms, QA flag exactly 0 on both, valid Land/Water class on both, and identical class code. Classes 0, 1, 2, 3 and coastal class 5 are retained separately.
- Interior sensitivity: remove class-boundary pixels and their immediate 8-neighbour ring for either platform mask. The strict set contains 55,833,873 pairs versus 66,061,921 QA0/same-class pairs before boundary exclusion.
- Bias remains negative after exclusion (-0.128748 versus -0.136358 nW cm-2 sr-1 before exclusion); the absolute bias reduction is approximately 5.58%. Class dependence persists, particularly class 1. This is not independent calibration validation and does not identify a cause. No raw or production data were changed; the platform gate remains open.
- Evidence: `data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/noaa20_strict_qa0_common_lwm_interior_radiance_audit.md`.


## NOAA-20/Suomi-NPP radiance-tail and hotspot follow-up (5 December 2026)

- Full suite after this follow-up: **720 passed, 0 failed, 0 errors**, 15 warnings in 104.21 seconds. The five new audit scripts passed Ruff, format and py_compile checks; the new regression module is included in the full suite.
- Scope is read-only against the 58 verified NOAA-20 NPZ subsets and paired SNPP HDF5 granules. The same 55,833,873-pair strict QA0/common-valid-LWM/interior population is used. No raw or production data were changed.
- `scripts/audit_noaa20_strict_radiance_tail_sensitivity.py` estimates p99/p99.9 thresholds from a deterministic 1% per-tile-month sample, then counts and sums the above-threshold error contributions exactly over the full strict population. Quantile cutoffs and trimmed sample summaries are estimates, not exact population quantiles.
- `scripts/audit_noaa20_radiance_outlier_localization.py` extracts top-1,000 paired differences and radiance maxima with QA, LWM, Num and tile-pixel coordinates. `scripts/audit_noaa20_persistent_outlier_sites.py` extracts monthly histories for recurring sites. Coordinates use HDF-EOS geographic tile metadata and pixel centers.
- `scripts/audit_noaa20_observation_count_sensitivity.py` stratifies the strict paired sample by minimum platform Num and by Num difference. Pooled correlation between radiance difference and Num difference is near zero; Num is not a replacement for the QA flag.
- `scripts/audit_noaa20_hotspot_neighborhood_conservation.py` compares 1x1, 3x3 and 5x5 windows around five selected recurrent hotspots. Neighborhood aggregation reduces but does not eliminate the local paired sum difference. This selected-site sensitivity is not a representative Syria-wide estimate and does not prove a specific geolocation, point-spread or resampling cause.
- Consolidated report: `data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/noaa20_radiance_tail_outlier_hotspot_followup_2026_12_05.md`. Each script refuses to overwrite its fixed evidence outputs; reruns require a fresh versioned output location or a verified backup plan.
- No correction factor was estimated or applied. The NOAA-20/SNPP platform gate remains `OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION`; independent calibration validation remains outstanding.


## NOAA-20/Suomi-NPP hotspot radiance-centroid displacement follow-up (5 December 2026)

- Full suite after this diagnostic: **723 passed, 0 failed, 0 errors**, 15 warnings in 101.14 seconds. The centroid script and updated regression tests pass Ruff, format and py_compile checks.
- `scripts/audit_noaa20_hotspot_radiance_centroid_shift.py` tracks five recurrent high-outlier centers over 29 months in 3x3/5x5 windows, with raw and within-window-median-subtracted radiance weights. It uses the same strict QA0/common-LWM/interior mask and verifies all 58 source subset hashes.
- Across the selected sites, the 5x5 median NOAA-20-minus-SNPP column-centroid shift is +0.238 pixel (raw) and +0.258 pixel (background-subtracted); the raw column shift is positive in 78.6% of site-months. One selected hotspot shows a much smaller shift, so this is not a uniform offset.
- This is a selected high-outlier-site diagnostic, not a Syria-wide geolocation estimate. A centroid shift can reflect point-spread/spatial response, registration, resampling, compositing, angular response or real temporal change; it does not prove geolocation error. No correction or production change was made.
- Evidence: `data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/noaa20_hotspot_radiance_centroid_shift.md` and `noaa20_hotspot_radiance_centroid_followup_2026_12_05.md`. The fixed-output script refuses to overwrite existing evidence.


## NOAA-20/Suomi-NPP hotspot spatial cross-correlation follow-up (5 December 2026)

- Full suite after this diagnostic: **727 passed, 0 failed, 0 errors**, 15 warnings in 118.43 seconds. Four focused regression tests passed; Ruff check, Ruff format check and py_compile passed for the new script/test.
- Reproduce with scripts/audit_noaa20_hotspot_spatial_cross_correlation.py. The script verifies size and SHA-256 for all 58 NOAA-20 subsets, checks platform identifiers, and uses the same strict QA0/common-LWM/interior mask as the centroid analysis.
- The analysis covers five selected recurrent outlier sites, 29 months and 3x3/5x5/7x7 windows. It tests the nine integer offsets from -1 to +1 in each array axis; the minimum valid paired sample counts are 5, 9 and 15 for the three window sizes.
- Zero offset is best in 87/145, 103/145 and 108/145 windows respectively. The most frequent nonzero column offset is -1: 36/58, 31/42 and 27/37 nonzero-offset windows respectively. The sign convention compares NOAA-20 at (row,col) with SNPP at (row+dy,col+dx); it is an array-sampling relation, not a geolocation correction vector.
- Median correlation improvement among windows whose best offset is nonzero is 0.138 (3x3), 0.087 (5x5) and 0.105 (7x7). These are descriptive, post-selection improvements because the best score is selected from nine candidates. The median improvement over all windows is zero because zero offset wins in more than half of each scale.
- Site heterogeneity remains material. A preferred integer offset can reflect local spatial response/PSF, angular response, compositing, resampling, low texture or actual light changes; it does not prove geolocation error and cannot be generalized to Syria. No resampling, correction, raw-input change or production-output change was made. The platform comparability gate remains OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION.
- Evidence: data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/noaa20_hotspot_spatial_cross_correlation.json, .csv and .md.


## NOAA-20/Suomi-NPP hotspot versus non-hotspot control spatial cross-correlation (5 December 2026)

- Full suite after the control-site audit: **731 passed, 0 failed, 0 errors**, 15 warnings in 108.97 seconds. Four focused control-site regression tests passed; Ruff, Ruff format and py_compile passed.
- Reproduce with scripts/audit_noaa20_control_site_spatial_cross_correlation.py. The script verifies all 58 source subset hashes and platform IDs, uses the same strict QA0/common-LWM/interior masks, and compares 20 deterministic controls with the five previously analyzed hotspot sites.
- Controls were selected once from January 2023: class-1 land, fully strict 7x7 neighborhoods, tile-specific baseline mean radiance and local texture at or above candidate medians; excluded within 12 pixels of hotspot centers and both top-1000 difference and radiance-maxima locations; two controls from each of five baseline radiance quantile bins; at least 40 pixels apart; fixed seed 20261205. They are not a probability sample and are not matched to hotspot intensity.
- The 20 controls produce 1,740 rows (580 windows per scale). At 7x7, nonzero best offsets occur in 144/571 usable control windows (25.2%), nearly the same as 37/145 hotspot windows (25.5%). Among nonzero offsets, dx=-1 occurs in 107/144 controls (74.3%) and 27/37 hotspots (73.0%). This means the directional pattern is not unique to the selected outlier hotspots.
- Control-site tile heterogeneity is substantial at 7x7: h21v05 has 48/290 nonzero best offsets (16.6%), while h22v05 has 96/281 (34.2%). The two tiles do not support a single uniform offset inference. The selected control set remains a textured-land comparison sample, not a random national sample or independent geolocation reference.
- Interpretation remains limited by local PSF/spatial response, angular response, compositing, resampling, low texture and genuine temporal changes in lights. Neither hotspot nor control results prove geolocation error or justify correction. No resampling, correction, raw-input or production-output change was made; the platform comparability gate remains open.
- Evidence: data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/noaa20_control_site_spatial_cross_correlation.json, .csv and .md.


## NOAA-20/Suomi-NPP spatial-offset temporal stability (5 December 2026)

- Full suite after this audit: **735 passed, 0 failed, 0 errors**, 15 warnings in 98.38 seconds. Four focused temporal-stability regression tests passed; Ruff, Ruff format and py_compile passed.
- Reproduce with scripts/audit_noaa20_spatial_offset_temporal_stability.py. It reads the already audited hotspot/control cross-correlation JSON outputs, preserves their valid/missing month status, and reports site-level, month-level and adjacent-calendar-month persistence at 3x3, 5x5 and 7x7. Input JSON SHA-256 values are recorded in the output.
- At 7x7, zero offset is the best correlation in 108/145 usable hotspot site-months (74.5%) and 427/571 usable control site-months (74.8%). Nonzero best offsets therefore occur in only 25.5% and 25.2% of usable site-months respectively.
- Among adjacent calendar-month pairs where both months have nonzero best offsets, the exact same (dy,dx) recurs in 8/12 hotspot pairs (66.7%) and 32/54 control pairs (59.3%). These are conditional on relatively few pairs; they do not establish persistent geolocation error. Most individual sites have zero offset as the modal result. One h22v05 control site has only 20 usable 7x7 months; missing correlations are retained as missing, not imputed.
- The argmax is selected from nine candidate offsets and is subject to a maximum-selection effect; the stored source outputs do not retain all nine correlation scores, so this audit does not estimate a runner-up margin or significance. The best offset remains a local image-correlation diagnostic, not geolocation validation.
- The controls remain a selected textured-land comparison set, not a probability sample or independent geolocation reference. PSF/spatial response, angular response, compositing, resampling, low texture and genuine temporal changes in lights remain confounders. No correction, resampling, raw-input or production-output change was made; the platform comparability gate remains open.
- Evidence: data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/noaa20_spatial_offset_temporal_stability.json, _by_site.csv, _by_month.csv and .md.


## NOAA-20/Suomi-NPP full candidate-score retention and runner-up margins (5 December 2026)

- The hotspot and control cross-correlation scripts now preserve the score, pair count and validity state for every one of the nine tested integer offsets for each site-month-window. Each usable row also records the runner-up score and the best-minus-runner-up margin; ties have zero margin. The control audit recomputes its hotspot/control comparison from the refreshed hotspot evidence.
- The temporal-stability audit now reports margin distributions for all, nonzero-best and zero-best windows, with count, median, P10, P25, P75, minimum and shares below 0.01/0.05. It records SHA-256 hashes of both cross-correlation JSON inputs.
- At 7x7, median best-minus-runner-up margins for nonzero-best windows are 0.07130 for hotspots (n=37) and 0.03235 for controls (n=144); for zero-best windows they are 0.14621 (n=108) and 0.09642 (n=427). The share below 0.05 is 43.2% and 63.9% for nonzero-best windows versus 13.9% and 29.3% for zero-best windows.
- These margins show that nonzero winners often have less separation from the runner-up, particularly in controls. They are descriptive ranking margins, not p-values or statistical significance: the nine candidate correlations overlap and are dependent, and the argmax is selected from the same data. The analysis does not prove geolocation error or platform comparability.
- Full suite after score retention: **738 passed, 0 failed, 0 errors**, 15 warnings in 102.65 seconds. Three new regression tests verify score retention and margin consistency; focused cross-correlation/temporal tests pass.
- No resampling, correction, raw-input or production-output change. Platform comparability, corrected-LUT provenance, independent snow validation and independent dust validation remain open.


## NOAA-20 / Suomi-NPP PGE provenance crosswalk (5 December 2026)

- Read-only crosswalk pairs the 58 NOAA-20 VJ146A3 CMR granules with the 58 local SNPP VNP46A3 HDF5 granules over 29 months and two tiles.
- All 58 NOAA-20 CMR filename production timestamps and all 58 paired SNPP HDF `ProductionTime` values postdate 18 March 2025, the implementation date in NASA MODAPS PCR VNP 25-001. All 58 local SNPP HDF files report `PGE_Name=PGE556`, `PGEVersion=2.0.5`, `AlgorithmVersion=NPP_PR46A3 2.0.0`, `PlatformShortName=SUOMI-NPP`, and `VersionID=002`.
- NASA PCR VNP 25-001 states PGE556/557 2.0.5 changed monthly/yearly LBAN processing to allow solar zenith angles 102-108 degrees and correct a Land/Water Mask bug. It records tested builds 2.0.5-0 and 2.0.5-1, with the LWM correction included in 2.0.5-1, and states J1 reprocessing will use the new versions.
- The NOAA-20 CMR inventory and granule filenames do not expose per-granule PGE version. The local SNPP HDF global metadata reports 2.0.5 but does not expose the 2.0.5-0 vs 2.0.5-1 suffix. Consequently, the release timeline supports the likelihood of PGE 2.0.5 processing for both platforms, but exact NOAA-20 PGE version and per-granule LWM-fix sub-build remain unconfirmed. No calibration LUT version is confirmed.
- This is an important unresolved contributor to the Land/Water mismatch interpretation: do not claim that both sides are proven to contain the PGE 2.0.5-1 mask fix. Do not treat the cross-platform comparison as calibration-equivalent or close the platform gate.
- No granules were downloaded, no credentials used, no raw inputs or production outputs changed. Evidence: `data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05/pge_provenance_crosswalk_2026_12_05/`. Sources: NASA MODAPS PCR VNP 25-001; NASA LAADS VJ146A3 and VNP46A3 product provenance pages.
- Full suite after this crosswalk: **742 passed, 0 failed, 0 errors**, 15 warnings in 121.10 seconds; four focused PGE-provenance regression tests pass.


## NOAA IMS / MOD10A1F snow cross-check (5 December 2026)

### Inputs and temporal convention

The analysis uses the existing 120 NOAA/NSIDC G02156 IMS 4 km GeoTIFF v1.3 files under `data/raw/snow/noaa_ims_4km_sample_2023_2025/` and the existing daily MOD10A1F governorate summary. All 120 compressed source files passed manifest size and SHA-256 checks; each TIFF document date also matched its filename date. The NSIDC G02156 User Guide specifies that a 4 km GeoTIFF filename date is the creation date and the image is valid the following day. Accordingly, the audit uses `filename_date + 1 day` as the valid date. This matters: files named for 2024-01-03, 2024-02-09, 2024-05-12 and 2025-05-12 are valid on 2024-01-04, 2024-02-10, 2024-05-13 and 2025-05-13, respectively; none is a same-day file for the four MOD10A1F zero-direct-observation dates.

### Spatial and statistical method

The IMS grid is 6144 x 6144 at 4,000 m in north-polar stereographic projection (north pole, 60N standard parallel, 80W central meridian). Governorate membership is assigned by pixel center after transforming the 14 ADM1 polygons. IMS snow fraction is class 4 divided by classes 2 + 4; open water (class 1) and ice (class 3) are excluded. The resulting 1,680 governorate-date rows (120 dates x 14 governorates) join one-to-one to MOD10A1F daily summaries. MOD10A1F direct, strict QA0, and gapfilled fractions remain separate.

### Results and limitations

For rows with at least three IMS land pixels and at least 100 direct MOD10A1F valid pixels: direct snow fraction n=1,602, pooled Spearman rho=0.3180, month+governorate residual rank r=0.1494, and date+governorate residual rank r=0.1883. Strict QA0: n=1,591, pooled rho=0.3617, date+governorate residual r=0.2571. Gapfilled: n=1,188, pooled rho=0.3923, date+governorate residual r=0.2762. The residual correlations show that pooled agreement is partly driven by shared temporal and spatial structure.

IMS is an external operational multisensor analysis using satellite and in-situ information, not a pure ground-observation dataset. NSIDC lists MODIS and VIIRS among possible inputs, so shared-input dependence cannot be excluded. The 4 km IMS cells and 500 m MOD10A1F pixels are not spatially equivalent; the sample is sparse rather than daily. This analysis is a comparator screen only and does not validate VIIRS snow residuals, support a VIIRS correction, or close the snow-residual gate. No raw or production data were changed.

Source documentation: NSIDC G02156 Version 1 User Guide (`https://nsidc.org/sites/default/files/g02156-v001-userguide_1_1.pdf`) and dataset DOI `10.7265/N52R3PMC`. Evidence files are in `data/readiness/project_closure_2026_11/noaa_ims_mod10a1f_snow_crosscheck_2026_12_05/`.


## LUT-window monthly impact diagnostic ? 5 December 2026

- Recomputed the July?November 2024 VNP46A3 monthly products directly from the ten local SNPP HDF5 granules (h21v05/h22v05), using the approved Syria ADM0 rasterized footprint (1,070,304 pixels). The August?October snow-free totals, valid/fill counts and radiance sums reconcile to the existing national summaries; all 15 checks pass. The mean-radiance checks allow only the existing four-decimal output rounding.
- All ten monthly HDF5 granules report PGE556 2.0.5 / NPP_PR46A3 2.0.0. This is monthly-product provenance only and does not establish which exact L1B LUT sub-build every daily input used.
- Monthly InputPointer date exposure to the NASA LDOPE 871 windows, per tile: August has 19 A1 and 19 A2 daily dates; September has 27 A1 and 28 A2 dates; October has 0 A1 and 5 A2 dates. This confirms date-level exposure, not a causal pixel attribution.
- Snow-Free QA0 remains high: 99.9879% in August, 99.9850% in September and 99.9688% in October. QA1 rises from 0.0110% to 0.0281% across the same months but remains a small share. The radiance mean rises 67.5% from July to August, then falls 19.9% in September and rises 2.8% in October; August positive-pixel count rises 355.3% and mean observation count rises 70.5%. These are temporal associations, not proof of LUT impact; seasonal changes and observation-count differences remain confounders.
- The Snow-Covered composite is not a suitable independent snow-impact comparator for this Syria footprint in these months: its QA2 (gap-filled) share is 99.24% in August, 98.74% in September and 99.93% in October. NASA's VNP46A3 specification defines QA2 as gap-filled. Only 1, 954 and 72 pixels respectively are common QA0 land pixels between Snow-Free and Snow-Covered. The two composites must remain separate; no Snow-Covered interpretation should be inferred from its mostly gap-filled values.
- No raw inputs, production indicators or production outputs were modified; no downloads were performed. The LUT/pixel-impact gate remains OPEN_LUT_PIXEL_IMPACT_NOT_CAUSALLY_IDENTIFIED and release status remains PARTIALLY_COMPLETE.
- Evidence: data/readiness/project_closure_2026_11/lut_window_monthly_impact_2026_12_05_v3/. Reproduction: scripts/audit_lut_window_monthly_radiance_quality_snow_impact_2026_12_05.py. Five focused regression tests pass. Full suite: 755 passed, 0 failed, 0 errors, 15 warnings in 130.36 seconds.

### Reproduction details and external semantics

The audit rasterizes the national ADM0 boundary with the same two tile transforms used by the monthly processing scripts, verifies the expected 837,282 + 233,022 pixel partition, and reads only the existing monthly HDF5 files. It separately summarizes AllAngle_Composite_Snow_Free and AllAngle_Composite_Snow_Covered, each against its own QA and observation-count SDS, and retains the Land_Water_Mask classes. The QA-by-LWM cross-tab is exported to avoid pooling distinct surface classes. Snow-Free output is reconciled to existing production summaries, not overwritten.

NASA LAADS VNP46A3 file specification defines QA values 0=good, 1=poor, 2=gap-filled and 255=fill; it separately identifies the Snow-Free and Snow-Covered temporal composites and their independent quality layers. NASA Black Marble Collection 2.0 User Guide describes the monthly product as containing separate snow-covered and snow-free composites. References: https://ladsweb.modaps.eosdis.nasa.gov/filespec/VIIRS/1/VNP46A3 and https://landweb.modaps.eosdis.nasa.gov/data/userguide/BlackMarbleUserGuide_Collection2.0_20241203.pdf.


## Local daily L1B InputPointer coverage ? 5 December 2026

- A read-only join of the 12 locally available daily product samples (10 VNP46A1 across five dates/two tiles; two VNP46A2 for 5 October) to local VNP02DNB files found 28 L1B InputPointer references in the ten A1 granules. Eight references match local files (five unique L1B granules); 20 referenced L1B files are unavailable locally.
- The 8/28 (28.57%) match rate applies only to the selected daily A1 sample. The five unique L1B files provide direct LUT metadata for only 5/196 (2.55%) of the broader event-window daily references; do not describe the selected-sample percentage as full event-window coverage.
- Sampled daily VNP46A1 PGE versions: 2.0.14 on six granules and 2.0.13 on four. The two sampled VNP46A2 granules report 2.0.5. The five available L1B granules report PGE 3.0.30. These are separate processing levels; daily-product PGE metadata does not identify LUT files for unavailable L1B inputs.
- The existing five L1B samples still show .35 mixed LUT families on 13 August and .36 in four later samples. NASA has not authoritatively confirmed .36 as the corrective LUT. The LUT provenance gate remains OPEN; no new files were downloaded and no raw or production outputs changed.
- Evidence: data/readiness/project_closure_2026_11/local_daily_l1b_pointer_coverage_2026_12_05_v2/. Reproduction: scripts/audit_local_daily_l1b_pointer_coverage_2026_12_05.py. Three focused regression tests pass. Full suite checkpoint: 758 passed, 0 failed, 0 errors, 15 warnings.


## SYNOP snow/ice code-semantics reconciliation ? 5 December 2026

- Cross-checked the three retained Hama/Damascus source telegrams against WMO Manual on Codes, Volume II, Section 2/12.10 and Code Table 0975, plus the NOAA ISD Format Document AJ1 field definitions.
- All three raw SYNOP groups use E-prime 0, meaning ground predominantly covered by ice (as opposed to snow). The accompanying sss value is snow depth or thickness of ice cover, not a snow-only measure; values are 39, 39 and 87 cm.
- The separate ISD AJ1 records report positive 39/39/87 cm depths, condition code 3 (Trace), and quality code 1 (passed all QC). A positive 39/87 cm value alongside a Trace condition code is internally contradictory. GSOD values are numerically similar but are derivative/related archives, not independent observer confirmation.
- Decision: retain the records as source-traceable but do not use them as snow ground truth. The independent snow-residual validation gate remains OPEN_NOT_INDEPENDENTLY_VALIDATED. No raw inputs, production indicators or production outputs were modified; no downloads or license acceptance occurred.
- Evidence: data/readiness/project_closure_2026_11/synop_snow_ice_code_semantics_reconciliation_2026_12_05_v2/. Reproduction: scripts/audit_synop_snow_ice_code_semantics_2026_12_05.py. Three focused regression tests added.
- Sources: WMO Manual on Codes, Volume II, Code Table 0975 (https://repository.oceanbestpractices.org/bitstream/handle/11329/279/wmo_306-v2-2015_en.pdf?isAllowed=y&sequence=1#page=68); NOAA ISD Format Document, AJ1 (https://noaaisd.blob.core.windows.net/noaa-isd/pub/data/noaa/isd-format-document.pdf#page=21).


## Local Black Marble cross-platform inventory and comparison reconciliation ? 5 December 2026

- Read-only local inventory found 58 SNPP VNP46A3 Collection 002 monthly HDF5 products, covering 29 consecutive months (2023-01 through 2025-05), with both Syria tiles h21v05 and h22v05 for every month. All 58 identify SUOMI-NPP, PGE556 version 2.0.5 and AlgorithmVersion NPP_PR46A3 2.0.0; required radiance, QA, observation-count, DNB platform and land/water SDS layers were present.
- No original NOAA-20 VJ146A1/A2/A3 HDF5 granules are stored locally. However, the project already contains 58 NOAA-20 VJ146A3 Collection 002 regional NPZ subsets (29 months ? 2 tiles), derived through authenticated LAADS OPeNDAP array constraints. The subset metadata links each NOAA-20 source granule to its SNPP comparison granule. Full-granule downloads recorded: zero. All 58 NPZ hashes were verified by the independent audit; this read-only inventory rechecked file sizes, hashes, array keys, shapes and DNB_Platform code.
- The independent earlier bounding-window cross-platform audit (not complete ADM1 coverage) compared 66,816,000 pixel-month positions; 66,786,526 were valid paired radiance pixels. All-valid pooled results: Pearson r=0.89018, NOAA-20 minus SNPP bias=-0.13757, MAE=0.24371. On the paired QA0 stratum: n=66,542,007, bias=-0.13679, MAE=0.24238. Values are in the product radiance units. These are consistency statistics for the earlier bounding-window subset only; 13,487 northern h22v05 Syria ADM1 pixel centers per month were absent. They are not complete-Syria statistics or evidence that the platforms are interchangeable. The polygon-complete successor is documented above.
- Event-window monthly bias remains material: July 2024=-0.01488, August=-0.23775, September=-0.16575, October=-0.12441 (NOAA-20 minus SNPP). The Aug?Sep change overlaps the documented SNPP LUT event and must not be interpreted as a correction factor without pixel-level calibration attribution.
- SNPP VNP46A3 InputPointer review found 12 monthly tile files (six month/tile pairs) where VNP46A1 and VNP46A2 referenced date sets differ: 18 A1-only references representing nine unique dates, and zero A2-only references. The per-file CSV preserves the differences. NumberofInputGranules is retained as a distinct metadata field; it is not assumed to equal either raw pointer count.
- Decision: empirical cross-platform comparison exists on the regional NPZ subsets, but it is not independent validation and does not establish sensor calibration equivalence or justify harmonizing the series. The scientific gate remains OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION.
- Evidence: data/readiness/project_closure_2026_11/black_marble_cross_platform_inventory_2026_12_05_v10/; reproduction: scripts/audit_local_black_marble_cross_platform_inventory_2026_12_05.py; five regression tests.
- No raw inputs, production indicators or production outputs were modified. The existing regional NPZ subsets were read-only; no new downloads or license acceptance occurred.
- Sources: NASA LAADS VJ146A3 product definition/provenance (https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VJ146A3); NASA LAADS VNP46A3 product definition/provenance (https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VNP46A3); NASA Black Marble v2.0 User Guide (https://ladsweb.modaps.eosdis.nasa.gov/api/v2/content/archives/Document%20Archive/Science%20Data%20Product%20Documentation/Black-Marble_v2.0_UG_2024.pdf).


## LUT-window and cross-platform monthly reconciliation ? 5 December 2026

- Reconciled the existing SNPP VNP46A3 monthly impact audit with NOAA-20/SNPP paired pixel statistics and the daily InputPointer event exposure.
- July-to-August 2024 SNPP Snow-Free mean increased 67.54%, p95 increased 76.15%, positive-pixel count increased 355.29%, and mean observation count increased 70.52%. Snow-Free QA0 remained approximately 99.99%; the change is not explained by a rise in poor-QA flags alone.
- The Snow-Covered composite was 99.24% QA2 gap-filled in August, 98.74% in September and 99.93% in October. It is not a suitable independent snow-observation series in this window. Common QA0 Snow-Free/Snow-Covered land support was only 1 pixel in August, 954 in September and 72 in October.
- NOAA-20 minus SNPP paired monthly bias: July -0.01488, August -0.23775, September -0.16575, October -0.12441. The divergence is temporally coincident with the LUT issue window, but it is not a causal estimate of LUT impact.
- Monthly InputPointer exposure: August has 19 A1 and 19 A2 issue-window input dates per tile; September has 27 A1 and 28 A2 per tile; October has zero A1 and five A2 per tile. The geolocation-degradation and final-outage windows remain separate from the LUT window.
- The monthly product PGEVersion 2.0.5 does not identify the L1B calibration LUT applied to every daily input. Direct L1B LUT provenance remains incomplete. No correction factor or production indicator update is justified.
- Decision: retain OPEN_LUT_REPROCESSING_AND_PIXEL_IMPACT_UNCONFIRMED and OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION. This is descriptive reconciliation, not causal attribution or independent validation.
- Evidence: data/readiness/project_closure_2026_11/lut_window_cross_platform_monthly_reconciliation_2026_12_05_v2/; reproduction: scripts/audit_lut_window_cross_platform_monthly_reconciliation_2026_12_05.py; four regression tests.
- No raw inputs, production indicators or production outputs were modified; no downloads or license acceptance occurred.
- Sources: NASA LDOPE known issue 871 (https://landweb.modaps.eosdis.nasa.gov/displayissue?id=876); NASA Black Marble v2.0 User Guide (https://landweb.modaps.eosdis.nasa.gov/data/userguide/BlackMarbleUserGuide_Collection2.0_20241203.pdf); NASA LAADS VNP46A3 product provenance (https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VNP46A3).


## Dust-validation evidence disposition ? 5 December 2026

- Reconciled the existing MCD19A2 pilot, AERONET SDA regional reference, Migal/MAIAC collocation and temporal-match sensitivity. Source hashes for the retained Migal AERONET daily and all-point files match their manifests.
- AERONET spatial coverage: zero sites inside Syria and 12 within 500 km. Migal, the nearest site, is 4.247 km outside the Syria ADM0 boundary; its 682 valid daily coarse-mode AOD records span 2023-01-02 through 2025-04-03.
- Migal/MAIAC daytime collocation produced 50 unique date pairs. Total AOD550 Spearman rho=0.780; secondary coarse-mode AOD500 rho=0.582. Match-window sensitivity from 5 to 60 minutes retained 45-50 dates with total-AOD rho approximately 0.782-0.789.
- All 96 retained MAIAC best-clear-land observations at the collocated pixel used aerosol_model=0 (background); none used the dust model. Therefore this collocation supports regional daytime aerosol-loading consistency, not mineral-dust classification or nighttime VIIRS residual validation.
- The Syria MCD19A2 pilot covers one date (2024-08-13) and two tiles. It contains 60 dust-model valid records, of which six meet best-quality criteria. The range-policy implementation is corrected; using the per-granule SDS valid_range rather than the guide sensitivity range had zero numerical effect on this pilot.
- Decision: retain AERONET/MAIAC as an exploratory regional comparator; mineral-dust validation is not established, nighttime VIIRS residual validation is not tested, and no production correction is authorized. The independent Syrian dust-residual gate remains OPEN_NOT_INDEPENDENTLY_VALIDATED.
- Evidence: data/readiness/project_closure_2026_11/dust_validation_evidence_disposition_2026_12_05_v3/; reproduction: scripts/audit_dust_validation_evidence_disposition_2026_12_05.py; four regression tests.
- No raw files or production outputs were modified; no new network access, downloads or license acceptance occurred.


## Flagged script output/import safety re-audit ? 5 December 2026

- Re-audited the 20 scripts named in the earlier fixed-output collision/import-side-effect review using AST and source inspection only; no audit script was executed.
- All 20 now have a main guard and no detected module-level writer calls. Output collision protection: 16 call the shared ensure_outputs_absent preflight, three publish through run_staged_output_set, and one has an explicit existing-output check that raises FileExistsError before processing.
- The staged-output helper validates flat output sets, journals hashes, refuses unexpected existing outputs, and supports interrupted-commit recovery; its dedicated tests remain part of the full suite.
- Disposition: the 20 previously flagged scripts pass this scoped static re-audit. This does not certify every script in the repository and does not establish clean-environment reproduction; those remain separate closure items.
- Evidence: data/readiness/project_closure_2026_11/flagged_script_output_and_import_safety_2026_12_05_v4/; reproduction: scripts/audit_flagged_script_output_and_import_safety_2026_12_05.py; four regression tests.
- No raw inputs, production outputs or scripts were executed or modified by this re-audit.


## Dependency closure and reproducibility inventory ? 5 December 2026

- Static source scan covered 464 Python files across scripts and tests; all 464 parsed successfully with zero AST parse errors.
- The scan identified 17 third-party import roots, mapped to 17 direct distributions and a 37-distribution transitive dependency closure from the currently installed package metadata. No unresolved import roots or missing installed transitive requirements were detected for this workstation's current Python/platform.
- Thirty-eight dynamic import call sites were recorded for manual review; the static scan cannot prove every optional/plugin code path.
- No canonical dependency specification or lock file was present among the checked candidates. The 37 observed package versions are a workstation snapshot, not tested compatibility constraints or a portable lock.
- The shared Python 3.13.2 environment reports 11 pip-check conflicts; prior attribution indicates these belong to unrelated application stacks, not the selected project core. No shared packages were changed.
- pip cache contains no locally built wheel artifacts. A clean isolated installation was therefore not attempted because it would require external package downloads; no network access or package installation occurred.
- Evidence: data/readiness/project_closure_2026_11/dependency_closure_reproducibility_2026_12_05/; script: scripts/audit_dependency_closure_reproducibility_20261205.py; regression tests: tests/test_dependency_closure_reproducibility_20261205.py.
- Disposition: dependency inventory complete for the scanned source set; clean-environment installation and end-to-end reproducibility remain OPEN. Release status remains PARTIALLY_COMPLETE.


## Acquisition report overwrite guard ? 5 December 2026

- Two event-calibration acquisition entry points now refuse to run when their existing acquisition_report.json is present. The guard executes before token loading or network activity, preserving prior evidence on reruns.
- Regression coverage: 2 new behavioral tests passed; the full suite passed 784 tests with 15 warnings.
- Ruff lint and Python bytecode compilation passed. Existing Ruff formatting drift was confirmed in pre-edit backups and was not broadened into unrelated reformatting.
- Evidence: data/readiness/project_closure_2026_11/acquisition_report_overwrite_guard_2026_12_05/.
- No raw granules, production outputs, credentials, or network activity were used by this repair.
- Release status remains PARTIALLY_COMPLETE; clean-environment installation and remaining scientific closure gates remain open.


## Single-granule verifier overwrite guard (6 December 2026)

The fixed raw granule and audit JSON already existed. `scripts/verify_single_granule.py` now refuses execution before HTTP inspection or download if either target exists, and creates the audit report exclusively. One regression test passed; Ruff, formatting and bytecode compilation passed. The verifier was not run and no network or data writes occurred. Full suite: 788 passed, 0 failed, 0 errors, 15 warnings in 135.01 seconds. Evidence: `data/readiness/project_closure_2026_11/single_granule_verification_overwrite_guard_2026_12_06/`.

## Independent dust and snow evidence review ? 6 December 2026

Reproduce the read-only temporal-alignment and evidence synthesis with `python scripts/audit_ims_valid_date_alignment_2026_12_06.py` (the script refuses to overwrite the versioned evidence directory). IMS file/processing dates are one day before the valid analysis date; the four targeted crosswalk files are not exact-date matches. Corrected daily/monthly outputs and old-versus-corrected correlation metrics are stored in `data/readiness/project_closure_2026_11/ims_valid_date_alignment_review_2026_12_06/`. Three regression tests verify the date shift, targeted-date mismatch and February-to-March month reassignment. Dust/snow validation gates remain open. Latest full suite: 801 passed, 0 failed, 0 errors, 15 warnings in 136.48 seconds.

## MAIAC AOD / VIIRS association reanalysis ? 6 December 2026

Run `python scripts/audit_aod_viirs_association_reanalysis_2026_12_06.py` to reproduce the 60 monthly association estimates from the existing cross-check CSV. The script refuses to overwrite the versioned evidence directory. CSV output reports paired n, number of months, first/last month, missing months, pooled Spearman and two-way month/governorate residualized rank Spearman. Three tests cover output-directory collision safety, explicit restricted temporal coverage and residualization. MAIAC AOD is not mineral-dust ground truth; no nighttime VIIRS residual validation is performed. MERRA-2 remains blocked pending Earthdata Login pre-authorization of `NASA GESDISC DATA ARCHIVE`; no EULA was accepted and no data were downloaded. Latest full suite: 804 passed, 0 failed, 0 errors, 15 warnings in 103.26 seconds.

## Regional AERONET daily overlap follow-up ? 6 December 2026

Run `python scripts/audit_aeronet_regional_maiac_sampledate_overlap_2026_12_06.py` to reproduce the regional AERONET daily-overlap and station-pixel screen. The script refuses to overwrite the versioned evidence directory. NASA defines `AVG=20` as daily average and `AVG=10` as all-points; the 12:00 field in the daily-average export is not used as an instantaneous overpass time. The audit reports 46 station/date records across six sites, 52 valid MAIAC pixel-orbit rows across 33 station/date pairs, 39 best-clear-land rows and zero dust-model-best rows. No strict overpass collocation or AOD error statistics are claimed. Three tests cover overlap counts, semantics and output guard. Latest full suite: 806 passed, 0 failed, 0 errors, 15 warnings in 102.94 seconds.

## AERONET all-points / MAIAC strict overpass validation ? 6 December 2026

Reproduce with `python scripts/acquire_aeronet_sda20_all_points_regional_2025_04_05_20261206.py` only if a fresh, separately versioned acquisition is intended; the existing raw response is preserved and acquisition refuses to reuse its output directory. Reproduce the read-only collocation with `python scripts/audit_aeronet_allpoints_maiac_overpass_collocation_2026_12_06.py`. The audit matches individual Level-2.0 AVG=10 UTC observations to MCD19A2 orbit midpoints, converts AERONET total AOD500 to 550 nm using the contemporaneous Angstrom exponent, and deduplicates to one best-clear orbit per site/day. Results: 47/51 within 30 minutes; 36 best-clear; 24 unique pairs; rho 0.868, MAE 0.067, RMSE 0.099. Four matched stations are within 500 km, none in Syria, and zero matched best-clear pixels use the dust aerosol model. AERONET PIs were not contacted; consult/acknowledge before publication. Dust and nighttime gates remain open. Latest full suite: 810 passed, 0 failed, 0 errors, 15 warnings in 107.46 seconds.

## MCD19A2 QA bit-decode regression ? 6 December 2026

The AERONET/MAIAC collocation tests now explicitly exercise MCD19A2 `AOD_QA` aerosol-model bits 13?14 (background 0 vs dust 2) and the Best Clear Land condition (cloud 1, land 0, best AOD quality 0). Latest full suite: 812 passed, 0 failed, 0 errors, 15 warnings in 151.47 seconds.

## Sentinel-2 / IMS snow-cell cross-check - 6 December 2026

Reproduce with `python scripts/audit_sentinel2_ims_snow_cell_crosscheck_2026_12_06.py`. The script uses the retained Sentinel-2 STAC/HDF evidence and refuses to overwrite the versioned output directory. It compares selected IMS cell footprints with SCL class 11 and NDSI >= 0.4, explicitly records the 15.7-hour offset from the IMS valid time, and retains cloud-limited and negative-control scenes separately. This is partial cross-sensor corroboration, not an independent full-domain snow validation.

## EarthCARE ATLID dust-reference feasibility - 6 December 2026

Reproduce the metadata-only coverage screen with `python scripts/audit_earthcare_atl_tc_syria_coverage_2026_12_06.py`. The audit records STAC granule coverage and asset access status only. The representative ATL_TC__2A HDF asset returned HTTP 401; no credentials were used, no product was downloaded, and no terms were accepted. Do not treat metadata coverage as dust validation.


## EarthCARE ATLID Syria pilot â€” 14 August 2024

The authenticated MAAP pilot for orbit/cycle `01206D` now has three acquired HDF5 products (ATL Feature Mask, ATL Aerosol, ATL Top Cloud). All three passed expected-size and SHA-256 verification against the acquisition manifest. Actual profile coordinates fall inside Syria: 1,165 ATL Feature Mask profiles (589 Al-Hasakeh; 576 Deir-ez-Zor) and 320 profiles each in ATL Aerosol and ATL Top Cloud (162; 158).

ATL Aerosol class 1 is explicitly defined in the product metadata as Dust. It occurs in 53 in-country profiles / 366 vertical bins; all 366 bins have nominal `quality_status=0` and `extended_data_quality_status=0`. Dust-class probability has median 61% (range 8â€“96%), with retrieved bin heights 548â€“4,473 m above the WGS84 ellipsoid. ATL Top Cloud class 10 is also defined as Dust, but its dust labels overlap ATL Aerosol dust in only 2 vertical bins on their common grid (10 profiles contain dust labels in both products). The two retrievals are therefore not treated as mutual confirmation. ATL Feature Mask class 5 means â€œLow altitude aerosol (not retrieved)â€; it is not equivalent to the ATL Aerosol dust class.

MAIAC's nearest 12:05 UTC pass has zero best-quality dust-model records for Al-Hasakeh and Deir-ez-Zor; the 10:30 UTC pass has 8 valid dust-model records but zero best-quality records. These are governorate/orbit aggregates, not pixel-level ATLID matches. This does not establish dust absence. No same-pixel, same-time VIIRS residual collocation has been established, and no causal dust effect on the NOAA-20/Suomi-NPP residual is claimed.

Reproduce the audit with `python scripts/audit_earthcare_atlid_syria_pass_20240814_20261206.py`; regression checks are in `tests/test_earthcare_atlid_syria_pass_20240814_20261206.py`. The focused regression tests pass 3/3; the full suite passes 906/906 (16 existing warnings) in 165.84 seconds. The dust validation gate remains OPEN and project release status remains `PARTIALLY_COMPLETE`.


## EarthCARE?VIIRS profile matchup ? 11 August 2024 (6 December 2026)

Authenticated MAAP EarthCARE ATL_AER and eight VIIRS daily HDF5 granules were acquired and integrity-checked. Re-reading ATL_AER ScienceData and the embedded variable attributes confirms 277 profiles inside Syria, 37 profiles with class-1 Dust, and 287 dust bins from 0?20 km. All 287 bins have quality_status=0 and extended_data_quality_status=0; median dust classification probability is 54%. The product metadata defines class 1 as Dust and quality code 0 as nominal good quality.

The preceding read-only nearest-pixel analysis found median spatial separation 166.8 m (p95 247.7 m), with median absolute A1 time offsets of 11.1 min for Suomi-NPP and 34.5 min for NOAA-20. All 277 SNPP profiles, including 37 dust profiles, were within 15 minutes; no NOAA-20 profiles were within 15 minutes. A1 median NOAA-20 minus SNPP contrasts were -0.1164 (dust) and -0.0999 (non-dust); A2 contrasts were -0.1282 and -0.1060 nW/cm2/sr. These are descriptive and temporally confounded; A2 is daily corrected/gap-filled, not instantaneous. The per-profile VIIRS nearest-neighbour join table was not retained, so only aggregate matchup statistics are preserved; the new profile CSV contains the 277 EarthCARE profiles, not joined VIIRS pixels. No dust causality, correction factor, or production modification is supported. Release status remains PARTIALLY_COMPLETE.

Reproduce the EarthCARE profile revalidation with `python scripts/audit_earthcare_viirs_profile_collocation_20240811_20261206.py`; tests: `python -m pytest tests/test_earthcare_viirs_profile_collocation_20240811_20261206.py -q` (set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` if optional environment plugins fail to load). Evidence: `data/readiness/project_closure_2026_11/earthcare_viirs_profile_collocation_20240811_20261206/`.


### EarthCARE-VIIRS profile-level pilots (2026-12-06)

The read-only scripts `scripts/audit_earthcare_viirs_profile_pixel_collocation_20240820_20261206.py` and `scripts/audit_earthcare_viirs_profile_pixel_collocation_20240923_20261206.py` recompute per-profile nearest VIIRS A1/A2 pixels from authenticated local HDF5 inputs and the Syria national boundary. Their evidence bundles retain profile-level CSVs, JSON summaries, input hashes, PGE versions and QA/time limitations. Focused helper tests are `tests/test_earthcare_viirs_profile_pixel_collocation_20240820_20261206.py` and `tests/test_earthcare_viirs_profile_pixel_collocation_20240923_20261206.py`. The 23 Sep canonical output is `earthcare_viirs_profile_pixel_collocation_20240923_v3_20261206`. Results are one-orbit descriptive pilots only; they do not prove dust causality, provide ground truth, or support a platform correction. The full repository test suite passed 924 tests (0 failures/errors, 16 warnings) after adding the two pilot test modules.


### Sentinel-2 / IMS 2025 snow cross-check

Reproduce with `python scripts/audit_sentinel2_ims_snow_crosscheck_20250207_20261206.py`. The read-only script uses the existing IMS raster and targeted Planetary Computer COG windows; it does not download full Sentinel-2 granules or modify production data. Tests: `tests/test_sentinel2_ims_snow_crosscheck_20250207_20261206.py`. Evidence folder: `data/readiness/project_closure_2026_11/sentinel2_ims_snow_crosscheck_20250207_20261206/`. This supports selected-event cross-sensor corroboration only; it does not close ground validation or VIIRS residual validation.

## LAADS VJ246A2 archive-gap verification - 7 December 2026

Evidence package: data/readiness/project_closure_2026_11/laads_v2_a2_archive_gap_confirmation_2026_12_07/. It retains six raw content/details JSON responses for NOAA-20 VJ146A2 and NOAA-21 VJ246A2, DOY 260-262, 2025; request metadata; per-file SHA-256; and a cross-check of both URL spellings for DOY261. Reproduce the metadata check with scripts/audit_laads_vj246a2_archive_gap_20261207.py (read-only GET; no token or HDF5 payload). Expected: NOAA-20 540 entries and both tiles each day; NOAA-21 540 entries with both tiles on DOY260/262, and 121 entries with neither target tile on DOY261. Both trailing-slash variants return HTTP 200. This is archive metadata evidence, not proof of cause or radiometric impact.
