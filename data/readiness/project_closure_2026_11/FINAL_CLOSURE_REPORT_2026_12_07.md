# Final Closure Report - Syrian Nighttime Lights Monitoring

- Last verified closure artifact manifest: v440 (5062/5062 entries); all paths project-relative; SHA-256 sidecar valid.
**Audit checkpoint:** 8 December 2026  
**Release status:** PARTIALLY_COMPLETE
**Scope:** closure of the existing release candidate; no new feature development.

## 8 December manifest integrity update

The local closure-artifact manifest advanced from v438 to v439. Five legacy Windows-absolute backup paths inherited from earlier snapshots were normalized to project-relative paths after confirming that each target exists inside the project root and matches its recorded size and SHA-256. The v438 manifest and sidecar remain preserved as historical records. The v439 manifest contains 5,059 unique project-relative artifact paths; its parent link to v438 and its SHA-256 sidecar are verified. The mutable `closure_status.json` pointer registry and the manifest/sidecar themselves are deliberately excluded from the artifact list to avoid a self-referential hash cycle; their pointer and sidecar checks are performed separately. The public GitHub source clone does not contain this private evidence manifest or the local raw-data tree.

## Executive disposition

The software and artifact-integrity checks pass within the audited scope. The project is suitable for a qualified research/release-candidate publication with explicit limitations. It is not scientifically complete: exact monthly PGE556 sub-build provenance, independent snow/dust ground validation, and causal explanation of the NOAA-20/Suomi-NPP bias remain unresolved.

No radiance correction, snow mask, dust correction, raw-input mutation, or production-output change was applied.

## Verified technical state

- Full repository suite after the Windows staged-promotion repair and current closure synchronization: **947 passed, 0 failed, 0 errors, 16 warnings** (119.22 seconds). The report-promotion path now uses os.replace for same-volume atomic directory promotion; its three focused regression tests pass.
- The new metadata crosswalk and exact-Syria decomposition tests pass; the two new audit/test files pass focused Ruff check, Ruff format check, and Python compilation.
- Repository-wide Ruff remains non-clean: 195 lint findings and 45 files requiring formatting. Do not claim a repository-wide lint/format pass.
- The global Python environment has 11 pip-check conflicts among unrelated installed application stacks; none maps to the 12 direct project import roots in the audited static inventory. Clean isolated installation and end-to-end reproduction remain unproven.

## Scientific findings and release decisions

### Exact Syria cross-platform comparison

The exact Syria ADM1 pixel-centre mask covers **31,038,816 pixel-month positions** over 29 months. There are **31,037,777 valid paired radiance observations** and **30,719,216 strict QA0/common-Land-Water pairs**.

For the exact Syria footprint, NOAA-20 minus Suomi-NPP mean difference is **-0.0755568 nW/cm^2/sr**, MAE **0.1695945**, and RMSE **5.8747124** for all valid pairs. For the strict QA0/common-LWM subset, mean difference is **-0.0752855**, MAE **0.1689387**, and RMSE **5.8518946**. The RMSE is strongly affected by a small extreme-radiance tail; no observations were removed or winsorized. Bias varies by Land/Water class, baseline brightness and month. It is not a uniform additive offset.

The earlier 66.79-million / -0.1368 summary describes a wider bounding window, not the Syria ADM1 footprint; it must not be used as the Syria denominator or mean. No causal mechanism or correction factor is validated.

### Monthly PGE and LUT provenance

Authenticated read-only OPeNDAP DAS metadata was retrieved for **58/58 NOAA-20 VJ146A3 monthly granules** and paired to **58/58 local Suomi-NPP VNP46A3 granules**. Both platforms expose PGE556 2.0.5, AlgorithmVersion NPP_PR46A3 2.0.0, and ProcessVersion 002 across all 58 matched month/tile pairs.

