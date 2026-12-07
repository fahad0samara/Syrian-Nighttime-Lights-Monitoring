# Final Closure Report — Syrian Nighttime Lights Monitoring

**Audit checkpoint:** 7 December 2026  
**Release status:** `PARTIALLY_COMPLETE`  
**Scope:** closure of the existing release candidate; no new feature development.

## Executive disposition

The project has passed the recorded software, artifact-integrity, and reproducibility checks within the audited scope. It is suitable for a technically controlled, explicitly qualified release candidate. It is **not scientifically complete**: cross-platform calibration provenance, snow residual validation, and systematic dust attribution remain unresolved. No correction factor, snow mask, or dust correction has been applied to production data.

## Verified technical state

- Latest recorded full repository test run before this report: **942 passed, 0 failed, 0 errors, 16 warnings** in 143.64 seconds; Ruff and Ruff format checks passed. This report is documentation-only; the full suite is not claimed to have been rerun after it.
- Latest focused closure-sync suite: **13 passed, 0 failed, 0 errors**.
- At report preparation, the active parent artifact manifest was v395 (**4,708/4,708** entries SHA-256 verified, zero bad hashes); its sidecar and closure-status pointers were verified before this report. A subsequent local-only closure checkpoint produced v396 (**4,713/4,713** entries verified; SHA-256 `1906e1416df2365e6cc4ad4accbee30387560ee2f30998e2f9b0fd8b28b1b3bb`). The v396 manifest and `closure_status.json` are intentionally excluded from the public GitHub repository; they remain in the private local evidence copy.
- Production/raw scientific outputs were not modified by the closure checkpoint; no scientific correction was applied.

## Scientific findings and release decisions

### Cross-platform comparison

The 29-month matched comparison contains **66.79 million valid paired pixels**. NOAA-20 minus Suomi-NPP mean difference is **−0.1368 nW/cm²/sr**, MAE **0.2424 nW/cm²/sr**, and Pearson correlation **0.8946**. This establishes a measured difference, not its cause or a validated harmonization function. Do not apply a multiplicative or additive correction from these summary statistics.

### Calibration/LUT provenance

All 58 local Suomi-NPP VNP46A3 monthly granules expose PGE556 version `2.0.5`; metadata does not distinguish `2.0.5-0` from `2.0.5-1`. The exact corrected land-water-mask build therefore remains unconfirmed. PGE version and production date alone are insufficient evidence of LUT/build identity.

### Snow

The daily event residual analysis shows that unadjusted snow-minus-clear contrasts change after stratification by baseline brightness; A2 and governorate patterns are not consistent. Other snow products are exploratory or multisensor consistency checks, not independent ground truth. Decision: `DO_NOT_APPLY_SNOW_CORRECTION`. Keep the independent snow-residual validation gate open.

### Dust/aerosol

The MCD19A2 screen covers 116 sampled 8-day periods and 232 granules; strict clear-land best-quality dust-model labels are sparse and concentrated in the 7 April 2025 event. One event-specific MERRA-2 daily subset (three variables, 59 Syria grid-cell centres) and nearby AERONET context support a candidate regional dust episode, but do not establish nighttime VIIRS radiance causality or explain the platform bias. Monthly MERRA-2 and CAMS EAC4 series remain unacquired. Decision: no dust correction; systematic dust-residual validation remains open.

### Other resolved semantics and bounded coverage

- Land/Water class 5 is Coastal and remains separate from land and water.
- QA and Num remain separate product fields.
- Raw audit coverage and standardized national table coverage are not interchangeable. The national indicator tables cover 17 months; national quality and Land/Water tables cover 12 months. Do not describe these tables as complete 29-month series.
- VIIRS radiance is a proxy and does not by itself prove GDP, electricity consumption, population return, reconstruction, or damage.

## Release gates

| Gate | Disposition | Release treatment |
|---|---|---|
| Software tests, lint, formatting | Passed at recorded checkpoint | Accept within recorded scope |
| Artifact hashes and manifest v395 | Passed before this report | Superseded by local-only v396 after report preparation; v396 registry is not published in this repository |
| Platform bias attribution/calibration | Open | Report measured difference; no correction |
| PGE556 exact build suffix/LUT | Unconfirmed | Explicit provenance caveat |
| Snow residual validation | Open | No snow mask/correction |
| Dust residual validation | Open | No dust correction |
| Monthly national table completeness | Limited | Publish month coverage beside each table |
| PIP threshold selection | Decision required | Document chosen threshold and sensitivity rationale before substantive claims |

## Storage and acquisition constraint

At the last measured checkpoint, free space on the system drive was approximately **1.32 GB**, below the project's 1.5 GB acquisition safety floor. Do not initiate bulk downloads until storage is restored and rechecked. This report does not delete backups or historical evidence.

## Final release recommendation

Retain the formal state `PARTIALLY_COMPLETE`. Permit only a qualified technical/research release that carries the limitations above, preserves the no-correction decisions, and does not imply ministry approval or scientific validation that has not been obtained. The unresolved scientific gates are accepted limitations for this bounded closure checkpoint, not evidence that the underlying questions have been solved. Reopen them only when genuinely new, independent evidence or authoritative LUT provenance becomes available.

## Authoritative evidence locations

- `data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/`
- `data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07/`
- `data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/`
- `data/readiness/project_closure_2026_11/noaa20_snpp_spatial_dust_snow_residual_2026_12_06_adm1_complete/`

**Report control:** documentation and release-disposition artifact only. It does not alter scientific input/output rasters or apply a correction.
