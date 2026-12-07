# Syrian Nighttime Lights Monitoring — Release Candidate Documentation

**Release state:** Audit / validation candidate, not a scientifically approved operational service  
**Local archive verified:** January 2023–May 2025  
**Product:** NASA VIIRS Black Marble VNP46A3 Collection 2.0, Suomi-NPP  
**Spatial scope:** Syria, 14 ADM1 governorates (UN OCHA COD-AB Syria Version02)

## Purpose
This project organizes monthly satellite-observed nighttime radiance into national and governorate-level geospatial outputs. VIIRS radiance is a remote-sensing proxy of nighttime light reaching the sensor. It is not direct evidence of GDP, electricity consumption, population return, reconstruction, infrastructure condition or damage.

## Verified local data coverage
The audited local raw archive contains 58 complete HDF5 granules: 29 monthly pairs covering January 2023 through May 2025, with tiles h21v05 and h22v05 for every month. A partial staging file is not counted as a completed granule. This is the locally acquired range; it must not be described as a 2012–present archive.

The product mission/product history may begin earlier than the local archive. Product availability and local acquisition coverage are different concepts.

## Processing and outputs
- Raw source files are preserved under data/raw/rasters/.
- Monthly governorate outputs are stored under data/processed/spatial_pilot/; a later viirs output tree contains overlapping months July 2024–May 2025.
- Monthly GeoPackages contain 14 governorate features in EPSG:4326.
- CSV output schemas evolved across processing generations. Do not append monthly files blindly; use a schema-version mapping and retain unavailable metrics as null.
- National quality and Land/Water tables are present for June 2024–May 2025; earlier national table availability is incomplete.
- The 29 core monthly governorate tables were independently recalculated from raw HDF5. Their primary radiance metrics use all valid radiance (exact Fill/non-finite excluded), with QA reported separately. The separate process_pilot_pipeline.py generates experimental PILOT_CANDIDATE indicators using QA=0 and known-land masks; those candidate indicators are a different product and must not be confused with the core monthly mean_radiance series.

## Scientific and quality guardrails
- QA values are separate from Num; do not infer QA from Num. Collection 2.0 defines QA=1 as Poor quality, so the 3,705 Snow-Free QA=1/Num>3 cases are descriptive cross-tab values, not conflicts. GDAL/Rasterio and h5py reproduce the same values across all 58 granules.
- Num represents observations used in the temporal radiance composite, not a count of cloud-free days.
- Radiance Fill -999.9 and non-finite values are excluded; valid zero radiance is retained.
- AllAngle_Composite_Snow_Free is the primary radiance layer; Snow-Covered is maintained as a separate audit layer.
- Land_Water_Mask Class 5 carries the source attribute label `Coastal` in the VNP46A3 guide. Its extended physical meaning remains unconfirmed. Class 5 is reported separately; the label alone does not establish a universal land/water masking rule.
- PIP threshold >1.0 nW cm-2 sr-1 is an analytical threshold, not a validated physical boundary.
- Geographic tracking pixels are not facility or flare identifications without independent evidence.

## Current validation status
- 29/29 raw monthly tile pairs present.
- 29/29 monthly GeoPackages pass SQLite integrity checks and contain 14 features.
- 128 CSV files parsed; no blank cells or parse errors were found in that audited set.
- 522 national/governorate arithmetic reconciliation checks passed across 17 months and 41 table-month pairs.
- 9,548/9,548 governorate-level raw HDF5-to-output comparisons passed across all 29 months.
- 754/754 national raw HDF5-to-output comparisons passed across 17 months with national tables.
- 77/77 semantic parity checks passed between spatial_pilot and viirs outputs for July 2024–May 2025.
- Historical validation checkpoint only: 155 passed, 0 failed; the subsequent disk-space-limited rerun was inconclusive at that time. This checkpoint is superseded by the authoritative 4 December 2026 full-suite result in the root README and `PROJECT_ROADMAP.md` (510 passed, 0 failed, 0 errors).
- Snow-Free/Snow-Covered, QA/Num and DNB_Platform audit covers 29 months and 31,038,816 pixel-month observations; QA1/Num>3 is a descriptive cross-tab, not an unresolved product discrepancy.
- NASA LDOPE event-window audit screens 12 local months and finds all 24 expected VNP46A3 granules. The InputPointer audit parsed 1,368 listed daily references; 1,460 is only a theoretical full-calendar comparator, not a validated completeness requirement. For issue 876, 92/92 VNP46A1 and 104/104 VNP46A2 referenced daily inputs post-date the NASA notice and all 196/196 local IDs/timestamps reconcile to CMR. CMR exposes no LUT identifier, so corrected-LUT lineage and Syria spatial impact remain unverified.
- MOD10CM C6.1 monthly snow series acquired for 29/29 months and aggregated to 406 governorate-month rows across 7,428 Syria grid cells. MOD10CM/VNP46A3 cross-product results are mixed (pooled Spearman 0.278; median within-month rho -0.051); this is not independent ground validation and no snow correction is applied.
- MOD10A1 daily snow pilot on 2024-02-13 is cloud-limited (96.1% cloud-coded), so it is not used as the primary snow estimate.
- MAIAC MCD19A2 aerosol screening covers one date and two tiles only; the six strict dust-model records are algorithm labels, not ground truth. MERRA-2 monthly aerosol download is blocked by an explicit GES DISC EULA acceptance gate; no terms were accepted.
- Structural schema harmonization passed for six table families. Known source-generation population/denominator breaks (including Num-zero) are explicitly registered and validated; similarly named fields are not automatically comparable across periods.
- These checks validate engineering structure and numerical reconciliation within the stated masks; they do not establish independent environmental or physical validation.

