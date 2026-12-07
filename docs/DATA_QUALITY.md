# Data Quality, Environmental Confounders & Scientific Controls (Phase 1.2 Revision)
## Syrian Nighttime Lights Monitoring

> **Historical planning document — superseded by the release-candidate audit.** The strict QA=0-only policy below is not the current core-series implementation. Current core metrics use the valid-radiance population and report QA separately; the QA=0/known-land candidate series remains distinct. Use `docs/release_candidate_2026_11/DATA_QUALITY.md` for current verified definitions and limitations.

This document details the physical, atmospheric, and sensor-related factors affecting nighttime light remote sensing in Syria, updated following the Phase 1.2 technical review.

---

## 1. Quality Flag Semantics & Gap-Filled Observation Policy

### 1.1 VNP46A3 Collection 2.0 QA Architecture
The NASA Black Marble Collection 2.0 monthly product (`VNP46A3`) provides an explicit 8-bit Quality Assessment (QA) layer for every composite:
- **`0 = Good Quality`**: Clear-sky observations used in the monthly composite exceed 3 passes ($N_{\text{obs}} > 3$). High observational confidence.
- **`1 = Poor Quality`**: Number of valid passes is $\le 3$. Prone to residual cloud edges, aerosol noise, or twilight stray light.
- **`2 = Gap Filled`**: The pixel lacked enough clear observations during the month due to persistent cloud cover. **The pixel value was infilled using a temporal/climatological model based on historical observations**.
- **`255 = Fill Value`**: Missing data (e.g., ocean, non-land surface, or permanent mask).

### 1.2 Strict Policy on Gap-Filled Values
> [!IMPORTANT]
> **Zero Synthetic Imputation in Primary Indicators**: Gap-filled pixels (QA = 2) represent model-generated climatological values rather than direct physical observations of ground illumination. Including gap-filled pixels in primary radiance metrics would manufacture artificial recovery trends or mask real conflict-induced blackouts during cloudy months.

**Governance Rules**:
1. **Exclusion from Primary Metrics**: Primary observed-radiance indicators (Mean, Median, Area-Weighted Radiance, Directional Radiant Intensity, $\text{PIP}$) strictly ingest pixels with **QA = 0**.
2. **Independent Quality Tracking**: Valid observation counts ($N_{\text{valid}}$) are reported independently from total composite pixel counts.
3. **Coverage Impact**: Excluding gap-filled pixels results in lower Valid Observation Coverage ($\text{VOP}$) during winter months over western Syria. This drop is an honest, scientifically valid reflection of persistent meteorological cloud cover, preventing false inferences.
4. **Diagnostic Reporting**: The pipeline computes the **Gap-Filled Fraction ($\text{GFP}$)** as a separate metadata indicator:
   $$\text{GFP}_{g,t} = \frac{N_{\text{gap\_filled}}}{N_{\text{total}}} \times 100\%$$

---

## 2. Satellite Platform Consistency: Suomi-NPP vs. NOAA-20

### 2.1 Mission Comparison & Orbital Mechanics

| Feature | Suomi-NPP VIIRS (`VNP46A3`) | NOAA-20 VIIRS (`VJ146A3`) |
| :--- | :--- | :--- |
| **Launch Date** | October 28, 2011 | November 18, 2017 |
| **Operational Temporal Span**| April 2012 – Present | January 2018 – Present |
| **Equator Crossing Time** | **~1:30 AM local solar time** | **~2:20 AM local solar time** |
| **Orbital Separation** | Lead satellite | Trails Suomi-NPP by **50 minutes** in same orbit |
| **Radiometric Calibration** | Onboard solar diffuser + monthly lunar calibration | Onboard solar diffuser + monthly lunar calibration |
| **Bandpass / RSR** | DNB spectral bandpass: 500–900 nm | Minor Relative Spectral Response (RSR) variations |

