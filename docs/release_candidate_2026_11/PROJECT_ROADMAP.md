# Syrian Nighttime Lights Monitoring — Current Closure Checkpoint (12 December 2026)

Historical checkpoint retained for audit trail: Authoritative closure checkpoint - 9 December 2026 (superseded by this 12 December 2026 decision).

**Current project closure decision: CLOSED_WITH_LIMITATIONS. Scientific release status: PARTIALLY_COMPLETE.** The 29-month NOAA-20/Suomi-NPP comparison and the snow, dust and LAADS investigations are closed at the evidence available. The physical cause is closed as not identifiable from the current archive; no correction is justified. The exposed monthly software version is confirmed as PGE556 2.0.5 / ProcessVersion 002 for 58/58 paired month-tile records, while the 2.0.5-0/-1 sub-build suffix is not exposed. The Issue 871 downstream chain is now verified: 104/104 A2 and 4/4 A3 DAS records retrieved, all 92 A1 issue-window granules named by the August/September monthly A3 composites, and 4/4 local A3 HDF InputPointer sets match DAS exactly. Their 210 linked SDR records include 146 older-LUT and 64 later-LUT references; per-pixel radiometric impact remains unquantified. A clean isolated reproduction is not demonstrated because no canonical dependency lock/spec exists, the shared interpreter has 11 unrelated pip-check conflicts, no cached wheels are available, and only about 360 MB is free. Do not treat older OPEN labels in dated validation records as current where this checkpoint explicitly supersedes them; they remain historical evidence. The inventory and study details immediately below are the historical 9 December snapshot, not a newer inventory recount.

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
- **Current scientific limitations:** the exact 29-month Syria platform comparison is complete, but no single physical cause of its heterogeneous residual is established. QA0/common-LWM filtering barely changes the pooled bias; the residual varies by surface class, baseline brightness and month. Snow and dust hypothesis screens are complete and neither explains the national residual at the evidence available; localized effects are not universally excluded. Angular/view response, spatial response/PSF, resampling and monthly compositing, temporal sampling, and upstream calibration/LUT lineage remain plausible interacting mechanisms, not proven causes. The 58 monthly VNP46A3 files expose PGE556 2.0.5 but not the 2.0.5-0/-1 suffix; post-PCR production dates do not prove the LWM-fix build. Full monthly calibration/LWM lineage and original VCM/NPP_PTDN-to-L2G pixel-selection linkage remain unavailable. VNP35_L2 is internal/non-public; public CLDMSK_L2_SNPP v2.0 is a separate comparator, not a proven substitute. No cross-platform, snow or dust correction is applied; ministry approval and operational readiness are not established.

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

The scientific release remains PARTIALLY_COMPLETE because full monthly PGE556 build/LUT/LWM lineage and clean isolated end-to-end reproduction are not demonstrated; the physical cause of the heterogeneous platform residual and independent in-country snow/dust ground truth remain scientific limitations. The NOAA-20/Suomi-NPP comparison and the snow, dust and LAADS investigations are complete at the evidence available; the snow/dust screens do not support a correction and are not being treated as open investigations. Publish only as a qualified research/release candidate. Do not claim validated cross-platform harmonization, a proven physical cause, causal dust/snow attribution, ministry approval or operational readiness. Do not apply a cross-platform, snow or dust correction. Earlier no-overlap / no-NOAA-20 statements in this document are historical checkpoints, not current status.

---
# Project Closure Roadmap â€” Release Candidate (2026-11)

## Syria ADM1-complete spatial residual screen ? 6 December 2026

- Replaced the earlier bounding-window NOAA-20 subset for Syria-only spatial work with 58 polygon-complete OPeNDAP arrays covering 29 months. The independently rebuilt 14-governorate pixel-center mask matches the acquisition masks exactly: h21v05 837,282 pixels plus h22v05 233,022, total **1,070,304 Syria pixel centers per month** (31,038,816 pixel-months). All 58 NOAA-20 NPZ hashes verify.
- The earlier bounding-window subset omitted **13,487 northern h22v05 Syria pixel centers per month** (1.26% of the ADM1 mask). Its 66,816,000 positions remain historical bounding-window statistics, not complete Syria coverage. The old pilot outputs are retained with explicit supersession notes.
- The new spatial screen has 29 months/58 tile-month rows and **30,719,216 strict QA0 + common Land/Water residual pixel-month pairs** inside Syria. SNPP HDF5 sizes verify for 58/58 files; 232 MCD19A2 sample-file hashes were rechecked against their acquisition sidecars; 232 MOD10A1F sample-file SHA-256 fingerprints were recorded.
- Snow is co-sampled on four dates per month (116 dates total), and pixels need at least two valid direct observations. This classifies 23,918,553 pixel-month observations (77.86% of strict residual pairs), including 51,494 snow-positive observations. Within tile-month comparisons against zero-snow exposure show median bias deltas of -0.052 nW/cm^2/sr for occasional exposure (9/12 negative), -0.077 for recurrent exposure (24/26 negative), and -0.176 for frequent exposure (6/6 negative). This is a sparse spatial association, not causal proof or a full daily snow climatology.
- MCD19A2 spatial AOD/residual Spearman rho has median -0.047 across 58 tile-months (36 negative, 22 positive), a weak mixed association. Algorithmic dust-class comparison is sparse: only 11/58 tile-months have at least 30 dust cells; median dust-minus-non-dust bias is -0.0117 (7/11 negative, 4/11 positive). All 232 MCD19A2 granules have `ScienceQualityFlag=Not Investigated`; AOD is not dust-specific ground truth. 474 MCD19A2 1-km cells are shared across adjacent VIIRS tile windows, so summed tile-mapped record totals may include cross-tile duplicates.
- Independent dust/snow validation remains OPEN. MERRA-2 GES DISC token authentication succeeds, but its S3-credential endpoint redirects to Earthdata Login OAuth authorization for `NASA GESDISC DATA ARCHIVE`; no S3 credentials or MERRA-2 data were obtained and no EULA was accepted. EarthCARE ATLID orbit 01206D (14 August 2024) is acquired and integrity-verified; its in-country dust classifications remain a pilot signal, not independent ground validation. A read-only 2024 STAC/CMR screen found 30 nighttime EarthCARE tracks intersecting eastern governorates; the 11 August 2024 22:56 UTC candidate crosses Al-Hasakeh (116.9 km) and Deir-ez-Zor (155.8 km), with same-date SNPP/NOAA-20 daily VIIRS A1/A2 granules listed in CMR. The candidate HDF/VIIRS granules have not been downloaded and no profile/pixel/time collocation is established; nearby MAIAC dust context is 3 best-quality records on 7 August and 2 on 14 August in Deir-ez-Zor, not same-time validation. No radiance correction, raw VIIRS granule modification, or production-output change was made.


## Authoritative closure status

### Authoritative closure status - 12 December 2026