## Not yet established
No complete 2012–present archive, independent facility attribution, full snow/aerosol validation, cross-platform calibration, ministry approval, or causal interpretation is established by this release candidate.

## Audit records
See data/readiness/project_closure_2026_11/ for month availability, structural checks, arithmetic reconciliation, methodology findings and limitations.

## Release decision
**PARTIALLY COMPLETE ? bounded January 2023?May 2025 archive and engineering/reconciliation checks are verified within scope; independent scientific validation and corrected calibration-LUT provenance remain open.**

- A schema-harmonized release candidate is available under data/processed/release_candidate_2026_11/ with six additive tables and schema_registry.json. It preserves source lineage and leaves unavailable historical fields null.

- Corrected copies of 35 historical monthly Markdown validation reports are stored under data/readiness/project_closure_2026_11/corrected_monthly_reports/. Originals remain untouched; numeric values were not changed.
- The closure artifact SHA-256 inventory is data/readiness/project_closure_2026_11/closure_artifacts_manifest.json.

- A consistent 29-month national summary derived directly from raw HDF5 is available at data/processed/release_candidate_2026_11/national_raw_summary_29_months.csv, with raw-source SHA-256 lineage. It is a new derived release-candidate product, not a historical production backfill.
- National and governorate month-over-month/year-over-year descriptive comparisons are in national_temporal_diagnostics_29_months.csv and governorate_temporal_diagnostics_406_rows.csv.


## Current sensor-delivery horizon (updated 2026-11-25)
NOAA final Update #4 confirms Suomi-NPP science-product delivery ceased on 2026-11-02 at 15:40 UTC. NOAA-21 is the primary and NOAA-20 the secondary successor platform. The existing historical SNPP archive remains a bounded 2023-01..2025-05 dataset; any successor-platform series requires separate product-level validation and calibration. See `DATA_QUALITY.md` and `known_calibration_event_2024_vnp46a3_audit.json`.


## National time-series coverage: do not conflate table families

The national data products do not share one common time span. The raw-HDF5-derived national summary and its temporal diagnostics cover **29 months (2023-01 to 2025-05)**. This is a separately reconstructed release-candidate series, not a backfill of historical production CSVs. The schema-harmonized national production tables have narrower source availability: `national_metrics_harmonized.csv` has **17 months (2024-01 to 2025-05)**, while `national_quality_harmonized.csv` and `national_land_water_harmonized.csv` each have **12 months (2024-06 to 2025-05)**. Blank historical fields remain unavailable; the derived raw summary must be labelled as such in any chart, dashboard, or export.

A new consistency audit recalculated 2,464 arithmetic and temporal-change checks across the 29-month national raw-derived series and matched 406 governorate temporal rows to their harmonized source metrics. All **2,464/2,464** checks passed. This validates internal arithmetic and change formulas only; it does not validate calibration, environmental accuracy, or causality.


## PIP threshold sensitivity and radiance-tail influence (25 November 2026)

A read-only audit recalculated the radiance distribution from all **29 locally available monthly VNP46A3 pairs**, using the existing 14 governorate masks and their union for the national footprint. It produced 435 monthly-region rows (14 governorates plus Syria). It excluded exact float32 Fill `-999.9` and non-finite values, retained valid zeros, and calculated pooled-pixel quantiles using NumPy's linear method.

The existing nine-threshold PIP sensitivity tables were checked for denominator stability, count bounds, monotonicity, percentage formulas, national-versus-governorate aggregation, and agreement with the available production PIP values. **5,827/5,827 checks passed**. The strict `radiance > 1.0` counts agree with the 29-month raw-derived national PIP series; for governorates, 28 available production rows (April-May 2025) agree exactly in count, with percentage rounding consistent with the production table's four decimal places. Earlier governorate production PIP fields are blank and were not treated as verified historical values.