### 2.2 The 50-Minute Overpass Difference as a Comparability Issue
The 50-minute pass offset between 1:30 AM and 2:20 AM must be evaluated as a **potential comparability issue**, *not* automatically as an instrument bias:
- **Diurnal Human Activity & Curfews**: In Syrian cities where municipal power rationing, neighborhood private generator cutoffs, or commercial curfews take effect at 2:00 AM, NOAA-20 will record a real physical reduction in light compared to Suomi-NPP.
- **Steady-State Emitters**: In continuous highway corridors, industrial plants, and petroleum flaring fields, lighting is constant, and observations should show high radiometric alignment.
- **Platform Governance**:
  1. Suomi-NPP (`VNP46A3`) is the **sole continuous primary baseline** for all 2012–present longitudinal indicators.
  2. NOAA-20 (`VJ146A3`) is retained as an **independent, separately documented platform series** (`radiance_snpp` vs. `radiance_noaa20`).
  3. **Zero silent blending**: The two platforms will never be merged into a single composite without documented cross-calibration.

### 2.3 Proposed Cross-Calibration Validation Test (Phase 2 / Phase 4)
Using the parallel 2018–present overlapping record (~8 years of concurrent monthly data):
1. Compute monthly governorate radiances independently for both platforms.
2. Fit Reduced Major Axis (RMA) linear regression models across all 14 governorates:
   $$R_{\text{NOAA-20}} = \beta_0 + \beta_1 R_{\text{SNPP}} + \epsilon$$
3. Perform Bland-Altman agreement analysis to detect whether systematic offsets vary by urban density (curfew sensitivity) versus rural/desert baselines.

---

## 3. Physical Validity: Radiance-Area Integrals vs. Hemispheric Radiant Flux

### 3.1 Critique of the Lambertian Assumption in Urban Lighting
The previously proposed Total Hemispheric Radiant Flux formula assumed a Lambertian profile:
$$\Phi_{\text{hemi}} = \pi \cdot 10^{-5} \sum R_i \cdot A_i \quad [\text{Watts}]$$

**Is the Lambertian assumption physically defensible?**
**NO.**
- **Non-Isotropic Urban Radiation**: Artificial light sources (luminaires with downward cut-off shielding, vertical architectural floodlights, automotive headlamps) are strongly directional.
- **Angular Distortion**: Studies (*Kyba et al., 2014; Li et al., 2019*) demonstrate that multiplying nadir nocturnal radiance by $\pi$ introduces errors of 20% to 60% relative to true integrated hemispheric flux.
- **Physical Classification**:
  1. **Radiance-Area Integral / Radiant Intensity ($I_{\text{sum}}$ in $\mu\text{W}\cdot\text{sr}^{-1}$)**: Represents total radiant power emitted per unit solid angle in the direction of the satellite sensor. **Mathematically rigorous, physically defensible, and free of Lambertian assumptions**.
  2. **Area-Weighted Mean Radiance ($\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$)**: Corrects for latitude-dependent cell area distortion while remaining in native measured units.
  3. **Hemispheric Radiant Flux ($\Phi$ in Watts)**: Unverified approximation. Designated as **EXPERIMENTAL** and excluded from production monitoring.

---

## 4. Coverage Threshold Sensitivity Analysis

### 4.1 Rationale for Parameterization
Applying a rigid 90% Valid Observation Coverage ($\text{VOP}$) threshold across Syria causes major scientific distortions:
- **Winter Frontal Clouds in Western Syria**: In coastal and mountain governorates (Tartous, Lattakia, Idlib, Rif Dimashq), winter cloud systems frequently reduce clear-sky coverage to 70–85%. A rigid 90% cutoff would suppress all winter data, destroying longitudinal seasonal continuity.
- **Administrative Area Asymmetries**:
  - **Damascus (`SY01`)**: Has $\approx 640$ pixels ($118\ \text{km}^2$). A cloud patch over just 70 pixels drops coverage below 90%.
  - **Homs (`SY06`)**: Has $\approx 241,000$ pixels ($42,223\ \text{km}^2$). A 10% cloud gap covers $24,100$ pixels (an unobserved area larger than entire provinces).