- **Project closure:** CLOSED_WITH_LIMITATIONS. Engineering, documentation, evidence reconciliation and the four investigations (platform comparison, snow, dust and LAADS) are closed at the available evidence level. Scientific release status remains PARTIALLY_COMPLETE.
- **NOAA-20 / Suomi-NPP comparison:** completed for 29 months over the exact Syria ADM1 footprint: 31,038,816 pixel-month positions; 31,037,777 valid pairs; 30,719,216 strict QA0/common-LWM pairs; mean strict bias -0.075285 nW/cm2/sr, MAE 0.168939, RMSE 5.851895. Monthly bias and surface/brightness strata are heterogeneous. QA/LWM filtering does not remove the difference. No single causal mechanism or universal correction is established. Keep the platform series separate; no correction applied.
- **Snow investigation:** completed as a platform-bias hypothesis screen. The 116-date IMS / 232-file MOD10A1F analysis is a descriptive cross-sensor exposure screen; the frequent-snow stratum is sparse. Daily VIIRS event comparisons show that the unadjusted negative snow-minus-clear contrast does not remain consistently negative after baseline-SNPP-brightness stratification. No causal snow-specific platform effect or correction is established. Sarkar and Hall replied on 11 December: compare same-day MOD10A1 NDSI with MOD10A1F and use Cloud Persistence (zero indicates same-day clear observation); no separate QA bit identifies the carried-forward source. Hall also points to MODIS C6.1 and VIIRS C2 user guides and cautions that patchy snow is difficult to map. Full same-day/carried-forward classification was not applied across all 116 dates; retain this as a method limitation, not an open project-execution blocker.
- **Dust investigation:** completed at the evidence available. The 29-month MERRA-2 screen, eight-date Deep Blue/Dark Target comparisons, MCD19A2 event screen and regional AERONET collocations do not support dust as the explanation for the national monthly nighttime platform residual. Deep Blue dust-type share tracks event DUEXTTAU in the selected eight dates (rho 0.810, n=8), but the cross-platform Deep Blue AOD offset does not track DUEXTTAU (rho 0.238) or dust share (rho 0.000). Monthly DUEXTTAU association is weak (rho -0.078) and disappears after seasonal controls / first differences. AERONET sites are outside Syria and wavelength matching is imperfect. Levy replied on 9 December and the recommended screens were implemented; no causal attribution or correction is justified. No in-country dust ground truth is available; this is a limitation, not an open project-execution blocker.
- **LAADS:** access inquiry closed. Tickets 116457 (10 December) and 116472 (11 December) are both marked Solved. LAADS confirmed VNP35_L2 is internal/non-public and CLDMSK_L2_SNPP Version 2.0 is the current public product; cloud-screening QA bits are documented in Table 3. The public product is a separate comparator and is not assumed interchangeable with the internal VCM input. No VNP35 download is claimed.
- **Calibration provenance:** direct NOAA-20 daily SDR source-LUT crosswalk resolved 52/52 unique DNB SDR references across eight sampled VJ146A1 daily tiles and parsed 182 named source-LUT files. This is a bounded daily sample, not the complete monthly pixel lineage. Monthly PGE556 2.0.5-0 versus 2.0.5-1 build suffix and full monthly LWM processing lineage remain unconfirmed.
- **UTC source lineage:** inferred six-minute crosswalk; 131,284 / 8,395,347 records (1.56377%) mismatched in the bounded 16-granule window. This is not native per-pixel lineage.
- Current closure artifact manifest: data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_12_v467.json (5390/5390 entries verified; SHA-256 sidecar valid; v466 retained as parent checkpoint; pointer in closure_status.json).
- Latest full repository suite: 977 passed, 0 failed, 0 errors, 16 warnings (10 December 2026; 135.74 seconds). Focused closure-sync suite: 19 passed, 0 failed, 0 errors (12 December 2026).
- Independent recalculation: 70/70 January-May 2023 governorate mean-radiance values matched independent NASA raw-input recomputation after four-decimal rounding; scope limited to that metric and period.
- A1/L1B V7: 16 A1 granules, 17 L1B geolocation swaths and 2,603,262 Syria grid cells; MAE 0.001973, RMSE 0.252809, r=0.999749. Within-platform source-radiance consistency only; not full L2G or cross-platform calibration validation.
- MERRA-2: 29 monthly spatial subsets acquired (six variables, 59 Syria grid-cell centres); model context only, not ground truth.
- PIP policy is resolved: retain nine sensitivity thresholds; designate no universal physical lit/urban cutoff.
- Coverage: raw monthly audit chain 29 months; national indicators 17 months; national quality and Land/Water 12 months. Do not describe the latter tables as complete 29-month series.
- Disk check: 371,793,920 bytes free at closure (about 371.8 MB decimal), below the 1.5 GiB acquisition safety floor; no bulk acquisition or cleanup was attempted.
- **Independent validation boundary:** snow and dust are NOT_INDEPENDENTLY_VALIDATED against in-country ground truth; their hypothesis screens are nevertheless complete and do not support attributing the national platform residual to either factor.
- Phase4DO post-audit reconciliation added: final raw-HDF5 reconciliation is controlling evidence for affected monthly LWM outputs.
- Phase4DO current-script review fixed an overwrite hole: legacy fixed-path audit outputs are protected by output-collision guards.
- Isolated Phase4DO re-execution completed successfully: only the documented isolated evidence scope is claimed; no full clean-environment pipeline rerun is claimed.
- Area-method sensitivity was quantified against WGS84 geodesic areas; retain the documented method and sensitivity bounds.
- Current scientific disposition: no causal snow/dust explanation or universal cross-platform correction is established. No correction factor is applied; raw and production data remain unchanged.
---
---
---

## Current state
**Project closure: CLOSED_WITH_LIMITATIONS. Scientific release status: PARTIALLY_COMPLETE.** The local raw archive is verified for January 2023â€“May 2025. Monthly structural and aggregate arithmetic checks pass within their stated scopes. The project is not a validated 2012â€“present operational monitoring system.

## Completed in closure audit
1. Inventory of 29 monthly HDF5 pairs, both required tiles present.
2. Structural audit of 29 governorate GeoPackages.
3. Parsing audit of 128 monthly CSVs.
4. 522 national/governorate arithmetic reconciliation checks across 17 months and 41 table-month pairs.
5. 9,548 governorate-level raw HDF5-to-output comparisons passed across 29 months.
6. 754 national raw HDF5-to-output comparisons passed across 17 months.
7. 77/77 semantic parity checks passed between the spatial_pilot and viirs trees.
8. Historical checkpoint only: the 155-test result and disk-space-blocked rerun were superseded by the successful 177-test full-suite run recorded above and in closure_status.json.
9. Documentation review corrected QA/Num semantics, unsupported source labels and separate pilot-candidate indicator lineage.
10. Monthly source-code semantic review: 29/29 scripts reviewed; six source-signature checks passed and the historical definition changes are documented.
11. Monthly mask/denominator/rounding audit: 4,858/4,858 checks passed; raw granule mask integrity: 348/348 checks passed.
12. Historical checkpoint only: earlier test and disk-space status is superseded by the authoritative closure status above. The active additive artifact manifest is version v22; its scope is documented in closure_status.json.

## Critical open gates
### Gate A â€” Metric definition and lineage
- Establish canonical definitions for each metric.
- Record QA mask, radiance mask, Land/Water population, denominator, area model and script version per month.
- Keep QA=0/known-land PILOT_CANDIDATE indicators distinct from the core all-valid-radiance monthly metrics; only harmonize them if a new indicator is explicitly defined and independently validated.
- Do not merge the QA=0/known-land PILOT_CANDIDATE indicators into the core all-valid-radiance monthly series.

### Gate B â€” Monthly source-to-output validation
- Primary monthly governorate metrics, QA counts and Land/Water classes have been independently recalculated from HDF5 for all 29 months; national metrics and available national QA/Land-Water tables were checked for 17 months.
- The separate Snow-Covered radiance layer has now been audited across all 29 months; 116/116 stored-summary comparisons passed for the 17 months with existing Snow-Covered summary JSON. This is not an environmental snow-contamination validation.
- A consistent 29-month national raw-derived summary and 29-month national / 406-row governorate descriptive temporal diagnostics have been created in the release-candidate tree. They are not backfilled historical production outputs.
- Preserve historical evidence and write any future corrected outputs to a new versioned tree.

### Gate C â€” Schema harmonization
- Completed structural harmonization of six monthly table families in data/processed/release_candidate_2026_11/.
- schema_registry.json records the source schema versions and month availability; six of six harmonized tables passed source-value and unique-key validation.
- Missing historical columns remain null/blank; no zero imputation was performed.
- Source-generation population and denominator changes are registered and validated for known fields (including Num-zero); longitudinal use must respect each metric?s period-specific definition and null coverage.
- National quality and Land/Water tables remain available only from June 2024 onward.

### Gate D â€” Scientific validation
- Residual-snow validation remains open. A 29-month MOD10CM monthly snow series is acquired and compared with VNP46A3 at governorate level; the cross-product agreement is mixed, the grid is ~5 km, and all granules report ScienceQualityFlag=Not Investigated. A one-day MOD10A1 sample is cloud-limited (96.1% cloud-coded). No snow correction was applied.
- Dust/aerosol validation remains open. The new 29-month spatial MCD19A2 screen is descriptive only (AOD is not dust-specific; all 232 granules are ScienceQualityFlag=Not Investigated); MERRA-2 remains blocked pending GES DISC application pre-authorization. No EULA has been accepted.
- NASA event windows and monthly VNP46A3 InputPointer metadata have been screened. All 58 local monthly granules contain parseable InputPointer metadata; the 1,368 references in the original event-lineage subset are not a full daily inventory. A later all-month reconciliation found 1,722 VNP46A1 and 1,704 VNP46A2 references against a theoretical 1,764-date-per-product calendar; the calendar is not a validated completeness requirement. The 102 calendar differences were cross-checked against local acquisition manifests, the bounded 1,368-row calibration-lineage detail and the saved CMR event-window result, with no matches; local evidence does not establish upstream availability or the cause of omission. The 92 VNP46A1 and 104 VNP46A2 calibration-window CMR matches reconcile IDs/timestamps only; CMR and HDF5 metadata expose no LUT identifier. Corrected-LUT provenance and Syria spatial impact remain unverified.
- Account for permanent Suomi-NPP science-product delivery cessation on 2026-11-02 15:40 UTC (final NOAA update); any NOAA-20/NOAA-21 successor series must be separately validated and cross-calibrated.
- Validate high-radiance sources before assigning physical source types.
- PIP threshold sensitivity has been quantified across nine thresholds; no threshold is endorsed as scientifically preferred.
- Perform platform cross-calibration only with suitable overlapping source data.

