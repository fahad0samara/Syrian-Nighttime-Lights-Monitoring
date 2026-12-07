# Methodology — Release Candidate (2026-11)

## 1. Product and spatial scope
The local project archive uses NASA VIIRS Black Marble monthly VNP46A3 Collection 2.0 from Suomi-NPP. Tiles h21v05 and h22v05 cover the Syria processing footprint. Local raw coverage verified in this audit is January 2023–May 2025 (29 monthly pairs). Boundaries are UN OCHA COD-AB Syria Version02, ADM1, 14 governorates.

The product's nominal grid is 15 arc-seconds in geographic coordinates. Ground dimensions vary with latitude; pixel area calculations must account for latitude if area-weighted statistics are used.

## 2. Radiance layer and Fill handling
Primary layer: AllAngle_Composite_Snow_Free. Snow-Covered is a separate diagnostic/audit layer and must not be silently substituted for the primary layer.

The audited April workflow excludes exact float32 representation of radiance Fill -999.9 and non-finite values. Valid zero radiance is retained. No undocumented clipping of high radiance values is permitted.

## 3. QA and Num are independent
Use the QA codes as categorical product quality labels:
- 0: Good
- 1: Poor
- 2: Gap-Filled
- 255: Fill

Collection 2.0 defines QA=0 as Good quality, QA=1 as Poor quality, QA=2 as Gap Filled and QA=255 as Fill. Num is a separate observation-count field; do not infer QA from Num or Num from QA. The April 2025 and 29-month cross-tab audits include QA=1 records with Num>3; these are descriptive combinations, not conflicts.

Num is the number of observations used in the temporal radiance composite. It is not a count of cloud-free days or a direct cloud-free-overpass measure. Monthly VNP46A3 does not contain the daily VNP46A2 Mandatory_Quality or QF_Cloud_Mask layers.

### Historical Num-zero population change
The source field `num_zero_count` is not semantically stable across the full governorate quality time series, even where the CSV header and `source_schema_id` are unchanged. January-May 2023 counts Num==0 across all included footprint pixels (including pixels with invalid radiance); June 2023-May 2025 counts Num==0 only among valid-radiance pixels. The `num_zero_pct` denominator also changes: `total_pixels` in January-May 2023, then `valid_radiance_pixels` in June-July 2023; the percentage is not emitted from August 2023 onward. Harmonized outputs now expose `num_zero_population` and `num_zero_pct_denominator` to make this break explicit. Do not compare raw counts or percentages across the May/June 2023 boundary without recomputing both periods using one common population. Source evidence: `scripts/spatial_pilot_2023_01.py`, `scripts/spatial_pilot_2023_06.py`, `scripts/spatial_pilot_2023_07.py`, and `scripts/spatial_pilot_2023_08.py`.

## 4. Metric population must be explicit
Every metric must document:
1. Radiance validity rule.
2. QA inclusion rule (QA=0 only, all QA classes with valid radiance, or another explicitly justified mask).
3. Land_Water_Mask population (known land classes 0/1, coastal class 5, water 2/3, or all surfaces).
4. Denominator and area weighting.
5. Source script/version and output month.

The core monthly processing scripts from January 2023 through May 2025 calculate primary radiance statistics on all valid radiance cells; the independent 29-month raw HDF5 recalculation matched those outputs. The separate process_pilot_pipeline.py computes experimental PILOT_CANDIDATE indicators with QA=0 and, where a surface mask exists, known-land classes 0/1. These are different indicator tracks. Do not treat the candidate track as a continuation of the core monthly metrics without a separate definition and validation.

## 5. Land/Water Mask
Observed classes in project outputs:
- 0 Land & Desert
- 1 Land no Desert
- 2 Inland Water
- 3 Sea Water
- 5 Coastal
- 255 Fill

The official VNP46A3 Collection 2.0 User Guide defines class 5 as Coastal. The pipeline retains it as a separate known surface class, not land (0/1), water (2/3), or unknown. The guide does not prescribe a land-only or water-only denominator; do not silently reassign it. The 29-month class-5 population reconciles to the national raw summary with zero errors.