The metadata does not expose the 2.0.5-0 versus 2.0.5-1 suffix. NASA PCR 25-001 describes the LWM fix in the latter build, but the exact build used by these granules is not proven. The separate NOAA-20 daily SDR crosswalk reconciles 52/52 DNB InputPointer references from eight sampled VJ146A1 granules and 182 source-LUT references; this is sampled upstream provenance, not all 29 months' pixel-level processing history. NASA LDOPE Known Issue 871 was rechecked on 7 December 2026: its live page still shows Status 'Note', last updated 10 October 2024, and says VCST would deliver a new LUT and reprocess the affected SNPP dates; the public issue page does not record closure (https://landweb.modaps.eosdis.nasa.gov/displayissue?id=871). NASA's PCR 25-001 explicitly distinguishes 2.0.5-0 (solar-zenith change) from 2.0.5-1 (solar-zenith change plus LWM fix); LAADS documents PGE_Name/PGEVersion as the published global provenance fields. See https://modaps.modaps.eosdis.nasa.gov/cgi-bin/PCR_detail.cgi?file=/VNP/VNP_PCR25-001.dat and https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VNP46A3/.

### Snow

Sentinel-2 corroborates selected IMS snow cells on two events, with partial coverage. IMS/MODIS/VIIRS spatial and daily residual screens show associations that weaken or change under brightness stratification. The available station records do not establish reliable Syrian ground truth.

Decision: DO_NOT_APPLY_SNOW_CORRECTION. Independent ground validation and causal attribution remain open.

### Dust and aerosol

The 116-period MCD19A2 screen contains 18,283 best-quality algorithmic dust-model records among 32,641,832 strict clear-land best records (0.0560%). The 7 April 2025 event accounts for 72.26% of those labels. Nearby AERONET coarse-mode observations and a 24-hour MERRA-2 subset over 59 Syria grid-cell centres provide regional context, not in-country ground truth. EarthCARE ATLID/VIIRS profile matchups on three 2024 passes are spatially close but not simultaneously matched for both VIIRS platforms; aerosol classifications are algorithmic retrievals, not ground truth.

Decision: retain 7 April 2025 as a candidate regional coarse-aerosol event only. DO_NOT_APPLY_DUST_CORRECTION. Systematic dust-residual validation remains open.

### PIP threshold policy

The threshold decision is resolved as a release policy: retain all nine radiance thresholds (0.1–10 nW/cm^2/sr) as descriptive sensitivity scenarios. No universal lit/urban/industrial threshold is designated without independent labelled reference data. Percentages are shares of valid raster pixels, not population, built-up area, or physical lit-area shares. SY01 has only 652 rasterized pixels and requires a small-denominator caveat.

### Resolved semantics and bounded coverage

- Land/Water class 5 remains Coastal and separate from land and water.
- QA and Num remain separate product fields.
- Raw audit coverage and standardized national table coverage are not interchangeable. National indicator tables cover 17 months; national quality and Land/Water tables cover 12 months.
- VIIRS radiance is a proxy and does not by itself prove GDP, electricity consumption, population return, reconstruction, or damage.

## Release gates

| Gate | Disposition | Release treatment |
|---|---|---|
| Software tests | Passed: 947/947 after Windows atomic-promotion repair | Accept within recorded scope |
| Artifact integrity | Manifest v440 verified; 5062/5062 entries and SHA-256 sidecar valid | Accept |
| Monthly PGE556 major/minor version | Confirmed 58/58 on both platforms | Accept |
| Exact PGE556 sub-build / monthly LWM fix | Unconfirmed | Explicit caveat |
| Daily NOAA-20 SDR LUT lineage | 52/52 sampled InputPointers reconciled | Sampled provenance only |
| Daily SNPP Issue 871 A1 input LUT lineage | 92 current granules / 94 possible tile-date records; 210/210 linked SDR DAS records; 31 mixed v3.1.0.35/v3.1.0.37 family dates and 15 uniform v3.1.0.36 dates | Current archived A1 input chain resolved for available files; 2024-09-26 absent in both tiles; coincides with documented GPS outage |
| CMR alternate-collection/revision inventory | One C2.0 collection per VNP46A1/A2/A3; no revision 2 across 200 inspected A1/A2/A3 granules | No separate alternate collection or metadata revision found; payload overwrite not excluded |
| SNPP A2/A3 reprocessing lineage | A2 104/108; A3 4/4 monthly granules; PGE 2.0.5 | DAS/InputPointer lineage unavailable behind Earthdata Login; unresolved |
| Platform bias cause | Open | Report exact Syria statistic; no correction |
| Daily A2 three-platform pilot | 12/12 source HDF5 files verified; 756,627 strict common pixels; 245,916 high-cloud-clear sensitivity pixels | Descriptive two-day A2 evidence only; causal attribution remains open |
| Snow ground validation / causality | Open | No snow mask/correction |
| Dust ground validation / causality | Open | No dust correction |
| PIP threshold selection | Resolved policy: no single threshold | Publish sensitivity grid |
| Clean-environment reproducibility | Open | No portable lock/clean install claim |