### Gate E â€” Release packaging
- Documentation and release-candidate status were reconciled on 4 December 2026; re-verify after future code/data changes.
- Active closure manifest v95 (data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_04_v143.json): 1,219/1,219 listed artifact hashes verified; SHA-256 sidecar valid. The manifest is an artifact inventory, not a full raw-data manifest.
- Historical verification checkpoint (before the later delivery-lineage and documentation rounds): 351 passed, 0 failed, 0 errors. Superseded by the authoritative 4 December result of 359 passed, 0 failed, 0 errors in 134.73 seconds.
- Maintain the limitations register and PARTIALLY_COMPLETE status.

## Out of scope until evidence exists
- Claiming a complete April 2012â€“present archive.
- Claiming ministry approval or readiness.
- Claiming direct GDP, electricity, demographic, reconstruction or damage measurement.
- Facility/refinery/flare attribution based only on radiance peaks.
- Scheduled automated acquisition or reporting.

## Closure rule
The project may be called a stable, bounded historical release only after metric lineage, 29-month source-to-output validation, schema harmonization and release checks pass. Scientific or ministry approval requires separate review and cannot be inferred from software tests.


## Closure verification snapshot ? 25 November 2026

- Historical checkpoint only (25 November 2026): 155 passed, 0 failed; post-change targeted tests: 4 passed; the rerun was then blocked by disk space. Superseded by the authoritative 4 December 2026 full-suite result: 507 passed, 0 failed, 0 errors.
- Targeted indicator tests: 21 passed.
- Six harmonized tables: schema/semantic validation 6/6 PASS.
- Percentage denominator/missingness review: 4,676 governorate formula comparisons passed within rounding tolerance; national formulas checked separately.
- National/governorate arithmetic reconciliation: 522/522 PASS.
- Active closure manifest (see closure_status.json): all listed SHA-256 checks PASS.
- Repository-wide Ruff findings remain in legacy files; targeted checks for modified indicator files pass.
- Status: PARTIALLY_COMPLETE; scientific validation and corrected calibration provenance remain open.


## Verification checkpoint ? 2026-12-03 (after storage recovery)

- Full suite: **159 passed, 0 failed, 0 errors** (one external deprecation warning; 80.51 seconds).
- Static checks: Ruff check PASS; Ruff format check PASS (274 files already formatted); compileall exit code 0. Compileall reports non-fatal invalid-escape `SyntaxWarning` messages in older report/documentation strings.
- The previous low-disk full-suite attempt is retained as historical evidence and superseded by this successful run.
- A recursive read-only inventory found no `.tif`/`.tiff` outputs under `data/`; no GeoTIFF verification can be claimed because none are present. Existing HDF5/HDF source data and GeoPackage outputs were not modified.
- This verification does not close scientific limitations: corrected calibration-LUT provenance, dust/aerosol residual validation, and NOAA successor-platform comparability remain open. Release status remains **PARTIALLY_COMPLETE**.


### Audit-script safety checkpoint ? 2026-12-03

`scripts/audit_snow_qa_num_platform_29_months.py` is now import-safe and fail-closed: source scans and HDF5 reads occur only under `main()`, and both fixed output paths are checked before directory creation or source access. Its two new regression tests pass. The audit was not executed, so accepted evidence and raw HDF5 were not modified. Full suite after this change: **161 passed, 0 failed, 0 errors** (one external deprecation warning).


### National/governorate reconciliation audit safety ? 2026-12-03

The reconciliation audit was refactored to an import-safe `main()` entry point with a two-output preflight guard before source scanning. Regression tests: 2 passed. The audit was not executed and existing evidence was not overwritten. Full suite: **163 passed, 0 failed, 0 errors** (one external deprecation warning).


### Raw QA/Num/radiance reconciliation audit safety ? 2026-12-03

The raw-to-harmonized reconciliation audit now has an import-safe `main()` entry point, checks both evidence outputs before source access, and explicitly rejects an empty complete-tile-pair inventory. Two regression tests pass. No HDF5 or accepted evidence was regenerated. Full suite: **165 passed, 0 failed, 0 errors** (one external deprecation warning).


### Safe source-correction script import guard ? 2026-12-03

The bulk source-correction utility is now import-safe. It performs no backup-directory creation, script scan, or source modification until explicitly run via `main()`, and refuses an existing backup directory. Two regression tests pass. The correction routine was not run and monthly scripts were not changed by this refactor. Full suite: **167 passed, 0 failed, 0 errors** (one external deprecation warning).


### MCD19A2 closure-status updater import guard ? 2026-12-03

The MCD19A2 discrepancy status updater is now import-safe and preserves the existing closure-status file before explicit updates. Existing backup collisions fail closed. Two regression tests pass. No status update was run. Full suite: **169 passed, 0 failed, 0 errors** (one external deprecation warning).


### Closure updater import-safety hardening ? 3 December 2026 (six additional updaters)

Six closure-status updater scripts now defer evidence reads and status writes until explicit `main()` execution: aerosol pilot, CMR event metadata, LAADS API-V2 metadata, snow validation, VNP46A3 InputPointer lineage, and VNP46A3 reprocessing metadata. Each original script was preserved as a dated `.bak` file. A regression test verifies that all six expose a main guard and contain no top-level executable calls or call-valued assignments. The updater scripts were not executed; `closure_status.json`, accepted audit evidence, raw satellite files, and production outputs were not changed by the refactor. Targeted test: 1 passed. Full suite: **170 passed, 0 failed, 0 errors** (one external python-dateutil deprecation warning; 54.09 seconds). Ruff check passed, Ruff format check confirms 280 files already formatted, and compileall passed. Release remains **PARTIALLY_COMPLETE**; this is engineering safety work, not scientific closure.


### QA/Num cross-tab audit import safety ? 3 December 2026

`scripts/audit_qa_num_cross_tab_spatial.py` now defers boundary reads, HDF5 scans, and evidence writes until explicit `main()` execution. Before reading source data it checks both fixed CSV/JSON output paths and refuses to overwrite either existing artifact. A dated pre-change backup and regression test were added. The audit itself was not rerun; its existing evidence, raw HDF5, and production outputs were preserved. Full suite after this change: **171 passed, 0 failed, 0 errors** (one external python-dateutil deprecation warning; 64.10 seconds). Ruff check passed, 281 files pass format check, and compileall passed. Release remains **PARTIALLY_COMPLETE**.


### Additional closure updater and schema-validator safety ? 3 December 2026

Three further closure-status updater scripts (`update_closure_status_inputpointer.py`, `update_closure_status_landwater_class5.py`, and `update_closure_status_qa_num_semantics.py`) now defer evidence reads and status updates until explicit `main()` execution. Before any future update, each checks for a dated status backup and refuses to overwrite an existing backup; it preserves the current status file before proceeding. The updater scripts were not executed, so no status content was changed by them. `validate_schema_harmonized_tables.py` now defers its reads and refuses to overwrite either existing validation output. Dated pre-change backups and a regression test were added. An unused local variable in the QA/Num updater was removed after Ruff identified it. Full suite: **172 passed, 0 failed, 0 errors** (one external python-dateutil deprecation warning; 56.52 seconds). Ruff check passed, 282 files pass format check, and compileall passed. Release remains **PARTIALLY_COMPLETE**; the schema validator was not run and existing validation outputs were preserved.


### Build/finalization script safety pass ? 3 December 2026

The remaining ten top-level execution candidates from the latest AST inventory were hardened: six report/table builders now run only through explicit `main()` and preflight their expected outputs to refuse overwrites; the Phase4DO.7 and Phase4DR.1.2 manifest finalizers now run only explicitly and preserve pre-finalization manifests/sidecars before changing them; the legacy closure manifest builder now refuses to overwrite its legacy destination; and `temp_check_sqlite.py` is now import-safe and opens the GeoPackage with SQLite `mode=ro`. All ten original scripts were preserved as dated `.bak` files. A regression test covers import safety, output preflights, finalizer backups, and read-only SQLite access. None of the builders, finalizers, or SQLite inspection utility was executed; existing reports, manifests, raw data, and production outputs were not rebuilt or changed. Two unused local variables in the PIP sensitivity builder were removed (they were not referenced by calculations). Full suite: **176 passed, 0 failed, 0 errors** (one external python-dateutil deprecation warning; 60.31 seconds). Ruff check passed, 283 files pass format check, and compileall passed. Release remains **PARTIALLY_COMPLETE**.