## 6. Known indicators and limitations
- Mean, median and quantiles describe the population selected by the corresponding code mask; column names alone do not establish that population.
- PIP uses radiance >1.0 nW cm-2 sr-1 in the April/May 2025 core output generation. This is an arbitrary analytical threshold. A 29-month sensitivity analysis now reports nine thresholds (0.1–10.0) by month and governorate; the 1.0-threshold national counts match the raw-derived national summary exactly. The sensitivity analysis does not select a scientifically preferred threshold.
- Area-weighted calculations require a documented area model and denominator.
- MoM, YoY and climatological anomalies require consistent metric definitions and adequate temporal baselines. They are not assumed validated merely because columns exist in code or documentation.
- Directional radiance-area integrals require independent dimensional and physical interpretation before reporting as a physical flux.
- No Lambertian assumption is made for total hemispheric flux.

## 7. Spatial assignment
The 2023 pipeline documentation describes centroid-based binary pixel assignment to governorate polygons, not fractional polygon intersection. Any later workflow using fractional intersection must be documented as a distinct methodology version.

## 8. Scientific interpretation
Nighttime radiance is a spatial proxy. Changes may reflect lighting, sensor/product processing, atmospheric conditions, snow, viewing geometry and other factors. It is not direct proof of economic activity, electricity consumption, demographic return, reconstruction or damage. Facility and flare attribution requires independent evidence.


## 9. QA × Land/Water population audit (29 months)
A raw-HDF5 audit now quantifies the effect of alternative pixel populations for January 2023–May 2025. It uses the same 14-governorate pixel-center footprint and independently cross-tabulates radiance validity, QA and Land_Water_Mask. The audit output is `data/readiness/project_closure_2026_11/qa_landwater_population_29_months.csv`.

Three distinct PIP populations are reported at thresholds 0.5, 1.0, 1.5 and 2.0 nW cm-2 sr-1:
- All valid radiance: finite radiance >= 0; QA classes are not filtered.
- QA0 all surfaces: finite valid radiance and QA=0; no surface class exclusion.
- QA0 known land: finite valid radiance, QA=0 and Land_Water_Mask class 0 or 1.

They are separate series and must not be spliced together. The threshold remains an analytical parameter, not a validated settlement boundary. Class 5 is reported separately and is not assigned to either land or water.


## 10. Snow-period, QA/Num and platform audit
The 29-month raw-HDF5 audit now reads the Snow-Free and Snow-Covered all-angle radiance, QA and Num layers, plus DNB_Platform. It uses the same 14-governorate pixel-center masks and records 406 governorate-month rows.

The Collection 2.0 User Guide defines monthly QA as: 0 = Good quality; 1 = Poor quality; 2 = Gap filled; 255 = Fill. Num is a separate observation-count layer (valid 0–65534; fill 65535); the guide does not define a threshold mapping from QA to Num. The audit found 3,705 Snow-Free QA=1/Num>3 combinations (22.61% of QA1 valid-radiance pixels) across all 29 months. This is a descriptive cross-tab, not a semantic disagreement. No Snow-Free QA=0 pixel had Num<=3, but that is not a QA rule.

Snow-Covered and Snow-Free are separate temporal composite populations. In the Syria footprint, 95.55% of Snow-Covered pixels are QA=2 gap-filled, while only 0.292% are QA=0. Therefore the full Snow-Covered layer must not be treated as a direct measured snow-cover signal or used as ground truth for residual snow in the Snow-Free layer. Quality-stratified results are in `snow_qa_num_platform_29_months_summary.json`.

DNB_Platform codes follow the Collection 2 User Guide: 0 Suomi-NPP, 1 NOAA-20, 2 NOAA-21, 3 NOAA-20+NOAA-21 combined, 255 Fill. All 58 local granules are VNP46A3 / SUOMI-NPP / Collection 002; all 31,038,816 footprint pixels are platform class 0. The archive contains no VJ146A3, VNP46A1/A2 or VJ146A1/A2 granules, so no independent NOAA-20 cross-platform comparison or daily aerosol/snow-flag validation is currently possible.