## Final release recommendation

Retain PARTIALLY_COMPLETE. Publish only as a qualified research/release candidate with the above limitations. Do not claim validated cross-platform harmonization, causal dust/snow attribution, ministry approval, or operational readiness. Reopen scientific gates only when genuinely independent evidence or authoritative processing provenance becomes available.

**Report control:** documentation and release-disposition artifact only. Raw scientific inputs and accepted production outputs were not changed.


### SNPP Issue 871 — full daily input-LUT crosswalk (7 December 2026)

A metadata-only audit now covers **all 92 current CMR VNP46A1 granules found out of 94 possible tile/date records** in the published Issue 871 A1 window (DOY 226–272, 2024-08-13 to 2024-09-28). Both Syria-adjacent tiles h21v05/h22v05 are absent for DOY270 (2024-09-26). The 92 current granules' InputPointer attributes resolve to **336 SDR references and 210 unique VNP02DNB granules**; all 210 unique SDR DAS records were retrieved and all daily/SDR DAS snapshot hashes verified. No science payloads were downloaded and no raw or production data were modified.

All 92 current A1 granules report PGEVersion 2.0.14; their ProductionDateTime values span 2024-12-03 to 2025-01-15. The 210 unique SDR inputs split into **146 SDRs carrying three LUT families at v3.1.0.35_20240809 and two at v3.1.0.37_20240709** (CAL_STATIC, CAL_RSB_DYNAMIC, CMN at .35; CAL_DNB_DYNAMIC and CAL_STRAYLIGHT_DYNAMIC at .37) and **64 SDRs carrying all five families at v3.1.0.36_20240913**. The first family combination covers 31 observed dates (2024-08-13 to 2024-09-12); the uniform .36 combination covers 15 observed dates (2024-09-13 to 2024-09-28). No observed date mixes the two family-version combinations. The mixed-family SDRs were produced 2024-11-22 to 2025-01-06, and current A1 granules for those dates still point to them, including the inspected 2024-08-13 A1 granule produced 2025-01-14. The .35 references are limited to CAL_STATIC, CAL_RSB_DYNAMIC and CMN; the DNB dynamic and straylight references are .37. Thus, later A1 production does not mean corrected-LUT SDR inputs were used. The 438/320/292 counts are LUT-family filename references, not unique SDR granules.

The expanded CMR inventory found **104/108 VNP46A2 granules** for DOY 226–279; both tiles are absent on DOY270 and DOY271 (2024-09-26 and 2024-09-27). All 104 report PGEVersion 2.0.5 and ProductionDateTime from 2025-02-10 to 2025-02-12. For August and September monthly windows, **4/4 VNP46A3 granules** were found; all report PGEVersion 2.0.5 and production dates 2025-04-29 / 2025-05-19.

The missing A1/A2 dates overlap the separate NASA-documented SNPP GPS/geolocation outage: operational product subscriptions were suspended 2024-09-25 at 14:00 UTC, with the final outage defined as 2024-09-26 00:00 UTC through 2024-09-27 17:30 UTC. This is a strong temporal correspondence and a plausible explanation for the missing tile/date records, but it does not independently prove the cause of each absent Black Marble granule.

The CMR collection inventory returned one Collection 2.0 record each for VNP46A1/A2/A3 and NOAA-20 VJ146A1/A2/A3. No second CMR metadata revision was found for any of the **200 current A1/A2/A3 granule concepts** inspected. This is a CMR metadata finding only: it does not exclude science-file bytes being overwritten without a new concept/revision. A2/A3 DAS requests against both LAADS OPeNDAP and Earthdata Cloud `prod-lads` endpoints failed at Earthdata Login (HTTP 401), so their per-granule InputPointer/LUT lineage could not be checked.

NASA's Collection 2.0 User Guide documents that VNP46A2 consumes VNP46A1, and VNP46A3 consumes both VNP46A1 and VNP46A2. Thus, the verified A1 old-LUT input lineage is directly relevant upstream evidence for downstream A2/A3 interpretation, but it does not prove which exact A1/A2 granule versions were consumed by each A2/A3 output. The dependency assessment is documented separately in `issue871_downstream_dependency_assessment_2026_12_07.md`. NASA LDOPE Issue 871 remains publicly marked Note; no closure confirmation was found.