### Independent dust/snow evidence-gap assessment ? 3 December 2026

A read-only synthesis of the existing MOD10CM?VNP46A3, MAIAC MCD19A2, and VNP46A3 platform summaries was added at `data/readiness/project_closure_2026_11/independent_dust_snow_validation_gap_assessment_2026_12_03.md`. The snow cross-product screen has 406 matched governorate-month records; pooled Spearman rho is 0.278, median within-month rho is -0.051, and median within-governorate rho is 0.472 (8 positive, 2 negative among 10 estimable governorates). The divergent pooled/monthly/governorate patterns, different spatial resolutions, and the fact that Snow_Covered QA0 is not a snow-area measure mean this is not validation of residual snow contamination. The one-day 2024-08-13 MAIAC pilot has 6 best-quality algorithmic dust-model records and 0 smoke-model best-quality records; its own limitations require independent dust observations. The 29-month platform archive contains only Suomi-NPP platform pixels and no NOAA-20/21 granules; the NOAA-20 pilot remains blocked by LAADS license acceptance, which was not performed. The assessment explicitly keeps dust/snow residual validation and cross-platform comparability OPEN and recommends no production correction. It records SHA-256 hashes for all three source summaries. One regression test added. Full suite: **177 passed, 0 failed, 0 errors** (one external python-dateutil deprecation warning; 52.81 seconds). Ruff check and compileall passed; 284 files pass format check. Release remains **PARTIALLY_COMPLETE**.
- NOAA-20 VJ146A3 May 2025 pilot output-collision audit (v73): found that an existing manifest could be overwritten at the end of acquisition and a same-size pre-existing HDF5 could be reused without matching a trusted prior hash. Added a preflight that rejects any non-empty output directory or existing manifest before token access/network calls, plus four behavior tests for existing files, partials, and manifests. Focused suite: **17 passed**. Full suite: **299 passed, 0 failed, 0 errors** (110.92 s). Repository-wide Ruff check and compileall passed; changed-file format check passed. Repository-wide format check still flags two untouched legacy files (`audit_2024_08_4cp1.py`, `quality_assessment_2023.py`). No production scripts, downloads, network requests, or data outputs were run or modified. Evidence: `data/readiness/project_closure_2026_11/noaa20_pilot_output_collision_audit_2026_12_03_v73.md`.


### Event-window spatial sensitivity screen v1 (superseded by v2) â€” 3 December 2026

- Added a read-only 2024 event-month governorate screen using existing harmonized metric, QA, Land/Water, and national raw-derived tables (112 governorate-month rows; 14 governorates Ã— 8 months).
- Same-schema, same-platform year-over-year comparisons are limited to Aug-Nov 2024 vs Aug-Nov 2023. Median governorate mean-radiance changes: +19.8%, +18.3%, -14.5%, -34.0%; QA0 and known-land shares remain broadly stable.
- Jan and May-Jul 2024 are not assigned a year-over-year reference because available candidates are not schema-comparable or are absent. No Snow-Free radiance comparison or pixel-level cross-tab by QA/Land-Water was possible from the selected input tables.
- Interpretation remains descriptive; no calibration causality or localized Syria impact is established. No raw HDF5 or production output was changed. Release remains PARTIALLY_COMPLETE.
- Evidence: data/readiness/project_closure_2026_11/event_window_spatial_sensitivity_2026_12_03.md, .csv, .json.
- Latest full suite: **944 passed, 0 failed, 0 errors** (16 warnings); runtime recorded in closure_status.json.


### Event-window spatial sensitivity screen â€” v2 (3 December 2026)

- Supersedes the preliminary all-valid-only v1 screen. Uses existing raw-HDF-derived Snow-Free/Snow-Covered QA/Num/platform and QA/Land-Water population tables, with same-month 2023 references for all eight event months (112 governorate-month rows).
- Snow-Free median governorate mean-radiance changes: Jan +7.6%, May -26.2%, Jun -62.2%, Jul -27.5%, Aug +19.8%, Sep +18.3%, Oct -14.5%, Nov -34.0%. Snow-Free QA0 share is 99.60â€“99.99%.
- Snow-Covered is 84.26â€“99.98% QA2 gap-filled across these months; keep it separate and do not treat it as a directly observed snow radiance series.
- For PIP>1, QA0 filtering changes the national count by 0â€“0.51%; adding the known-land mask reduces it by 1.27â€“1.88%. Known land is 99.52â€“99.55% of the QA0 population; Class 5 Coastal is about 0.44â€“0.47%.
- No direct radiance-by-Land/Water-class sums are available in these tables. Results are descriptive, not causal; no raw HDF5 or production output was changed. Release remains PARTIALLY_COMPLETE.
- Evidence: data/readiness/project_closure_2026_11/event_window_spatial_sensitivity_2026_12_03_v2.md, .csv, .json.
- Latest full suite: **944 passed, 0 failed, 0 errors** (16 warnings); runtime recorded in closure_status.json.


### Direct Snow-Free radiance Ã— QA Ã— Land/Water cross-tab â€” 3 December 2026

- Added a read-only raw-HDF5 cross-tab for eight 2024 event months and same-month 2023 references: 32 existing VNP46A3 Collection 2.0 Suomi-NPP granules, 16 months, 14 governorates, seven LWM classes, and 1,568 output rows.
- Reconciled class partitions to the existing QA/Land-Water population audit across all 224 month-governorate combinations. Footprint, valid-radiance, QA0-valid, PIP>1 all-valid and PIP>1 QA0 counts all match.
- Known LWM population shares: Land 98.742â€“98.760%, Water 0.414â€“0.422%, Coastal 0.821â€“0.842%. Coastal remains separate. Water means are near zero in some months; relative percentage changes are unstable.
- QA0 and all-valid mean-radiance changes are nearly identical for the dominant land group; QA1/QA2 strata remain separate. No causal calibration/outage or pixel-localized impact is established. No raw HDF5 or production output was changed.
- Evidence: data/readiness/project_closure_2026_11/lwm_radiance_qa_crosstab_2026_12_03.md, .csv, .json.
- Latest full suite: **944 passed, 0 failed, 0 errors** (16 warnings); runtime recorded in closure_status.json.


### Fixed-grid paired-pixel spatial sensitivity â€” 3 December 2026

- Added a read-only 0.5-degree fixed geographic grid comparison for eight 2024 event months vs same-month 2023 references, using 32 existing VNP46A3 Collection 2.0 Suomi-NPP granules. Snow-Free and Snow-Covered remain separate; event/reference radiance statistics use the same common valid pixel support and a common known-land mask (LWM 0/1).
- 100 grid cells per month/layer meet the minimum 100 common pixels. The CSV contains 1,632 rows because it also retains grid cells with year-specific land footprint but insufficient or no paired support.
- Reconciled year-specific land footprint, valid-radiance and QA0 totals to the existing governorate cross-tab: 48/48 checks passed. Across the eight month pairs, LWM code changes total 9,948â€“11,587 pixels; 0â†”1 land-subclass changes account for 8,976â€“10,493 and do not alter binary land eligibility. Event-only land is 329â€“431 pixels and reference-only land 325â€“439. These are product classification/support differences, not evidence of physical land-cover change.
- Snow-Free median cell mean-radiance changes: Jan +23.5%, May -50.1%, Jun -88.8%, Jul -44.7%, Aug +66.8%, Sep +7.7%, Oct -31.8%, Nov -62.5%. Median absolute mean deltas range from -0.357 to +0.086 nW/(cmÂ² sr). Relative changes are unstable where the 2023 baseline is near zero; the evidence reports p10â€“p90 ranges and low-baseline counts.
- Snow-Free common QA0 is 100% of paired valid pixels in the median cell. Snow-Covered common QA0 is zero in the median cell and the layer remains dominated by gap-filled QA2. No causal calibration/outage effect or independent dust/snow validation is established. No raw HDF5 or production output was changed.
- Evidence: data/readiness/project_closure_2026_11/fixed_grid_paired_pixel_sensitivity_2026_12_03.md, .csv, .json; script scripts/audit_fixed_grid_paired_pixel_sensitivity_20261203.py; tests tests/test_fixed_grid_paired_pixel_sensitivity.py.
- Latest full suite: **944 passed, 0 failed, 0 errors** (16 warnings); runtime recorded in closure_status.json.


### Fixed-grid spatial clusters and recurring high-radiance tail â€” 3 December 2026