### 4.2 Configurable Coverage Tiers
The monitoring engine implements a parameterized threshold ($\tau_{\text{cov}}$), defaulting to **70%** for pilot evaluation, while categorizing observation reliability:
- **Tier 1 (High Reliability)**: $\text{VOP} \ge 85\%$ (Full confidence).
- **Tier 2 (Moderate Reliability)**: $70\% \le \text{VOP} < 85\%$ (Usable; caution flag).
- **Tier 3 (Low Reliability)**: $50\% \le \text{VOP} < 70\%$ (Advisory warning in reports).
- **Tier 4 (Severely Degraded)**: $\text{VOP} < 50\%$ (Indicators suppressed to `NULL`).

### 4.3 Proposed Sensitivity Test in Phase 2 Pilot
The pilot pipeline will run sensitivity evaluations across **60%, 70%, 80%, 85%, and 90%** thresholds to quantify:
- The exact number of governorate-months retained versus suppressed per tier.
- The trade-off between winter temporal continuity and cloud-fringe contamination.
- Impact on small urban enclaves (Damascus) versus large desert provinces.

---

## 5. Mountain Snow Validation Test Protocol

To quantify residual snow artifacts in the `AllAngle_Composite_Snow_Free` layer:
1. **Define Test Zones**:
   - Mount Hermon (*Jabal al-Shaykh*, elevation up to $2,814\ \text{m}$, Quneitra/Rif Dimashq).
   - Anti-Lebanon Mountain Crest (Rif Dimashq, elevation $> 2,000\ \text{m}$).
   - Syrian Coastal Range (*Jabal al-Ansariyya*, Lattakia/Tartous, elevation $> 1,500\ \text{m}$).
   - Jabal al-Druze (As-Sweida, elevation $\approx 1,800\ \text{m}$).
2. **Benchmark Against Independent Snow Cover**:
   - Correlate 2023–2024 monthly radiances from `AllAngle_Composite_Snow_Free` with daily snow fraction from MODIS/VIIRS Snow Cover products (`VNP10A1` / `MOD10A1`).
   - Determine whether unclassified sub-pixel snow causes residual winter radiance spikes.

---

## 6. Master Indicator Decision Table

| Indicator Name | Mathematical Definition | Physical Units | Processing Status | QA & Inclusion Rules |
| :--- | :--- | :--- | :---: | :--- |
| **Mean Observed Radiance** ($\overline{R}_{g,t}$) | $\frac{1}{N_{\text{valid}}} \sum_{i \in \mathcal{V}} R_i$ | $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$ | **PRODUCTION (Pilot Approved)** | Quality = 0 strictly. Excludes gap-filled (QA=2). Suppressed if $\text{VOP} < 50\%$. |
| **Median Observed Radiance** ($\widetilde{R}_{g,t}$) | $\text{median}(\{R_i \mid i \in \mathcal{V}\})$ | $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$ | **PRODUCTION (Pilot Approved)** | Quality = 0 strictly. Robust against flaring/industrial outliers. Suppressed if $\text{VOP} < 50\%$. |
| **Area-Weighted Mean Radiance** ($\overline{R}_{\text{area}, g, t}$) | $\frac{\sum R_i A_i}{\sum A_i}$ | $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$ | **PRODUCTION (Pilot Approved)** | Quality = 0 strictly. Accounts for latitude cell area variation. |
| **Directional Radiant Intensity** ($I_{\text{sum}, g, t}$) | $\sum_{i \in \mathcal{V}} R_i A_i \cdot 10^{-5}$ | $\mu\text{W}\cdot\text{sr}^{-1}$ | **PRODUCTION (Pilot Approved)** | Quality = 0 strictly. Radiance-area integral in viewing direction; zero Lambertian assumption. |
| **Percentage of Illuminated Pixels** ($\text{PIP}_{g,t}$) | $\frac{\sum \mathbb{I}(R_i > 1.0)}{N_{\text{valid}}} \times 100\%$ | $\%$ | **PRODUCTION (Pilot Approved)** | Quality = 0 strictly. Noise threshold $T = 1.0\ \text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$. |
| **Valid Observation Coverage** ($\text{VOP}_{g,t}$) | $\frac{N_{\text{valid}}}{N_{\text{total}}} \times 100\%$ | $\%$ | **PRODUCTION (Pilot Approved)** | Fundamental quality metric. Categorized into Tiers 1–4. |
| **Gap-Filled Fraction** ($\text{GFP}_{g,t}$) | $\frac{N_{\text{gap\_filled}}}{N_{\text{total}}} \times 100\%$ | $\%$ | **PRODUCTION (Pilot Approved)** | Quality diagnostic. Measures proportion of governorate filled by NASA climatological models. |
| **Month-over-Month Change** ($\Delta\text{MoM}, \%\text{MoM}$) | $\overline{R}_t - \overline{R}_{t-1}$ | $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$, $\%$ | **PRODUCTION (Pilot Approved)** | Evaluated alongside coverage flags. Confounded by seasonal weather. |
| **Year-over-Year Change** ($\Delta\text{YoY}, \%\text{YoY}$) | $\overline{R}_t - \overline{R}_{t-12}$ | $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$, $\%$ | **PRODUCTION (Pilot Approved)** | **Primary multi-year metric**. Controls for annual vegetation, dust, and solar geometry. |
| **Climatological $Z$-Score** ($Z_{g,t}$) | $\frac{\overline{R}_t - \mu_m}{\sigma_m}$ | Dimensionless (Std Dev) | **PRODUCTION (Pilot Approved)** | Requires stable reference baseline (e.g. 2013–2019). Identifies structural anomalies. |
| **Total Hemispheric Radiant Flux** ($\Phi_{g,t}$) | $\pi \cdot 10^{-5} \sum R_i A_i$ | $\text{Watts}$ | **EXPERIMENTAL (Excluded from Prod)** | Assumes unproven Lambertian emission. Retained for scientific comparison only. |
| **Unweighted Pixel Sum** ($\sum R_i$) | $\sum R_i$ | Arbitrary / Invalid | **EXCLUDED PERMANENTLY** | Physically invalid. Disregards latitude area variation and pixel geometry. |