**Updated gate:** SNPP upstream daily SDR LUT lineage is fully crosswalked for all 92 current A1 granules found (92/94 possible tile/date records). The first 31 observed dates still point to old-LUT SDR inputs and the final 15 observed dates point to later-LUT SDR inputs; both tiles are absent on 2024-09-26. CMR searches found no separate alternate Collection or second metadata revision for the selected A1/A2/A3 granules, but this does not exclude a payload overwrite under an unchanged CMR concept. A2/A3 InputPointer/LUT lineage and any replacement-payload confirmation remain unresolved because DAS access redirected to Earthdata Login. The physical cause of the Syria cross-platform bias and any defensible calibration correction also remain unresolved. No correction was applied. See `snpp_issue871_daily_lut_full_crosswalk_2026_12_07/ISSUE871_CLOSURE_INTERPRETATION_2026_12_07.md` and its hash-inventoried snapshots.


### NOAA-20 / NOAA-21 A2 LAADS archive-gap confirmation (7 December 2026)

A fresh read-only LAADS API-V2 content/details audit retrieved the complete directory JSON for NOAA-20 VJ146A2 and NOAA-21 VJ246A2 on 17-19 September 2025 (six responses). Each request returned HTTP 200. NOAA-20 contains both Syrian tiles (H21V05 and H22V05) on all three dates. NOAA-21 VJ246A2 contains both tiles on 17 and 19 September, but its 18 September directory contains 121 entries and neither Syrian tile. The adjacent-day presence and same-day NOAA-20 presence confirm a one-day, two-tile directory-availability gap specific to NOAA-21 VJ246A2 in the queried archive.

Both URL spellings (with and without a trailing slash) were separately rechecked for 18 September for both products. All four requests returned HTTP 200 without redirects and produced identical filename sequences per product. This supersedes the earlier cross-check note that stated the trailing-slash form returned HTTP 404.

**Disposition:** the LAADS directory-presence question for these two tile/date records is closed. The cause (production, publication, or archive ingestion), possible availability through another delivery path, and any radiometric impact remain unproven. This finding does not explain the 29-month NOAA-20/Suomi-NPP bias and does not justify a correction or exclusion. No HDF5 payloads were downloaded; no science data or production outputs were modified.

Evidence and all six raw JSON responses: data/readiness/project_closure_2026_11/laads_v2_a2_archive_gap_confirmation_2026_12_07/.

### Daily three-platform A2 pilot â€” 7â€“8 February 2025

A matched daily-product pilot was executed using VNP46A2 (Suomi-NPP), VJ146A2 (NOAA-20) and VJ246A2 (NOAA-21) for 7â€“8 February 2025 over tiles h21v05 and h22v05. Eight NOAA granules were downloaded into a separate staging directory; four matching Suomi-NPP granules were reused from local raw data. All 12 inputs passed size/SHA-256 checks, HDF5 opening, required dataset/shape checks (2400Ã—2400), and radiance scale/offset checks (1/0).

On 756,627 strict common pixels (Mandatory_Quality_Flag 0 on all platforms, matching valid land/water class, and night flag), pooled mean differences were:
- NOAA-20 minus Suomi-NPP: âˆ’0.028768 nW/cmÂ²/sr (MAE 0.160986)
- NOAA-21 minus Suomi-NPP: +0.122923 nW/cmÂ²/sr (MAE 0.227137)
- NOAA-20 minus NOAA-21: âˆ’0.151692 nW/cmÂ²/sr (MAE 0.260619)

A further high-cloud-clear subset of 245,916 pixels (high cloud-mask quality, clear/probably-clear detection, no shadow/cirrus on all platforms) yielded respective biases âˆ’0.049349, +0.161894 and âˆ’0.211243 nW/cmÂ²/sr. The three pairwise differences were derived from the same three radiance arrays; the algebraic identity was verified with maximum absolute discrepancy zero.

Coverage is unbalanced: the strict 7 February h22v05 contribution is only 49 pixels. This is a two-date daily A2 pilot, not a 29-month characterization and not the monthly A3 product used for the principal long-term comparison. It does not identify a causal calibration mechanism, does not justify a correction factor, and does not change any production values or masks. Full inputs, per-tile/date metrics, land/water breakdowns, hashes, validation, and reproduction script are retained under data/staging/platform_triple_sample_2025_02/.