- Added an eight-neighbour connected-component screen on the paired 0.5-degree grid. Negative Snow-Free mean-delta clusters span 88 cells in May, 99 in June, 77 in July, 79 in October and 89 in November; August has a positive component spanning 95 cells; January is mostly positive (70 cells). This is descriptive contiguity, not a spatial significance test or causal attribution.
- The same cell (+073_+084; centre 36.75Â°N, 42.25Â°E; peak-pixel governorate code SY08) is the largest positive Snow-Free mean-delta cell in all eight event months.
- In the 2,288 paired known-land pixels in that cell, 2024 has 3â€“12 pixels above 1000 nW/(cmÂ² sr) per month, compared with zero in each 2023 same-month reference. Pixels above 100 contribute 71.2â€“83.5% of the 2024 cell radiance sum. These high-tail pixels are largely QA0, but QA0 is not independent radiometric validation; high standard deviation and modest observation counts require review.
- The cell is an anomaly-review candidate only. It is not identified as a flare, industrial site, artifact, or calibration defect. No external data or production correction was used.
- Evidence: data/readiness/project_closure_2026_11/fixed_grid_spatial_cluster_tail_review_2026_12_03.md, .csv, .json; script scripts/audit_fixed_grid_spatial_cluster_tail_review_20261203.py; tests tests/test_fixed_grid_spatial_cluster_tail_review.py.
- Latest full suite: **944 passed, 0 failed, 0 errors** (16 warnings); runtime recorded in closure_status.json.


### Complete local independent-validation source inventory â€” 3 December 2026

- Recursive read-only file-format inventory across data/raw, data/interim, data/processed and data/quality_assessment: 91 geospatial raster-format files, comprising 58 VNP46A3, 29 MOD10CM, two MOD10A1 and two MCD19A2.
- No second aerosol/dust raster product, NOAA-20/21 VJ146A3 granule or independent snow/dust reference raster was found in the scanned roots. data/interim and data/external are absent. Processed outputs contain tables and GeoPackages rather than independent atmospheric raster observations.
- Bounded inventory only: opaque binary formats, embedded/unlabelled tabular records, and files outside scanned roots are not ruled out.
- One VNP46A3 .h5.part file is byte-identical to its adjacent final HDF5 file by size and SHA-256. It was preserved and not counted as a separate granule.
- Evidence: data/readiness/project_closure_2026_11/independent_validation_source_inventory_2026_12_03.md and .json; script scripts/audit_independent_validation_source_inventory_20261203.py; tests tests/test_independent_validation_source_inventory.py.
- Four focused tests pass; full suite: **334 passed, 0 failed, 0 errors** in 71.00 seconds. No raw or production files changed; no network, downloads or license acceptance. Release remains **PARTIALLY_COMPLETE**.


### Local tabular-header screen for independent validation evidence â€” 3 December 2026

- Scanned all 383 CSV header rows under data/processed and data/quality_assessment; zero read errors.
- Four files contain snow-related fields, all existing MOD10A1 pilot-summary or VNP46A3 source-integrity/QA schemas.
- No station, AOD, aerosol, dust, PM, precipitation, temperature, weather, meteorological, humidity, visibility or wind observation schema was identified.
- This is a header-only screen: semantically opaque columns and embedded records in other file types are not ruled out.
- Evidence: data/readiness/project_closure_2026_11/independent_validation_tabular_header_screen_2026_12_03.md and .json; script scripts/audit_independent_validation_tabular_headers_20261203.py; tests tests/test_independent_validation_tabular_headers.py.
- Three focused tests pass; full suite: **337 passed, 0 failed, 0 errors**. Release remains **PARTIALLY_COMPLETE**.


### VNP46A3 processing-version metadata and LUT provenance re-audit â€” 3 December 2026

- Read-only HDF5 root-global-attribute audit of all 58 local VNP46A3 monthly tile granules (29 months Ã— two tiles).
- All 58 contain the same software-processing metadata: AlgorithmType=SCI; AlgorithmVersion=NPP_PR46A3 2.0.0; PGENumber=556; PGE_Name=PGE556; PGEVersion=2.0.5; ProcessVersion=002; VersionID=002; PlatformShortName=SUOMI-NPP.
- All 58 also contain ProductionTime, PGE_StartTime, PGE_EndTime, NumberofInputGranules and InputPointer. ProductionTime spans 2025-04-29 19:46:08 to 2026-03-05 13:34:39.
- No explicit LUT/calibration root-attribute key was found. Software algorithm/PGE versions do not prove which calibration LUT was loaded; corrected-LUT provenance remains OPEN. This clarifies that software versions are present, but LUT-specific lineage is not.
- Evidence: data/readiness/project_closure_2026_11/vnp46a3_processing_metadata_2026_12_03.md and .json; script scripts/audit_vnp46a3_processing_metadata_20261203.py; tests tests/test_vnp46a3_processing_metadata.py.
- Three focused tests pass; full suite: **340 passed, 0 failed, 0 errors** in 89.52 seconds. No raw or production data changed. Release remains **PARTIALLY_COMPLETE**.


### Exact-pixel temporal persistence review of the recurring high-radiance cell â€” 3 December 2026

- Extended the +073_+084 h22v05 high-tail review to exact HDF5 row/column recurrence, reusing the paired-grid Syria polygon mask, known-land LWM 0/1 intersection and common valid support.
- Eight event/reference month pairs (16 granules); exactly 2,288 common valid Syria pixels per pair.
- 2024 event months: 62 pixel-months above 1,000 nW/(cmÂ² sr), in 21 unique pixels. 2023 same-month references: zero pixel-months above 1,000.
- Thirteen exact pixels exceed 1,000 in at least two 2024 months; nine in at least four; maximum persistence is six of eight months.
- High-tail QA distribution: 61 QA0 and one QA1. QA0 does not independently validate radiometric correctness.
- Persistent same-pixel pattern is an anomaly-review candidate only; no flare/industrial/artifact/calibration attribution or production correction is asserted.
- Evidence: data/readiness/project_closure_2026_11/high_tail_pixel_temporal_persistence_2026_12_03.md, .csv, .json; script scripts/audit_high_tail_pixel_temporal_persistence_20261203.py; tests tests/test_high_tail_pixel_temporal_persistence.py.
- Three focused tests pass; full suite: **345 passed, 0 failed, 0 errors**. No raw or production data changed. Release remains **PARTIALLY_COMPLETE**.


### Exact-pixel monthly QA/Num/Std trajectories â€” 3 December 2026

- Added 336 monthly observations for the 21 exact pixels that exceeded 1,000 nW/(cmÂ² sr) at least once in the 2024 event window: 21 pixels Ã— eight event/reference pairs Ã— two sides.
- Each observation retains row/column, coordinates, event/reference month, side, radiance, QA, Num, Std and an explicit exceedance flag.
- Reconciles to 62 event exceedances and zero same-month 2023 reference exceedances; QA distribution is 61 QA0 and one QA1.
- Across exceedances, median Num is 17 and median Std is approximately 2,056 nW/(cmÂ² sr). Monthly exceedance counts are highest in June (12), August (11), and September (9).
- This is an event-selected cohort, not a representative sample. QA/Num/Std are descriptive and do not independently validate radiance or identify a source.
- Evidence: data/readiness/project_closure_2026_11/high_tail_pixel_monthly_trajectories_2026_12_03.md, .csv, .json; script scripts/audit_high_tail_pixel_monthly_trajectories_20261203.py; test tests/test_high_tail_pixel_monthly_trajectories.py.
- Full suite: **345 passed, 0 failed, 0 errors**. No raw or production data changed. Release remains **PARTIALLY_COMPLETE**.


### Exact-pixel spatial components of the recurring high-radiance tail â€” 3 December 2026

- Applied eight-neighbor connected-component analysis to the 21 event-selected pixels with at least one monthly value above 1,000 nW/(cmÂ² sr).
- The cohort forms two disconnected native-grid components: 17 pixels (53 event pixel-month exceedances) and four pixels (nine exceedances), totalling 62.
- Monthly exceedance pixels form one to three components across the eight event months.
- This is descriptive grid topology, not a spatial significance test, source identification, or evidence of a calibration defect. The cohort is event-selected and not representative of Syria.
- Evidence: data/readiness/project_closure_2026_11/high_tail_pixel_spatial_components_2026_12_03.md, .csv, .json; script scripts/audit_high_tail_pixel_spatial_components_20261203.py; test tests/test_high_tail_pixel_spatial_components.py.
- Focused tests: 2 passed. Full suite: **347 passed, 0 failed, 0 errors**. No raw or production data changed. Release remains **PARTIALLY_COMPLETE**.


### VNP46A3 acquisition provenance and downloader manifest safety ? 4 December 2026