---

## 7. Open Questions and Unverified Assumptions

1. **Sub-Pixel Snow Leakage Rate**: The exact false-positive and false-negative error rate of the VIIRS snow mask along the Syrian-Lebanese mountain frontier remains to be measured in Phase 2 via comparison with MODIS/VIIRS daily snow products (`VNP10A1`).
2. **Aerosol Correction Performance during Extreme Haboobs**: Whether Black Marble's radiative transfer model adequately restores surface radiance during severe desert dust storms ($AOD > 2.0$) has not been validated against ground photometer data in Syria.

## GeoTIFF optional-band integrity review — 25 November 2026

A code-path review found that optional Snow-Covered and Land/Water layers could be skipped during writing while their band positions remained part of the downstream fixed interpretation. In particular, an absent Snow-Covered layer could leave band 3 unwritten, after which the zonal stage still read band 3 as Snow-Covered radiance.

The writer now always emits the documented five-band order: (1) Snow-Free radiance, (2) QA, (3) Snow-Covered radiance, (4) Snow-Free observation count, and (5) Land/Water Mask. Missing optional layers are initialized to NaN (the GeoTIFF NoData value), and dataset tags explicitly record whether each optional layer was present. The downstream stage returns the Land/Water array only when its availability tag is true. Required layers and all band shapes are validated before writing.

Regression tests cover absent optional layers, preservation of band positions when all layers exist, and rejection of mismatched optional-layer dimensions. These are code/unit tests; no production GeoTIFF was generated or rewritten. Actual output-file metadata and pixel validation remain pending until real output files exist. This correction does not establish scientific validity of the source product or indicators.

## GeoTIFF clip metadata propagation — 25 November 2026

A second defect was identified in the crop/write path: the in-memory mosaic carried optional-layer availability tags, but the clipped GeoTIFF was created with copied raster metadata only. Dataset-level tags were not propagated. The later reader therefore could not distinguish a present Land/Water Mask from an absent optional layer and treated it as unavailable.

The clip writer now copies dataset tags to the clipped output. Optional-band descriptions explicitly say UNAVAILABLE when the corresponding input layer is absent. The administrative crop explicitly uses pixel-center inclusion (all_touched=False), matching the governorate rasterization convention. A regression test exercises tag propagation through a separate output dataset. No production raster was created or rewritten; actual clipped-output transform and pixel validation remain pending.


## Administrative crop CRS and geometry guards