NASA's algorithm uses aerosol optical depth as an ancillary atmospheric input, but VNP46A3's monthly output layers do not expose a pixel-level AOD or dust-concentration field. Dust attribution therefore remains blocked pending independent, date-aligned aerosol data. A QA=1 flag is not a dust flag.

Reference: NASA, *Black Marble User Guide (Collection 2.0)*, October 2024: https://landweb.modaps.eosdis.nasa.gov/data/userguide/BlackMarbleUserGuide_Collection2.0_20241203.pdf


## 11. Independent QA/Num reader and spatial cross-tab diagnostic
The 3,705 Snow-Free QA=1 / Num>3 combinations were independently re-read across all 58 granules using both h5py and GDAL through Rasterio. QA and Num arrays were byte-for-byte identical between readers in all 58 granules; dimensions matched at 2400×2400; both readers reproduced the same 3,705 Syria-footprint cross-tab values. They occur in all 29 months and both tiles (2,074 in h21v05; 1,631 in h22v05), and all cross-tab pixels have valid radiance. This confirms reader agreement; it does not indicate a product conflict.

Run `python scripts/audit_qa_num_cross_tab_spatial.py` to reproduce. Outputs: `qa_num_cross_tab_by_month_tile.csv` and `qa_num_cross_tab_summary.json` under `data/readiness/project_closure_2026_11/`. This is read-only against raw HDF5 and historical production outputs.


## Aerosol and dust screening — MAIAC pilot only

The 2024-08-13 MAIAC MCD19A2 Collection 6.1 pilot uses the 1km MODIS sinusoidal grid. The two Syria-intersecting tiles (h20v05 and h21v05) are georeferenced from each granule's `StructMetadata.0`; governorate polygons are transformed to the product sinusoidal CRS and rasterized by pixel center. Each granule contains multiple Terra/Aqua orbit slices, which are counted as pixel-orbit records rather than collapsed into unique daily pixels.

The pilot's strict AOD population requires a non-fill AOD_QA value, AOD_QA bits 8–11 equal to 0000, cloud mask 001, surface class 00 (land), adjacency mask 000 (normal), glint bit 12 equal to 0, and valid non-fill AOD_047 and AOD_055. AOD scale factor is 0.001. The final v3 audit explicitly filters glint; the preliminary v2 run is retained but superseded. Aerosol model bits 13–14 are tallied separately; the dust model class is a retrieval-model label, not independent truth.

The published Collection 6.1 User Guide's AOD valid range [-100, 8000] is used for the pilot's primary screen. The downloaded granules carry SDS valid_range [-100, 6000]; both policies are reported. The difference does not change strict counts for the tested Syria/date sample. The two granules also carry `ScienceQualityFlag=Not Investigated`, so this sample is a source/QA feasibility check only.

No aerosol adjustment, radiance correction, temporal imputation or production metric was made. A full validation would need a longer period and an independent dust-specific comparison; MERRA-2 is currently blocked by an explicit GES DISC EULA acceptance gate.


## Independent snow cross-product screen

MOD10CM Collection 6.1 monthly mean snow-cover percentage is processed for 2023-01 through 2025-05 at 0.05° (~5 km). The global CMG grid is aligned to its geographic bounds; each Syria ADM1 polygon is rasterized by pixel center. Cell-area weighting is approximated by cos(latitude). Snow_Cover_Monthly_CMG values 0–100 are used as monthly mean snow-cover percentage; special codes for night, cloud, no decision, water and fill are excluded. Snow_Spatial_QA=0 is primary and QA=1 is a sensitivity population.

The 29-month MOD10CM governorate series is compared to VNP46A3 Snow_Covered QA0 valid-radiance counts normalized by governorate footprint. QA2 gap-filled records are not treated as direct observations; QA1 is excluded from the primary comparison because Collection 2.0 defines it as Poor quality. QA1/Num>3 combinations are descriptive cross-tab values, not conflicts; Num is a separate observation-count field. This is a descriptive cross-product consistency screen only: the 5-km MODIS monthly product and 500-m VIIRS monthly radiance composite have different sensors, algorithms, spatial resolutions and observation sampling. The mixed correlations do not justify a snow mask or radiance correction.