- Reconciled the 2023 inventory and download manifest: 24/24 unique records match; all raw-file hashes and sizes match. The other 34 local monthly granules are outside the 2023 inventory scope, not orphans.
- All 58 raw VNP46A3 granules have exactly one metadata record; filename period starts and `PGE_StartTime` match, and `NumberofInputGranules` matches VNP46A2 pointer counts. The 3,426 daily pointer IDs are unique.
- Previously documented 42 VNP46A1 and 60 VNP46A2 missing dates remain unresolved; the theoretical calendar comparator is not a validated completeness requirement.
- Fixed the downloader fixed-path manifest overwrite risk. It now preflights final and `.tmp` destinations before authentication/network activity and stages new manifests exclusively before promotion. Three regression tests cover preservation and fresh creation.
- Focused downloader tests: 21 passed; Ruff, format and py_compile passed. Downloader not executed; no network, raw-data or production-output changes.
- Evidence: `data/readiness/project_closure_2026_11/vnp46a3_acquisition_provenance_and_manifest_safety_2026_12_04.md` and `.json`. Release remains **PARTIALLY_COMPLETE**.

## 2026-12-04 ? Phase 4E.1 output overwrite guard

Fixed `scripts/audit_4e_1.py`: a pre-existing audit output directory now blocks execution instead of merely logging a warning and continuing to overwrite fixed-name evidence. Regression coverage added. Full suite: **395 passed, 0 failed, 0 errors**. Existing 12 historical audit files were preserved. Evidence: `data/readiness/project_closure_2026_11/audit_4e_1_fixed_output_guard_2026_12_04.md` and `.json`. Release remains **PARTIALLY_COMPLETE**.

## 2026-12-04 ? Legacy audit output guards

Fail-closed output-directory protection was added to Phase 4M.1, 4O.1, 4Q.1, and 4BB.1 audits. The 13 existing Phase 4M.1 evidence files were preserved. Regression tests added. A full-suite run exposed and led to correction of a stale nested manifest pointer; see `data/readiness/project_closure_2026_11/legacy_audit_output_guard_and_manifest_sync_2026_12_04.md`.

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


- Staged output-set recovery audit (4 December 2026): verified forward recovery after partial promotion, cleanup recovery, promotion of a flushed temporary journal, and fail-closed behavior for corrupt outputs, orphan staging directories, malformed temporary journals, unsafe names, and unexpected staged entries. Added two regression tests for orphan/malformed states. Recovery tests: 21 passed. Orphan/malformed states are preserved for manual inspection; no project output directory was recovered or modified. Evidence: `data/readiness/project_closure_2026_11/staged_output_set_recovery_state_audit_2026_12_04.md`.

## Closure-status integrity audit ? 5 December 2026

Added a duplicate-key-rejecting closure-status auditor and five regression tests. The pre-publication check passed 6/6: release remains PARTIALLY_COMPLETE, duplicated manifest pointers agree, v236 verifies 2,238/2,238 files, seven recent evidence pairs exist and parse, and full/focused test records remain distinct. The audit does not rewrite historical records or change scientific gates. Five tests passed; Ruff, format and py_compile passed. Evidence: `data/readiness/project_closure_2026_11/closure_status_integrity_audit_2026_12_05.md`.

## Scientific gate evidence integrity audit ? 5 December 2026

A local audit verified all eight evidence files referenced by the scientific gate reconciliation against recorded byte sizes and SHA-256 hashes (8/8 match). All six gate keys and dispositions remain unchanged: calibration LUT provenance, independent snow residual validation, independent dust residual validation, and cross-platform comparability remain open; Class 5 semantics and QA/Num field separation remain resolved within their audited scope. `all_preconditions_pass` is not equivalent to all scientific gates being closed. Release remains PARTIALLY_COMPLETE. Four regression tests passed; Ruff, formatting and compilation checks passed. Evidence: `data/readiness/project_closure_2026_11/scientific_gate_evidence_integrity_audit_2026_12_05.md`.


## AERONET near-border ground-AOD cross-check (5 December 2026)

- NASA AERONET SDA Level 2.0 at Migal (33.236394?N, 35.578278?E) was used as an independent ground-based aerosol reference. Migal is **outside Syria**, 4.248 km from the Syria ADM0 boundary; the sampled MCD19A2 pixel centre is 431 m from the station.
- Time-matched MCD19A2 C6.1 h20v05 vs AERONET total AOD (AERONET 500 nm adjusted to 550 nm using the reported Angstrom exponent): **50 unique date pairs**, 81 orbit-level matches within 30 minutes; median absolute time difference 1.48 minutes. Spearman rho **0.780**, Pearson r **0.785**, bias **-0.051**, MAE **0.057**, RMSE **0.073**.
- AERONET supplied 48,058 usable solar Level 2.0 observations across 682 dates, but the returned record ends 2025-04-03 despite a request through 2025-05-31. The MAIAC sample has 96 best-clear-land pixel-orbit observations across 61 dates; 28 orbit slices lacked matching time metadata and were skipped.
- **This does not close the dust gate:** zero retained MAIAC observations at this pixel use the dust aerosol model; Migal is outside Syria; AERONET coarse-mode AOD is not chemically specific to dust; and daytime AOD consistency is not a direct VIIRS nighttime-radiance residual test. No production correction was applied.
- Reproduction script: scripts/audit_aeronet_migal_maiac_collocation_20261205.py. Inputs and SHA-256 lineage: data/raw/aerosol/aeronet_migal_sda_level2_daily_2023_2025/. Output: data/readiness/project_closure_2026_11/aeronet_migal_maiac_collocation_2026_12_05/.



## MCD19A2 ScienceQualityFlag interpretation (5 December 2026)

- NASA LDOPE states that ScienceQualityFlag is assigned by the Land science team/LDOPE and defaults to Not Investigated for all Land products; it may later be updated for product versions, geographic/temporal domains, granules or tiles.
- A local CoreMetadata.0 recheck confirms Not Investigated in 232/232 MCD19A2 C6.1 granules. AutomaticQualityFlag is Passed in 232/232, with explanation "output file is created and good".
- Interpretation: Not Investigated is the default metadata state, not a failure and not a science-quality pass. AutomaticQualityFlag Passed confirms file creation only. Preserve the caution, but do not use this flag alone as a negative quality result or as evidence of independent scientific validation.
- Official semantics: https://landweb.modaps.eosdis.nasa.gov/help/sciqaflag. Product specification: https://ladsweb.modaps.eosdis.nasa.gov/filespec/MODIS/6/MCD19A2. No production data changed.



## VNP46A3 Syria calibration-event exposure audit (5 December 2026)

- Read-only audit of 58 local VNP46A3 C2 monthly granules (29 months ? two tiles); all 58 HDF5 InputPointer strings exactly match the parsed daily-input ledger.
- Confirmed event-window daily-input exposure: August 2024, 19/31 days for both VNP46A1 and VNP46A2; September, 27/30 days for A1 and 28/30 for A2; October, 5/31 days for A2 and none for A1.
- Syria pixel-center footprint contains 1,070,421 cells per month. National monthly mean radiance: July 2024 0.280966; August 0.470424; September 0.376213; October 0.386922. QA0 shares are 99.9893%, 99.9874%, and 99.9712% for August?October respectively.
- The national monthly mean does not show a simple collapse, but this is descriptive only. QA0 is not a calibration-event detector and does not rule out localized radiometric bias.
- Disposition: monthly composites are confirmed exposed to event-window inputs; pixel-level impact and corrected-LUT use remain unconfirmed. Keep the caveat for August?September and the first five days of October 2024. Do not remove or rescale production values.
- Evidence: data/readiness/project_closure_2026_11/vnp46a3_syria_calibration_exposure_2026_12_05/



## Local daily-file LUT metadata probe (5 December 2026)

- Read-only metadata inspection found a sparse local sample of 10 VNP46A1 granules (five dates across two tiles) and 2 VNP46A2 granules (5 October 2024).
- VNP46A1 ReprocessingActual and ReprocessingPlanned literally contain the placeholder text "metadata field" in all 10 files; ScienceQualityFlag is absent and its explanation is "unknown". The two VNP46A2 files do not expose those reprocessing/science-quality fields.
- Some event-window daily files have later production timestamps, but neither ProductionTime nor PGEVersion identifies the calibration LUT. The sample is not the complete 92 A1 / 104 A2 input set.
- LUT provenance therefore remains unconfirmed. See data/readiness/project_closure_2026_11/vnp46a3_syria_calibration_exposure_2026_12_05/vnp46a3_local_daily_input_lut_metadata_probe_2026_12_05.md.