### Three-platform daily A2 pilot — spatial block uncertainty (8 December 2026)

The existing 7–8 February 2025 NOAA-20/NOAA-21/Suomi-NPP daily A2 pilot was independently reproduced from its 12 registered HDF5 granules. All file sizes and SHA-256 hashes match the prior integrity register; platform latitude/longitude axes match exactly. All nine pooled pair/filter metric rows reproduce the accepted pilot values within 1e-6. No raw or production file was modified.

A 3,000-replicate geographic block bootstrap was added, resampling 20×20 native-grid pixel blocks and aggregating both dates within each block. This avoids treating hundreds of thousands of spatially dependent pixels as independent observations. Results (nW/cm²/sr):

- base_QA0_QFvalid / NOAA20_minus_SNPP: n=802,154; bias=-0.026980; MAE=0.160710; RMSE=1.704845; spatial-block 95% CI [-0.034053, -0.019808] (2,414 blocks).
- base_QA0_QFvalid / NOAA21_minus_SNPP: n=802,154; bias=+0.122122; MAE=0.225797; RMSE=1.251886; spatial-block 95% CI [+0.116932, +0.127755] (2,414 blocks).
- base_QA0_QFvalid / NOAA20_minus_NOAA21: n=802,154; bias=-0.149102; MAE=0.259862; RMSE=1.917529; spatial-block 95% CI [-0.156922, -0.142010] (2,414 blocks).
- strict_common_LWM_night / NOAA20_minus_SNPP: n=756,627; bias=-0.028768; MAE=0.160986; RMSE=1.576585; spatial-block 95% CI [-0.035175, -0.021989] (2,413 blocks).
- strict_common_LWM_night / NOAA21_minus_SNPP: n=756,627; bias=+0.122923; MAE=0.227137; RMSE=1.257717; spatial-block 95% CI [+0.117342, +0.128731] (2,413 blocks).
- strict_common_LWM_night / NOAA20_minus_NOAA21: n=756,627; bias=-0.151692; MAE=0.260619; RMSE=1.703670; spatial-block 95% CI [-0.159471, -0.144181] (2,413 blocks).
- high_cloud_clear_sensitivity / NOAA20_minus_SNPP: n=245,916; bias=-0.049349; MAE=0.207057; RMSE=0.835663; spatial-block 95% CI [-0.058217, -0.040602] (1,176 blocks).
- high_cloud_clear_sensitivity / NOAA21_minus_SNPP: n=245,916; bias=+0.161894; MAE=0.281062; RMSE=0.759280; spatial-block 95% CI [+0.154297, +0.169541] (1,176 blocks).
- high_cloud_clear_sensitivity / NOAA20_minus_NOAA21: n=245,916; bias=-0.211243; MAE=0.331552; RMSE=0.848678; spatial-block 95% CI [-0.222395, -0.200553] (1,176 blocks).

The base QA0/QF-valid stratum contains 802,154 pixels: NOAA-20 minus Suomi-NPP bias −0.026980 (95% block CI −0.034053 to −0.019808); NOAA-21 minus Suomi-NPP +0.122122 (CI +0.116932 to +0.127755); NOAA-20 minus NOAA-21 −0.149102 (CI −0.156922 to −0.142010). The stricter common-LWM/night subset contains 756,627 pixels and preserves the same direction. The high-cloud-clear sensitivity subset contains 245,916 pixels and also preserves the direction, with larger absolute differences.

Interpretation remains bounded: only two dates and two tiles; daily A2 is not monthly A3; the block intervals do not establish seasonal or 29-month generalization. This evidence supports a platform-dependent difference in this small daily sample, but it does not identify a causal calibration mechanism, explain the long-term A3 bias, or justify any correction factor.

Reproduction: `scripts/audit_three_platform_a2_spatial_block_bootstrap_2025_02_07_08.py`; detailed outputs: `data/readiness/project_closure_2026_11/daily_a2_spatial_block_bootstrap_2025_02_07_08/`.


## 8 December Collection 2 / Issue 871 lineage decision