A one-day MOD10A1 daily sample on 2024-02-13 was rejected as a primary snow measure because 96.1% of Syria footprint pixels were cloud-coded. It remains a cloud/QA diagnostic only.


### National and governorate aggregation consistency

For months where both levels are available, national count fields are checked against the sum of the 14 governorate counts. National radiance mean is checked as a pooled mean derived from the sum of governorate radiance sums divided by the sum of valid pixels; it is not checked as an unweighted average of governorate means. National Num mean is checked against the national Num sum and valid population. Published percentages are recalculated from their count and stated denominator, rather than averaged from governorate percentages. Quantiles (median and percentiles) are distribution statistics and are not additive; they require national pixel-level data for an independent recalculation. The November 2026 reconciliation passed 522 arithmetic checks over 17 months (Jan 2024?May 2025). This does not certify scientific validity or calibration.


### FillValue and mask handling

For float radiance layers, preserve the exact Collection 2.0 float32 FillValue sentinel (-999.9) through preprocessing. Do not replace it with NaN before zonal classification, because the classifier records official FillValue separately from NaN, positive/negative infinity, and other negative anomalies. Valid radiance is finite and non-negative; QA and Num are independent fields; the Land/Water mask is a separate surface-classification dimension. The monthly output audit found exact per-governorate alignment of QA=255 and LWM=255 counts with radiance fill counts in all 29 available months. Num FillValue remains a separate count and is not used as a QA category.

Percentages are recalculated from their stored numerator and declared denominator, with tolerance reflecting the source row's output precision. The historic num_zero_pct denominator changes after May 2023 are explicitly recorded in the harmonized registry and validation rules.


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


## Temporal co-movement with product QA (25 November 2026)

A further audit aligned the 29-month national temporal diagnostics with the 29-month national QA strata and aligned 406 governorate-month metric rows with their QA strata. It computes month-to-month radiance changes and compares them with **percentage-point** changes in QA1/QA2 shares and valid coverage; it does not use relative percentage changes for the QA shares.

Nationally, the Spearman rank correlation between monthly mean-radiance percentage change and QA1-share percentage-point change is **0.256** (28 paired changes); for P95 radiance it is **0.388**. At governorate-month level, the pooled correlation is **0.420** (392 paired changes). This pooled panel includes repeated observations within governorates and shared monthly conditions, so it is descriptive and not an independent-sample or causal estimate. Excluding January 2024 leaves the pooled correlation at **0.414**; excluding Hama, Lattakia, and Tartous across all months reduces it to **0.264**.

A clear localized QA1 concentration appears in January 2024: QA1 represents **8.653%** of valid-radiance pixels in Tartous and **7.489%** in Lattakia, with **1.087%** in Hama. In Tartous, QA0-only mean radiance differs from the all-valid mean by **-1.228%** that month; in Lattakia the difference is **-0.740%**, and in Hama **-0.790%**. These differences are limited compared with the QA1 share, but they warrant explicit annotation rather than treating all governorates as having identical QA composition. The source audit confirms the counts are internally partitioned; no evidence here establishes why the QA distribution shifted.

The largest governorate-month mean-radiance percentage change is **+213.378%** in Tartous in August 2024, while valid coverage remains 100.000% and QA1 share changes by only **+0.047 percentage points**. This is a large relative change from a low prior monthly mean (0.1921 to 0.6020), not evidence of a QA-induced jump. It remains a descriptive radiance change requiring independent interpretation.

Governorate PIP change comparisons have only **14** non-null paired observations in the harmonized production metrics, because governorate PIP production values are available only for April-May 2025; no broad historical governorate PIP/QA relationship is claimed. National PIP has 29-month coverage. QA categories are product-derived and are not independent atmospheric observations. Dust/AOD remains untested because no validated series has been acquired.