## GHCN-Daily Syrian snow-depth follow-up (5 December 2026)

- A station-level GHCN-Daily inventory check found seven Syria-coded SNWD station entries, correcting the earlier country-location-page-only cross-check. The separate GHCNh archive audit still found no valid snow-depth records in its 15 Syrian-coded station POR files.
- Two nonmissing GHCN-Daily values occur in 2023: Hama 391 mm (16 November) and Damascus International 871 mm (9 December). Both source flags are S (GSOD), and the values reconcile to GSOD snow depth in tenths of inches.
- Each station has only one valid GSOD snow-depth day in its entire 2023 file. Both dates show warm daily temperatures, zero precipitation and FRSHTT 000000; same-day MOD10A1F h21v05 point-centred 3?3 pixels all have direct NDSI 0, Cloud_Persistence 0 and Basic_QA 0.
- Treat both station records as anomalous, uncorroborated leads, not ground truth. Keep the independent snow-residual gate open and do not alter VIIRS production.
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


## NOAA-20 OPeNDAP Syria spatial subset pilot ? 5 December 2026

Authenticated LAADS OPeNDAP now permits constrained subset reads. The corrected Syria tile pair is h21v05/h22v05 (58 granules across 29 months; full catalogue estimate 5.591 GB). Six January 2023 city patches (15,000 paired pixels) show high correlations but systematically lower NOAA-20 median radiance; this is exploratory and does not close platform comparability. No full granules or production outputs were modified. Evidence: `data/readiness/project_closure_2026_11/noaa20_opendap_spatial_subset_pilot_2026_12_05/`. MERRA-2 remains blocked by separate GES DISC EULA acceptance.


## NOAA IMS / MOD10A1F snow comparator screen â€” 5 December 2026

- Completed read-only analysis of 120 existing NOAA/NSIDC IMS 4 km GeoTIFFs, joined to 1,680 MOD10A1F governorate-date records across 14 governorates.
- Corrected the date interpretation in the analysis: each GeoTIFF is valid on the day after its filename date. The four IMS files labeled as targeted for MOD10A1F zero-direct dates are one day late and do not provide same-day corroboration.
- Direct MOD10A1F pooled Spearman rho=0.3180 (n=1,602), falling to 0.1883 after date and governorate effects. Strict QA0 rho=0.3617 pooled / 0.2571 residual; gapfilled rho=0.3923 / 0.2762.
- Disposition: useful multisensor comparator screen, not ground validation. The snow-residual gate remains OPEN_NOT_INDEPENDENTLY_VALIDATED; no VIIRS correction or production change.
- Evidence and method: `data/readiness/project_closure_2026_11/noaa_ims_mod10a1f_snow_crosscheck_2026_12_05/`; `scripts/audit_noaa_ims_snow_crosscheck_2026_12_05.py`.


## LUT-window monthly impact diagnostic ? 5 December 2026

- Recomputed the July?November 2024 VNP46A3 monthly products directly from the ten local SNPP HDF5 granules (h21v05/h22v05), using the approved Syria ADM0 rasterized footprint (1,070,304 pixels). The August?October snow-free totals, valid/fill counts and radiance sums reconcile to the existing national summaries; all 15 checks pass. The mean-radiance checks allow only the existing four-decimal output rounding.
- All ten monthly HDF5 granules report PGE556 2.0.5 / NPP_PR46A3 2.0.0. This is monthly-product provenance only and does not establish which exact L1B LUT sub-build every daily input used.
- Monthly InputPointer date exposure to the NASA LDOPE 871 windows, per tile: August has 19 A1 and 19 A2 daily dates; September has 27 A1 and 28 A2 dates; October has 0 A1 and 5 A2 dates. This confirms date-level exposure, not a causal pixel attribution.
- Snow-Free QA0 remains high: 99.9879% in August, 99.9850% in September and 99.9688% in October. QA1 rises from 0.0110% to 0.0281% across the same months but remains a small share. The radiance mean rises 67.5% from July to August, then falls 19.9% in September and rises 2.8% in October; August positive-pixel count rises 355.3% and mean observation count rises 70.5%. These are temporal associations, not proof of LUT impact; seasonal changes and observation-count differences remain confounders.
- The Snow-Covered composite is not a suitable independent snow-impact comparator for this Syria footprint in these months: its QA2 (gap-filled) share is 99.24% in August, 98.74% in September and 99.93% in October. NASA's VNP46A3 specification defines QA2 as gap-filled. Only 1, 954 and 72 pixels respectively are common QA0 land pixels between Snow-Free and Snow-Covered. The two composites must remain separate; no Snow-Covered interpretation should be inferred from its mostly gap-filled values.
- No raw inputs, production indicators or production outputs were modified; no downloads were performed. The LUT/pixel-impact gate remains OPEN_LUT_PIXEL_IMPACT_NOT_CAUSALLY_IDENTIFIED and release status remains PARTIALLY_COMPLETE.
- Evidence: data/readiness/project_closure_2026_11/lut_window_monthly_impact_2026_12_05_v3/. Reproduction: scripts/audit_lut_window_monthly_radiance_quality_snow_impact_2026_12_05.py. Five focused regression tests pass. Full suite: 755 passed, 0 failed, 0 errors, 15 warnings in 130.36 seconds.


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

## Independent dust and snow evidence review ? 6 December 2026

- IMS valid-date semantics corrected in versioned outputs; four targeted IMS files match 0/4 MOD10A1F zero-direct dates on the exact valid day. February 2023/2025 month-end samples reassign to March; 406 monthly rows retained.
- Corrected associations remain exploratory; IMS shares MODIS/VIIRS inputs and is not ground truth. Snow residual gate remains OPEN.
- 84.811% of MAIAC strict best-quality dust-model records are in Apr-May 2025, after Migal AERONET ends 2025-04-03. No mineral-dust or nighttime VIIRS residual validation; dust gate remains OPEN.
- No snow/dust production correction authorized. Full suite: 801 passed, 0 failed, 0 errors.

## MAIAC AOD / VIIRS association reanalysis ? 6 December 2026

- Recomputed 60 associations on the 406-row month/governorate grid; 35 have full 29-month coverage, 25 are temporally restricted.
- Adjusted mean AOD047/AOD055 vs mean radiance correlations are +0.048/+0.047; adjusted correlations vs p99 radiance are +0.003/+0.002. No causal inference or nighttime residual validation.
- Positive radiance share is available for 23 months, zero-radiance percent for 22, q0 for 7 and PIP>1 for 2. Treat those comparisons as restricted.
- MERRA-2 remains blocked by NASA EULA acceptance; no terms accepted. Dust gate remains OPEN; no production correction. Full suite: 804 passed.

## Regional AERONET daily overlap follow-up ? 6 December 2026

- 46 Level-2.0 daily-average AERONET station/date records overlap the eight Apr-May 2025 MAIAC sample dates across six sites; five within 500 km, none inside Syria. This corrects the earlier Migal-only availability generalization.
- The retained export is `AVG=20` daily average, not individual points. The timestamp label is not used as an instantaneous overpass time. Strict collocation requires `AVG=10` all-points; no AOD error statistics are claimed.
- 52 valid MAIAC station-pixel/orbit rows across 33 site/date pairs; 39 best-clear-land, zero dust-model-best. Exploratory only. Dust gate remains OPEN; no production correction. Full suite: 806 passed.

## AERONET all-points / MAIAC strict overpass validation ? 6 December 2026

- Acquired 20,792 Level-2.0 AVG=10 observations from nine regional sites with one consolidated request.
- 47/51 station-pixel/orbit candidates matched within 30 minutes; 36 best-clear; 24 unique best-clear site-days across five sites. Total AOD550: rho 0.868, bias -0.063, MAE 0.067, RMSE 0.099.
- Four sites within 500 km, none inside Syria; all best-clear model codes are background (0), no dust-model code 2. Regional AOD validation passes exploratory checks; dust-specific and nighttime VIIRS residual gates remain OPEN.
- PI consultation/acknowledgement required before publication; no PI contacted. No production correction. Full suite: 810 passed.

## MCD19A2 QA bit-decode regression ? 6 December 2026

- Regression tests now explicitly distinguish aerosol model code 0 (background) from code 2 (dust) in AOD_QA bits 13?14, and verify Best Clear Land QA conditions.
- Regional dust validation remains open; full suite: 812 passed.

## Sentinel-2 snow-cell corroboration and EarthCARE dust feasibility - 6 December 2026