The monthly raster-processing path now validates both ADM0 and ADM1 polygon inputs before clipping or zonal calculations. Empty layers, missing CRS declarations, null/empty geometries, and invalid geometries fail closed with an explicit error. Valid boundary copies are reprojected to the declared raster CRS (EPSG:4326); source boundary files are not rewritten. Each paired HDF subdataset is checked for EPSG:4326 before tile concatenation, and the clipping rule is explicit (all_touched=False, pixel-center inclusion). This is a code-path safeguard and synthetic unit-test result only: the local HDF container files are not used to claim that a production clipped GeoTIFF has been validated. Actual monthly raster outputs remain unverified until an authorized processing run is performed.


## Governorate zonal result completeness

The monthly processing function no longer catches and prints per-governorate exceptions while continuing with a partial table. A governorate with no selected pixel centers or no computed indicators now stops the monthly run with an explicit error. Before returning, the function verifies one and only one result for every expected governorate code and rejects missing, duplicate, or unexpected rows. This prevents a partial governorate table from appearing successful. The guard is covered by synthetic tests; no production monthly processing was run and historical outputs were not regenerated.


## Geographic pixel-area and affine-grid validation ? 25 November 2026

The authalic-sphere cell-area calculation uses the latitude edges and longitude width of the clipped raster. The monthly path now checks the clipped raster's affine transform against its width, height, and reported bounds before calculating areas. It rejects rotated or sheared grids, non-north-up resolution, invalid dimensions, and inconsistent bounds rather than silently applying a north-up regular-grid formula to a different grid.

Synthetic tests verify the 15-arc-second grid resolution, positive finite area values, row-wise latitude variation, and agreement between the sum of cell areas and the spherical rectangle-area formula. They also verify fail-closed behavior for rotated transforms and inconsistent bounds. This validates the mathematical/code path only; no production raster was generated and no actual monthly clipped raster was inspected. The authalic-sphere area remains an approximation to ellipsoidal geodesic area, and governorate assignment remains pixel-center based rather than fractional-cell weighting.


## Zonal indicator input integrity and unavailable Num values ? 25 November 2026

The compute_zonal_indicators function now verifies that radiance, QA, area, polygon mask, and any supplied optional layers share the same array shape. Cell areas must be finite and strictly positive; malformed inputs fail closed before aggregation. When an optional observation-count array is absent, its values are represented as unavailable (NaN), not synthetic zeros. Observation-count summaries use only finite, non-negative values below the product fill code (65535). This prevents an absent optional layer from being presented as an observed zero count.

The targeted semantic tests cover unavailable Num values, array-shape mismatch, and NaN/zero/negative/infinite area rejection. The production pipeline separately requires the expected Num SDS through its layer-acquisition guard; these checks harden the indicator function and synthetic/alternate callers, and do not imply that production data were regenerated. No historical outputs or raw HDF5 files were modified.


## Harmonized percentage denominators and unavailable values ? 25 November 2026

A read-only arithmetic audit rechecked the percentage fields in the six release-candidate harmonized tables. For the governorate tables, 17 percentage families (valid-radiance coverage, PIP-lit share, QA class shares over the full footprint, QA class shares over valid-radiance pixels, and nine Land/Water class/combined shares) contributed 4,676 populated formula comparisons. National metrics, national QA, and national Land/Water tables were checked separately. All recomputed percentages agree within 0.00501 percentage points, which accommodates the source tables' mixed two- and four-decimal publication precision. This is a rounding-aware consistency check, not evidence of source-product accuracy.

The denominator remains metric-specific: full-footprint percentages use total_pixels; valid-radiance QA shares use valid_radiance_pixels; PIP-lit share uses valid_pixels. These populations must not be interchanged. The 378 governorate-month PIP percentage/count pairs outside the 28 populated rows and 15 national-month PIP pairs outside the two populated rows remain unavailable, not zero. In the national quality table, num_zero_count is retained as the observed count, while its percentage denominator and num_zero_pct are unavailable; no percentage is inferred from the count alone.