The tail-influence analysis shows strong concentration: nationally, the top 1% of valid pixels account for a median **60.43%** of summed radiance across the 29 months (range **29.26%-79.77%**); the top 0.1% account for a median **37.59%** (range **18.52%-52.16%**). Capping values at each month's national P99 reduces the arithmetic mean by a median **48.37%** (range **23.27%-65.84%**). These are sensitivity diagnostics, not evidence that high values are erroneous. Concentrated lighting may be genuine; no pixels were removed or altered, and no urban, industrial, conflict, economic, or infrastructure attribution is made. No threshold is endorsed as a validated definition of a lit pixel.


## Quality-strata temporal stability (25 November 2026)

A new reproducible sensitivity audit consumes the existing raw-HDF5-derived `snow_qa_num_platform_29_months.csv` summary. It checks the QA0/QA1/QA2 valid-radiance counts against valid radiance for both Snow_Free and Snow_Covered layers and checks DNB_Platform categories against the footprint. **3,654/3,654 structural checks passed** across 406 governorate-month records (14 governorates ? 29 months).

Nationally, Snow_Free QA0 accounts for **99.603%-99.995%** of valid-radiance pixels (median **99.967%**). The Snow_Free QA0-only arithmetic mean differs from the all-valid mean by **-1.220% to +0.008%** nationally (median **-0.015%**). This supports the conclusion that, at the pooled national level for these months, QA1/QA2 inclusion has little influence on the arithmetic mean. It does not prove QA0-only values are unbiased or remove other atmospheric, temporal, or calibration limitations. Governorate-month sensitivity is wider: the maximum absolute QA0-only versus all-valid mean difference is **3.797%** (Al-Hasakeh, January 2024), and the maximum QA1 share in an individual governorate-month is **8.653%**. Therefore national stability must not be generalized to every governorate-month.

Snow_Covered QA0 is sparse: it represents **0%-2.443%** of valid-radiance pixels nationally, and is below 1% in **26 of 29 months**. Its QA0-only mean is not a representative alternative estimate of snow-free radiance and is not a snow-area measurement. The two composite layers have different observation subsets and should not be treated as a direct snow correction.

All 31,038,816 footprint pixels in this archive are assigned DNB_Platform class 0 (Suomi-NPP); no NOAA-20/21 attribution classes occur. This is a platform attribution result, not evidence of radiometric cross-calibration. QA=1 and QA=2 remain distinct product quality classes; Num is an independent observation-count layer.

Dust/aerosol attribution remains blocked: the VNP46A3 files do not provide per-pixel aerosol optical depth or dust concentration, and the MERRA-2 pilot download returned an EULA acceptance error. No terms were accepted and no download attempted beyond that block. Do not interpret the QA stratification as dust validation.


## Core dependency scope audit (4 December 2026)

The targeted current closure-analysis path imports five direct third-party distributions: GeoPandas, h5py, NumPy, Rasterio, and pytest. All five are importable in the observed workstation. The environment-wide `pip check` reports 11 conflicts involving packages outside this selected core import set, plus three distinct invalid-distribution warnings (`~aker`, `~illow`, `~jango`). These findings are not a full resolver result and do not establish compatibility of every historical acquisition or exploratory script. No package was changed, no clean environment was created, and no lockfile was inferred. Evidence: `data/readiness/project_closure_2026_11/core_dependency_scope_audit_2026_12_04.md`.

## Local reproducibility inventory (4 December 2026)

The observed workstation uses CPython 3.13.2 on 64-bit Windows 11. A static AST scan parsed 370/370 Python files under `scripts/` and `tests/` with zero parse errors. Twelve detected third-party import roots were present, and a separate import smoke test successfully imported all twelve. The shared Python environment contains 631 installed distributions; `pip check` reports 11 dependency conflicts across the whole environment. These conflicts are not attributed to this project without an isolated environment.

No canonical `requirements.txt`, `pyproject.toml`, Conda environment/lock, Pipfile lock, Poetry lock, or `uv.lock` is present, and the project folder has no Git metadata. The observed package versions are not a lockfile. No clean virtual environment was created, no packages were installed/changed, and no end-to-end clean-room pipeline rerun is claimed. No credentials, external network, raw HDF5, historical production output, or acquisition pipeline were used. See `data/readiness/project_closure_2026_11/local_environment_reproducibility_inventory_2026_12_04.md` and its JSON companion.

## Temporal indicator population and denominator contract (4 December 2026)

The 29-month national temporal diagnostics are calculated on **all valid radiance pixels**, without QA0-only filtering and without restricting the population to LWM land classes. The 406-row governorate temporal diagnostics copy the unstratified `mean_radiance` and `p95_radiance` metrics from the harmonized governorate metric tables. These primary time series must not be relabelled as QA0-only or land-only.