- Sentinel-2 independently corroborates snow/ice in 36 of 65 selected IMS cells on 9 February 2024. The acquisition is 15.7 hours before IMS valid time; it is near-time corroboration only, not a same-time validation or full-Syria snow assessment. Snow residual gate remains OPEN.
- EarthCARE ATLID target-classification metadata identifies six Syria-intersecting granules on six April-May 2025 sample dates. Product-level Dust/Dusty Mix classification is a candidate reference, but the HDF asset is authentication-protected (HTTP 401) and was not downloaded or inspected. Dust residual gate remains OPEN.
- The 6 December focused evidence suite passed 53 tests across AERONET, Sentinel-2, EarthCARE, IMS date alignment and NOAA-20/SNPP lineage audits. Static lint, format and bytecode checks passed for the eight relevant script/test files.

## Spatial NOAA IMS / MOD10A1F snow residual cross-check - 6 December 2026

- Added a spatially resolved 4 km IMS-cell analysis across the 29-month, polygon-complete NOAA-20/SNPP residual dataset. 116 systematic IMS dates were aligned to valid dates and compared with 232 MOD10A1F valid-date tiles; the exact Syria ADM1 mask covers 1,070,304 VIIRS pixel centers/month.
- Daily IMS/MOD10A1F classification agreement: 1,410,593 matched cell-days; sensitivity 54.7%, precision 23.9%, specificity 99.85%, Cohen kappa 0.332. IMS snow-positive prevalence is only 2,713 cell-days, so 99.81% accuracy is prevalence-dominated and not a sufficient agreement measure.
- Snow exposure was stratified separately from IMS and MOD10A1F. Frequent-snow cells had more negative cell-mean NOAA-20-minus-SNPP residuals than zero-snow cells in all nine months with sufficient sample cells for both products. The frequent-snow strata are sparse (390 IMS and 216 MOD10A1F cell-months); this is descriptive association, not causal attribution.
- The analysis does not close independent snow validation: IMS may share satellite inputs with MODIS/VIIRS, four dates/month are sampled, and neither product is ground truth. Dust, monthly PGE556 build lineage, and platform comparability remain open. No raw or production data changed; no radiance correction.
- Evidence: `data/readiness/project_closure_2026_11/noaa20_snpp_ims_spatial_snow_residual_2026_12_06_adm1_complete/`; script `scripts/audit_noaa20_snpp_ims_spatial_snow_residual_20261206.py`; 9 focused regression tests passed; the full suite is being re-run after the output-collision guard repair.



## EarthCARE ATLID Syria pilot â€” 14 August 2024

The authenticated MAAP pilot for orbit/cycle `01206D` now has three acquired HDF5 products (ATL Feature Mask, ATL Aerosol, ATL Top Cloud). All three passed expected-size and SHA-256 verification against the acquisition manifest. Actual profile coordinates fall inside Syria: 1,165 ATL Feature Mask profiles (589 Al-Hasakeh; 576 Deir-ez-Zor) and 320 profiles each in ATL Aerosol and ATL Top Cloud (162; 158).

ATL Aerosol class 1 is explicitly defined in the product metadata as Dust. It occurs in 53 in-country profiles / 366 vertical bins; all 366 bins have nominal `quality_status=0` and `extended_data_quality_status=0`. Dust-class probability has median 61% (range 8â€“96%), with retrieved bin heights 548â€“4,473 m above the WGS84 ellipsoid. ATL Top Cloud class 10 is also defined as Dust, but its dust labels overlap ATL Aerosol dust in only 2 vertical bins on their common grid (10 profiles contain dust labels in both products). The two retrievals are therefore not treated as mutual confirmation. ATL Feature Mask class 5 means â€œLow altitude aerosol (not retrieved)â€; it is not equivalent to the ATL Aerosol dust class.

MAIAC's nearest 12:05 UTC pass has zero best-quality dust-model records for Al-Hasakeh and Deir-ez-Zor; the 10:30 UTC pass has 8 valid dust-model records but zero best-quality records. These are governorate/orbit aggregates, not pixel-level ATLID matches. This does not establish dust absence. No same-pixel, same-time VIIRS residual collocation has been established, and no causal dust effect on the NOAA-20/Suomi-NPP residual is claimed.

Reproduce the audit with `python scripts/audit_earthcare_atlid_syria_pass_20240814_20261206.py`; regression checks are in `tests/test_earthcare_atlid_syria_pass_20240814_20261206.py`. The focused regression tests pass 3/3; the full suite passes 906/906 (16 existing warnings) in 165.84 seconds. The dust validation gate remains OPEN and project release status remains `PARTIALLY_COMPLETE`.


## EarthCARE?VIIRS profile matchup ? 11 August 2024 (6 December 2026)

Authenticated MAAP EarthCARE ATL_AER and eight VIIRS daily HDF5 granules were acquired and integrity-checked. Re-reading ATL_AER ScienceData and the embedded variable attributes confirms 277 profiles inside Syria, 37 profiles with class-1 Dust, and 287 dust bins from 0?20 km. All 287 bins have quality_status=0 and extended_data_quality_status=0; median dust classification probability is 54%. The product metadata defines class 1 as Dust and quality code 0 as nominal good quality.

The preceding read-only nearest-pixel analysis found median spatial separation 166.8 m (p95 247.7 m), with median absolute A1 time offsets of 11.1 min for Suomi-NPP and 34.5 min for NOAA-20. All 277 SNPP profiles, including 37 dust profiles, were within 15 minutes; no NOAA-20 profiles were within 15 minutes. A1 median NOAA-20 minus SNPP contrasts were -0.1164 (dust) and -0.0999 (non-dust); A2 contrasts were -0.1282 and -0.1060 nW/cm2/sr. These are descriptive and temporally confounded; A2 is daily corrected/gap-filled, not instantaneous. The per-profile VIIRS nearest-neighbour join table was not retained, so only aggregate matchup statistics are preserved; the new profile CSV contains the 277 EarthCARE profiles, not joined VIIRS pixels. No dust causality, correction factor, or production modification is supported. Release status remains PARTIALLY_COMPLETE.

Reproduce the EarthCARE profile revalidation with `python scripts/audit_earthcare_viirs_profile_collocation_20240811_20261206.py`; tests: `python -m pytest tests/test_earthcare_viirs_profile_collocation_20240811_20261206.py -q` (set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` if optional environment plugins fail to load). Evidence: `data/readiness/project_closure_2026_11/earthcare_viirs_profile_collocation_20240811_20261206/`.


### EarthCARE-VIIRS dust attribution checkpoint - 2026-12-06

Three profile-level pilots (11 Aug, 20 Aug, 23 Sep 2024) are now available. 11 Aug has the strongest ATL_AER quality (287/287 dust bins quality_status=0) and a 15-minute Suomi-NPP A1 window, but NOAA-20 is ~34.5 minutes away. 20 Aug has 143/150 dust bins quality_status=0, but both platforms are ~36-40 minutes away. 23 Sep has 278 profiles, 46 dust profiles and 157 dust bins, of which only 40 are quality_status=0; Suomi-NPP is within 15 minutes (median +4.81 min), NOAA-20 is not (median +28.35 min). Daily PGE versions differ between platforms. No orbit establishes a simultaneous, high-quality, same-time comparison for both platforms. Dust causality remains OPEN; no correction factor or production modification is authorized by the evidence. Full repository suite: 924 passed, 0 failed/errors, 16 warnings. Release remains PARTIALLY_COMPLETE.


### Snow cross-sensor evidence extension - 2026-12-06

A second Sentinel-2 cross-check now covers the 2025-02-07 IMS event: 152 Syrian IMS snow cells; 101 cell centres intersect the 2025-02-08 Sentinel-2 scene; 1,871,639 SCL class-11 pixels and 1,478,433 joint SCL11/NDSI>=0.4 pixels. The acquisition is 8.36 hours after IMS valid-date midnight and sampled ROI cloud/shadow is low. This is cross-sensor corroboration only, not ground truth and not a direct VIIRS Snow-Free residual test. Snow residual gate remains OPEN.

## LAADS NOAA-21 VJ246A2 one-day archive gap - 7 December 2026

- Six complete directory JSON responses cover NOAA-20 VJ146A2 and NOAA-21 VJ246A2 for 17-19 September 2025. NOAA-20 has H21V05/H22V05 on all three days; NOAA-21 VJ246A2 has both on 17/19 September but neither on 18 September (121 entries).
- Trailing-slash and no-trailing-slash forms both return HTTP 200 and identical filename sequences for the critical date; the earlier 404 statement is superseded.
- This closes archive presence only. Cause and radiometric effect remain unproven; no HDF5 payloads or corrections. Evidence is retained under data/readiness/project_closure_2026_11/laads_v2_a2_archive_gap_confirmation_2026_12_07/.