The six-table schema/semantic validator passed (6/6), including 418 population checks, 418 denominator checks, and 98 num_zero_pct formula checks. National-versus-governorate reconciliation passed 522/522 arithmetic checks over the 17 overlapping months. Duplicate-key checks found no duplicate month/governorate or national-month keys in the six tables. No source raster, HDF5 granule, or historical harmonized table was changed by this audit.

 
## National raw-raster audit import safety ? 25 November 2026

The national raw-raster recalculation audit previously performed boundary reads, rasterization, HDF5 scans, calculations, and fixed-path CSV/JSON writes during module import. The workflow is now contained in main() and runs only under the standard script entry-point guard. Before any boundary or raster access, it checks both declared output paths with ensure_outputs_absent; if either exists, execution stops without overwriting evidence. A regression test verifies import safety and preservation of an existing output. The audit itself was NOT executed; this was a code-safety refactor only.

Verification on 25 November 2026: 8 targeted safety tests passed; Ruff lint, Ruff format check, and Python compilation passed. The full test suite passed 126 tests with one external python-dateutil deprecation warning and no failures. Release status remains PARTIALLY_COMPLETE.

 
## All-month governorate raw-raster audit import safety ? 25 November 2026

The all-month governorate recalculation audit previously discovered HDF5 files, read boundaries, rasterized governorate masks, loaded monthly HDF5 layers, and wrote three fixed-path outputs at import time. These operations now run only inside main() under the script entry-point guard. All three output destinations are checked before source discovery or data access, and an existing file causes a fail-closed stop. A regression test verifies that import is side-effect free and an existing output is preserved.

The audit's declared comparison scope is radiance metrics, QA counts, and land-water classes. The unused Num SDS was removed from this audit's reads; this is not a Num validation workflow. The audit itself was NOT executed. Verification: 10 targeted safety tests passed; Ruff lint, format, and Python compilation passed. The release remains PARTIALLY_COMPLETE.

 
## Post-refactor full-suite verification ? 25 November 2026

After the national and all-month raw-raster audit import-safety refactors, the complete project test suite passed: 130 passed, 0 failed, 1 external python-dateutil deprecation warning (56.78 seconds). The audits were not run against source HDF5 data. This test result covers code and regression tests only; it does not upgrade scientific validation or release readiness.

 
## January 2024 QA1 spatial audit import safety and target consistency ? 25 November 2026

The January 2024 QA1 spatial concentration audit previously created its output directory, loaded boundaries and HDF5 layers, rasterized governorates, and wrote three fixed-path outputs during module import. The workflow now runs only through main(). All three destinations are checked before directory creation or source reads; an existing destination stops execution without overwriting it. Regression tests cover import safety and preservation of an existing output.

A reporting inconsistency was also corrected: the summary's hard-coded target-code list did not match the TARGETS set used by the actual spatial analysis. The summary now derives its target list from that same constant, preventing the report from naming a different set than the code processed. The audit itself was NOT executed. Verification: 12 targeted safety tests passed; Ruff lint, format, and Python compilation passed.

 
## Full-suite verification after January 2024 QA1 audit refactor ? 25 November 2026

The complete project suite passed after the January 2024 QA1 spatial audit import-safety and target-list consistency changes: 132 passed, 0 failed, with one external python-dateutil deprecation warning (55.11 seconds). The January QA1 and other raw-raster audits were not executed against source HDF5 files; this result verifies the code/test suite, not the underlying scientific outputs.

 
## Additional audit import-safety batch ? 25 November 2026

Four further audits were made import-safe: January 2024 QA/Snow/Land-Water intersections, monthly CSV/GPKG output structure, monthly semantic reconciliation, and raw radiance value-domain inspection. Their data scans and writes now run only through main(); output destinations are checked before source discovery and data reads. Tests verify import safety and refusal to overwrite an existing output. The numeric parser in monthly semantic reconciliation now catches only expected conversion errors. The raw radiance audit loads NumPy and h5py only after output preflight. No audit was executed against HDF5 or production data. Combined targeted regression tests: 20 passed, 0 failed; Python compilation passed. Scientific validation and release status are unchanged.

 
## QA/Num/land-water audit import-safety batch ? 25 November 2026