QA0-only means are separate sensitivity estimates whose denominator is valid-radiance pixels with QA=0; the all-valid means use all valid-radiance pixels. The joint QA ? LWM sensitivity table keeps `land` (classes 0/1), `water` (2/3), `coastal` (5), `unknown`, and `all` separate. Class 5 is not silently assigned to land or water. National `pip_lit_gt1_pct` is `pip_lit_gt1_count / valid_pixels * 100`; zero-radiance share uses valid pixels, while valid coverage uses footprint pixels. PIP >1 is an analytical radiance threshold, not a settlement, urbanization, or electrification classification.

The source temporal CSVs do not embed all these population/denominator labels. Consumers should retain the accompanying `temporal_indicator_semantics_audit_2026_12_04.json` sidecar and its Markdown report. The 9/9 checks reconcile the temporal series to raw/harmonized sources and confirm the QA/LWM strata remain separate. Existing temporal CSVs, raw HDF5, and production outputs were not rewritten.

## Temporal co-movement with product QA (25 November 2026)

A further audit aligned the 29-month national temporal diagnostics with the 29-month national QA strata and aligned 406 governorate-month metric rows with their QA strata. It computes month-to-month radiance changes and compares them with **percentage-point** changes in QA1/QA2 shares and valid coverage; it does not use relative percentage changes for the QA shares.

Nationally, the Spearman rank correlation between monthly mean-radiance percentage change and QA1-share percentage-point change is **0.256** (28 paired changes); for P95 radiance it is **0.388**. At governorate-month level, the pooled correlation is **0.420** (392 paired changes). This pooled panel includes repeated observations within governorates and shared monthly conditions, so it is descriptive and not an independent-sample or causal estimate. Excluding January 2024 leaves the pooled correlation at **0.414**; excluding Hama, Lattakia, and Tartous across all months reduces it to **0.264**.

A clear localized QA1 concentration appears in January 2024: QA1 represents **8.653%** of valid-radiance pixels in Tartous and **7.489%** in Lattakia, with **1.087%** in Hama. In Tartous, QA0-only mean radiance differs from the all-valid mean by **-1.228%** that month; in Lattakia the difference is **-0.740%**, and in Hama **-0.790%**. These differences are limited compared with the QA1 share, but they warrant explicit annotation rather than treating all governorates as having identical QA composition. The source audit confirms the counts are internally partitioned; no evidence here establishes why the QA distribution shifted.

The largest governorate-month mean-radiance percentage change is **+213.378%** in Tartous in August 2024, while valid coverage remains 100.000% and QA1 share changes by only **+0.047 percentage points**. This is a large relative change from a low prior monthly mean (0.1921 to 0.6020), not evidence of a QA-induced jump. It remains a descriptive radiance change requiring independent interpretation.

Governorate PIP change comparisons have only **14** non-null paired observations in the harmonized production metrics, because governorate PIP production values are available only for April-May 2025; no broad historical governorate PIP/QA relationship is claimed. National PIP has 29-month coverage. QA categories are product-derived and are not independent atmospheric observations. Dust/AOD remains untested because no validated series has been acquired.


## Final closure verification ? 25 November 2026

Historical checkpoint only (25 November 2026): **155 passed, 0 failed**; the later disk-space-limited rerun was inconclusive at that time. This checkpoint is superseded by the authoritative 4 December 2026 full-suite result (**507 passed, 0 failed, 0 errors**) and the current manifest pointer in `closure_status.json`.

The harmonized-table percentage/missingness audit passed 4,676 governorate formula comparisons within 0.00501 percentage points; the six-table schema/semantic validator passed 6/6 and national/governorate arithmetic reconciliation passed 522/522. Historical population/denominator breaks remain explicitly documented. These are engineering and arithmetic checks, not scientific validation.

Release status remains **PARTIALLY_COMPLETE**. Corrected-LUT provenance, independent residual-snow and aerosol/dust validation, cross-platform calibration, and physical-source attribution remain unresolved. No ministry readiness or endorsement is implied.


## April 2025 consumer-report corrections

For interpretation of the April 2025 Phase4DO report, use the corrected reporting copies in `data/readiness/2025_04/phase_4do_7_corrected_reports/` together with the subsequent Class 5 clarification in `data/readiness/project_closure_2026_11/continuation_addendum_2026_11_25.md`. The corrections use QA class Q0 = **Good**, withdraw unsupported industrial/refinery/flare attribution for tracking pixels, and qualify `PROCESSED_AND_VALIDATED` as a historical processing status only. Original production reports and production datasets remain unchanged. The Phase4DO.6 audit covered 11 paired deliverables and selected tabular consumers only; it did not validate external copies or exports.