The local August and September 2024 monthly VNP46A3 files are already Collection 2.0 (`VersionID=002`, `PGE556 2.0.5`, `NPP_PR46A3 2.0.0`, LandSIPS). The August h21v05/h22v05 filenames and production timestamps match the LAADS ArchiveSet 5200 directory. Their monthly `InputPointer` attributes each list 31 daily A1 and 31 daily A2 inputs; the 19 A1 inputs within the August Issue 871 window per tile match the 92-granule daily A1 crosswalk. The September monthly files each list 29 A1 and 28 A2 inputs; 27 in-window A1 inputs per tile match the crosswalk (September 26 is absent).

Correct family-level reading of the 210 SDR crosswalk: 146 SDRs (August 13?September 12) carry .35 in CAL_STATIC/CAL_RSB_DYNAMIC/CMN and .37 in CAL_DNB_DYNAMIC/CAL_STRAYLIGHT_DYNAMIC; 64 SDRs (September 13?28) carry .36 in all five families. Do not describe the first 146 as uniformly using v3.1.0.35. This proves the exact filenames declared by current A1-linked SDR inputs, not that the mixed family set fully corrected Issue 871. A2 upstream InputPointer/LUT lineage and any byte-level payload replacement remain unresolved; the public Issue 871 status remains Note. No radiance correction was applied.

Decision artifact: `docs/release_candidate_2026_11/ISSUE871_COLLECTION2_LINEAGE_DECISION_2026_12_08.md`.

## Closure index reconciliation ? 8 December 2026

The local closure artifact index was advanced from v440 to v441 after the supplemental Issue 871 SDR InputPointer provenance memo was created. A full integrity pass on v441 verified all 5,063 indexed entries by path, size, and SHA-256; no absolute paths or hash mismatches were found. Its SHA-256 sidecar and both `closure_status.json` manifest pointers matched.

Supplemental evidence: `data/readiness/project_closure_2026_11/ISSUE871_SDR_LUT_INPUTPOINTER_PROVENANCE_FINDING_2026_12_08.md`. This memo records the SDR LUT-family filenames exposed through the available A1 InputPointer chain. It does not establish causal attribution of the platform bias, nor complete A2/A3 LUT lineage. The unresolved limits and the decision not to apply a cross-platform, snow, or dust correction remain unchanged.

The local manifest is now v442, which indexes this report reconciliation as well as the supplemental memo. This is a local evidence-index update, not a change to the public GitHub release. The scientific release state remains `PARTIALLY_COMPLETE`; operational/ministry readiness is not claimed.


## 9 December 2026 — current closure synchronization

The current scientific decisions, October 2026 V7 source-grid result, independent public CLDMSK comparison, and project study register are consolidated in data/readiness/project_closure_2026_11/closure_integration_update_2026_12_09_v1.md. The four scientific gates are explicitly disposed as: snow association only (causality unproven); dust not independently validated (causality unproven); sampled daily SDR LUT provenance partly established but monthly PGE556/LWM build unverified; and exact-Syria platform bias quantified but causally unexplained. No correction is authorized.

The V7 A1/L1B result uses the corrected HDF-EOS upper/left cell-edge registration and supports within-platform source-radiance lineage for 17–20 October only. Its extreme-error tail remains visible. The separate public MVCM case-control comparison is not the original A1-declared VCM mask and does not establish cloud-screening causality. Full details, limitations, and reproduction references are in the integration update and docs/PROJECT_STUDY_REGISTER_2026_12_09.md.

**Current 9 December technical checkpoint:** the recorded full test suite is 963 passed, 0 failed, 0 errors, 16 warnings. The current closure artifact manifest is v455 (5,219 entries; SHA-256 sidecar verified). Earlier manifest and test counts elsewhere in this historical report remain dated checkpoints, not current pointers. Release status remains PARTIALLY_COMPLETE.

No raw inputs, production radiance values, masks, or accepted outputs were changed; no new data were downloaded and no correction factor was applied.


## 9 December 2026 — regression-test correction

The focused regression set passed **46 tests with 0 failures and 1 third-party deprecation warning**. A stale test assertion that pinned the closure pointer to historical manifest v452 was replaced with a pointer-driven check. The October 2026 study README now explicitly distinguishes the 157 files in the seven original acquisition groups from the 170-file total including 13 public MVCM comparison granules, and records the 17 earlier-manifest VCM entries as LICENSE_REQUIRED while retaining the 39-file original pointer inventory limitation.