Three additional audits are now import-safe: January 2024 QA ? Num ? Land_Water_Mask governorate cross-tab, 29-month QA/land-water population audit, and 29-month QA/Num metadata distribution. Heavy geospatial/HDF5/NumPy imports and all source discovery, raster reads, calculations, and writes are deferred to main(). Each script preflights all declared output paths before source reads. Regression tests verify safe import and fail-closed preservation of existing output files. Combined targeted import-safety tests across this batch and prior refactors: 26 passed, 0 failed; Python compilation passed. These raw-data audits were not executed.

 
## Full-suite verification after expanded audit safety batch ? 25 November 2026

After adding import-safety coverage for the January QA/Num/Land-Water audit, 29-month QA/land-water population audit, and QA/Num metadata distribution audit, the complete project test suite passed: 146 passed, 0 failed, 1 external python-dateutil deprecation warning (54.90 seconds). These changes protect audit execution and existing evidence; the underlying HDF5 audit calculations were not executed or revalidated. Overall scientific/release status remains PARTIALLY_COMPLETE.


## 2026-11-25 ? Repository-wide legacy script cleanup

- Audited 232 Python scripts: 0 AST parse errors; compileall passed.
- Applied 287 safe Ruff fixes (F401, F541, E401) and formatted 168 files with Ruff. Ruff diagnostics reduced from 811 to 247.
- Remaining diagnostics: 181 F841 unused-local findings and 66 E741 ambiguous-name findings. These were not mass-edited because variables may encode legacy scientific checks and require line-by-line semantic review.
- Full test suite: 146 passed, 0 failed, 1 external deprecation warning. Pytest plugin autoload was disabled because the installed langsmith entrypoint currently fails to import requests_toolbelt.adapters.ssl; this is an environment dependency issue, not a project test failure.
- 32 scripts still lack a main guard. Data acquisition, production processing, source correction, and closure mutation scripts were not blindly executed. Release status remains PARTIALLY_COMPLETE.


## 2026-11-25 ? Repository-wide lint remediation follow-up

- Repository-wide Ruff check now passes with zero diagnostics. Starting count 811; all 181 F841 and 66 E741 findings were addressed, alongside 287 earlier safe F401/F541/E401 fixes and formatting.
- Ambiguous one-letter identifiers were renamed consistently within affected files; four single-letter output-directory constants were renamed to OUTPUT_DIR.
- Re-ran python -m compileall -q scripts tests: PASS. Re-ran full pytest with external plugin autoload disabled: 146 passed, 0 failed, 1 third-party dateutil deprecation warning.
- 32 scripts remain without a main guard. They were not bulk-wrapped because some rely on module-level values and perform evidence writes. Import-safety remediation remains open for those files.
- No raw HDF5 acquisition, production reprocessing, or source-correction workflow was executed.

 
## Import-safety closure update ? 2026-11-25

Two additional legacy scripts were refactored so importing them does not read project data:
- scripts/inspect_boundaries.py now performs boundary inspection only through main().
- scripts/reconcile_snow_covered_summaries.py now performs reconciliation only through main(), and checks that its fixed output path is absent before reading source evidence.

Dedicated import-safety tests were added for both scripts. The full suite now reports 148 passed, 0 failed, with one third-party python-dateutil deprecation warning. Repository-wide ruff check scripts tests and python -m compileall -q scripts tests pass. The refreshed inventory is bulk_script_inventory_20261125_v2.json. Remaining scripts without a main guard are not mass-wrapped: source correction, acquisition, production, and evidence-writing behavior require individual review. Existing evidence outputs were preserved; no acquisition or production processing was run. Release remains PARTIALLY_COMPLETE.

 
## VIIRS parity audit import-safety update ? 2026-11-25

The VIIRS spatial-pilot parity audit was also moved behind a main() entry point. Importing the module no longer scans month directories; its fixed CSV output is checked for collisions before any source scan. A dedicated import-safety test passes. Full suite: 149 passed, 0 failed, 1 third-party deprecation warning. Repository-wide Ruff and compileall remain clean. The latest script inventory is bulk_script_inventory_20261125_v3.json (232 scripts; remaining unguarded scripts are individually reviewed before refactoring). No existing audit output was overwritten and no acquisition or production processing was run. Release remains PARTIALLY_COMPLETE.
