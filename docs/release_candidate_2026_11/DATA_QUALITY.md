# Data Quality and Validation — Release Candidate (2026-11)

## 1. Verified data inventory
- Raw HDF5 granules: 58 complete files.
- Coverage: January 2023–May 2025, 29 monthly pairs.
- Tile coverage: h21v05 and h22v05 present for all 29 months.
- Monthly governorate GeoPackages: 29 checked; all pass SQLite integrity_check and contain 14 features in EPSG:4326.
- CSV structural audit: 128 files parsed; no empty cells or parse errors detected.
- National/governorate arithmetic reconciliation: 522/522 checks passed across 17 months and 41 table-month pairs.

These checks are structural, arithmetic and source-to-output numerical reconciliation. They are not a substitute for independent environmental or physical validation.

### Closure audit additions (25 November 2026)
- Monthly output mask/denominator/rounding audit: 4,858/4,858 checks passed across 406 governorate-month records (29 months x 14 governorates).
- Raw granule mask integrity: 348/348 checks passed across 58 local VNP46A3 HDF5 granules. Raw HDF5 was read-only and not modified.
- Monthly source-code semantic review: 29/29 monthly scripts reviewed; all six source-signature checks passed. It documents radiance Fill handling, percentile method, Num-zero population/denominator, QA percentage precision, Snow_Covered introduction, Class 5 handling and national aggregation.
- Closure regression tests for the new source-semantic audit and mask/rounding audit: 4 passed.
- These are internal consistency and code-history checks, not independent environmental, calibration or physical validation.

## 2. QA semantics
QA categories: 0 Good quality, 1 Poor quality, 2 Gap-filled, 255 Fill. Num is a separate observation-count field; the Collection 2.0 guide does not define a deterministic QA-to-Num threshold mapping. The 29-month audit finds 3,705 Snow-Free QA=1/Num>3 combinations (22.6121% of QA1 valid-radiance pixels). This is a descriptive cross-tab, not a product-layer semantic disagreement; do not infer QA from Num or recode either field.

Num is the observation count used in the temporal radiance composite, not the count of cloud-free days.

## 3. Radiance validity
The 29-month raw-HDF5 audit uses exact radiance Fill -999.9 and non-finite handling; valid zero values are retained. A radiance-valid mask is not the same as QA=0. Every table must state which one it uses.

## 4. Cross-generation comparability risk
The core monthly radiance series uses all valid radiance cells, with QA reported separately; the 29-month independent raw-to-governorate audit matched the stored primary metrics. The separate process_pilot_pipeline.py produces experimental QA=0/known-land candidate indicators and must remain a distinct series. Do not merge those candidate indicators with the core monthly metrics.

CSV schemas changed over time:
- Governorate metrics: 16 columns Jan–Jun 2023; a distinct 19-column schema Jul 2023; 19-column schema Aug 2023–Mar 2025; 21 columns Apr–May 2025.
- Governorate quality: 24 columns Jan–Jul 2023; 19 columns Aug 2023–May 2025.
- National metrics: 32 columns Jan–Jul 2024; 31 columns Aug 2024–Mar 2025; 33 columns Apr–May 2025.
- National quality and Land/Water: June 2024–May 2025 only in the audited folders.

Missing historical fields must remain null/unavailable; never backfill with zero unless zero is the measured value.

## 5. Environmental and sensor limitations
The following remain open unless a separate validation artifact proves otherwise:
- Residual sub-pixel snow contamination in AllAngle_Composite_Snow_Free.
- Aerosol correction performance during severe dust events.
- Cross-platform comparability between Suomi-NPP and NOAA-20.
- Independent validation of high-radiance sources and flare attribution.
- Sensitivity of PIP to threshold selection has been quantified across nine thresholds; interpretation and threshold selection remain open.
- Separate effects of QA/land masks remain a distinct population-definition question; do not combine all-valid core PIP with QA=0/known-land pilot PIP.

## 6. Land/Water Mask caveat
The official VNP46A3 Collection 2.0 User Guide defines class 5 as `Coastal`; classes 0/1 are Land & Desert / Land no Desert, 2/3 are Inland Water / Sea Water, and 255 is Fill. The class-5 label is confirmed, but the guide does not prescribe assigning it to a land-only or water-only analytical denominator. The existing pipeline already retains class 5 separately: it is excluded from land classes 0/1 and water classes 2/3, but included in the known documented surface partition rather than treated as unknown. This is a conservative analytical choice, not a claim that every class-5 pixel lies on the Mediterranean coast. Reference: https://ladsweb.modaps.eosdis.nasa.gov/filespec/VIIRS/1/VNP46A3

## 7. Interpretation controls
Radiance changes are not direct evidence of GDP, electricity consumption, population return, reconstruction or damage. Tracking pixels remain neutral geographic identifiers unless independently attributed using trusted external evidence. No ministry readiness or endorsement is implied.

## 8. Evidence location
Detailed monthly audit CSVs and findings are stored under data/readiness/project_closure_2026_11/.

## 1A. Raw-to-output reconciliation
- 9,548/9,548 governorate-level raw HDF5 comparisons passed across all 29 months.
- 754/754 national raw HDF5 comparisons passed across 17 months with national tables.
- 77/77 semantic parity comparisons passed between spatial_pilot and viirs outputs for July 2024–May 2025.
- QA and Land/Water class totals reconcile to each governorate footprint for all 406 governorate-month combinations.
- No finite negative non-Fill radiance values were found in the current 29-month Syria footprint.


## 1B. Snow-Covered layer
- A separate Snow-Covered radiance summary was generated for all 29 months over the same Syria governorate footprint.
- 116/116 comparisons against the 17 existing monthly Snow-Covered summary JSON files passed.
- This verifies numeric consistency of the separate layer summary, not snow-cover extent or residual snow contamination in the primary Snow-Free layer.

## 1C. Schema-harmonized tables
Six schema-harmonized table families were created as additive copies: 406 governorate-month rows each for metrics, quality and Land/Water; 17 national metric rows; 12 national quality rows; and 12 national Land/Water rows. All six validations passed. Source-file lineage and source_schema_id are retained; absent fields remain blank/null.

## 1D. Consistent raw-derived national series
A 29-month national summary has been reconstructed directly from the raw HDF5 granules and saved as a new release-candidate table. It carries the source granule hashes and boundary hash. It must not be represented as the missing original production national tables. The temporal diagnostic tables contain descriptive MoM/YoY changes only; no causal or economic interpretation is supported.


## 5A. QA × Land/Water population audit — raw-HDF5 results
The new 29-month audit covers 406 governorate-month records (14 governorates × 29 months) and independently recalculates the masks from the raw HDF5 layers. Internal partition checks passed for QA-valid radiance and Land_Water_Mask surface classes. Monthly totals matched the existing raw-derived national summary for valid-radiance counts, PIP >1.0 counts, QA class counts and Class 5 counts (29/29 for each comparison).

Across the 29 national monthly footprints:
- QA=0 valid-radiance pixels represented 99.6030%–99.9950% of all valid-radiance pixels. QA=0 invalid-radiance intersections were zero in this archive; this observed result must not be assumed for future acquisitions.
- Within QA=0 valid-radiance pixels, known land classes 0/1 represented 98.7502%–98.8641%; water classes 2/3 represented 0.3312%–0.4183%; Class 5 represented 0.8047%–0.8377%.
- At PIP >1.0, pooled counts were 1,402,657 for all-valid radiance, 1,401,779 for QA0 all-surfaces, and 1,383,073 for QA0 known-land. The corresponding monthly national PIP percentage ranges were 3.0277%–7.4503%, 3.0262%–7.4540%, and 3.0188%–7.4517%.
- The all-valid versus QA0-known-land PIP percentage difference ranged from -0.0212 to +0.0058 percentage points across months. Similar percentages do not make the underlying pixel populations interchangeable.

Across 29 months, class 5 accounts for 258,654 pixel-months (0.8333% of the Syria footprint); the QA0-valid share ranges from 0.8047% to 0.8377%. The official class meaning is Coastal, and the code already keeps it separate from land and water. No source instruction supports reassigning it to either denominator, so retain the separate class and report its effect explicitly. The 29-month validator reconciles the class-5 counts to the national raw summary in all 29 months, with zero partition errors.

Evidence: `qa_landwater_population_29_months.csv` and `qa_landwater_population_29_months_summary.json` under `data/readiness/project_closure_2026_11/`. This is mask/population validation only; it does not validate aerosol/dust effects, residual snow, platform consistency or the scientific meaning of PIP.


## 5B. Snow-Free/Snow-Covered, QA/Num and platform audit
Raw-HDF5 audit coverage: 29 months, 406 governorate-month rows, 31,038,816 pixel-month footprint observations.

**QA distribution**
- Snow-Free: QA0 31,020,143 (99.9398%); QA1 16,385 (0.0528%); QA2 1,607 (0.0052%); QA255 681 (0.0022%).
- Snow-Covered: QA0 90,496 (0.2916%); QA1 1,289,258 (4.1537%); QA2 29,658,381 (95.5526%); QA255 681 (0.0022%).

The Snow-Covered layer is overwhelmingly QA2 gap-filled. Its all-pixel mean or difference from Snow-Free is not a valid estimate of snow radiance or residual snow contamination. Snow-Covered QA0 is a very small subset and must be reported separately.

**QA and Num cross-tab (not a semantic conflict)**
The official Collection 2.0 guide (Table 12: [Black Marble User Guide](https://landweb.modaps.eosdis.nasa.gov/data/userguide/BlackMarbleUserGuide_Collection2.0_20241203.pdf)) defines QA0 as Good quality, QA1 as Poor quality, QA2 as Gap filled, and QA255 as Fill. The `AllAngle_Composite_Snow_Free_Num` SDS is a separate number-of-observations field (valid 0–65534; fill 65535). The guide does not define QA1 as three or fewer observations or establish a threshold mapping between QA and Num.

In the local Snow-Free archive, 3,705 QA1 pixels also have Num>3 (22.6121% of the 16,385 QA1 valid-radiance pixels). This cross-tab occurs in all 29 months and 267/406 governorate-month records; Num values range from 4 to 30. It is present in both tiles: 2,074 in h21v05 and 1,631 in h22v05. All 3,705 cross-tab pixels have valid radiance. These combinations are not contradictions: QA1 denotes Poor quality, while Num records observation count. No Snow-Free QA0 pixel has Num<=3, but that is descriptive, not a semantic rule.

An independent reader check across all 58 granules found Rasterio/GDAL QA and Num arrays byte-for-byte equal to the corresponding h5py arrays; both readers reproduced the same cross-tab counts. All 58 granules had matching QA/Num dimensions (2400×2400). This confirms reader agreement, not a product conflict.

QA and Num remain separate fields. Do not infer one from the other; exclude QA1 from best-quality analyses because QA1 is Poor quality, not because of Num. Evidence: `qa_num_cross_tab_by_month_tile.csv`, `qa_num_cross_tab_summary.json`, and `scripts/audit_qa_num_cross_tab_spatial.py`.

**Platform audit**
All 58 HDF5 root metadata records identify VNP46A3, SUOMI-NPP, Collection 002. All 31,038,816 DNB_Platform footprint pixels are class 0 (Suomi-NPP); classes 1, 2 and 3 are absent. No VJ146A3 NOAA-20 or daily VNP46A1/A2 granules were found under `data/`. Cross-platform calibration and independent daily aerosol/snow checks remain unperformed.

Evidence: `snow_qa_num_platform_29_months.csv` and `snow_qa_num_platform_29_months_summary.json` under `data/readiness/project_closure_2026_11/`.


## 5C. NOAA-20 access gate
The official NASA LAADS archive listing for VJ146A3 Collection 002 is reachable with the existing Earthdata token (HTTP 200), and the May 2025 h21v05/h22v05 granule entries are present. Direct file GET requests return HTTP 303 to a LAADS `/profiles/licenses/` page. No license was accepted, no data file was downloaded, and no new account was created. Cross-platform comparison remains blocked until the user explicitly completes any required license acceptance. Product page: https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VJ146A3


## 5D. NASA-reported SNPP events overlapping the local archive — downstream risk review
NASA LDOPE records events across the January 2023–May 2025 archive that should be checked against monthly VNP46A3 lineage:
- **January 2024:** unrecoverable X-band downlink gap, January 30 23:21–January 31 16:00 UTC. Syria-tile intersection is unverified.
- **April 2024:** VIIRS single-board-computer lockup with affected L1B granules on April 24 (18:06–20:18 UTC). NASA's broader SBC register warns some previously produced downstream DNB products may retain artifacts; local VNP46A3 impact is unverified.
- **May–June 2024:** SNPP GPS invalidity/geolocation degradation beginning May 25; NASA reported degradation exceeding 1 km and suspended L2+ products during evaluation. See LDOPE known-issues register and linked issue 605.
- **July 2024:** GPS/geolocation outage July 9–16; separate CDP reset anomaly July 24–29, with downstream products listed as affected.
- **August 2024:** unrecoverable downlink gap August 30 19:58:21–19:59:46 UTC; tile intersection is unverified.
- **August–October 2024:** Black Marble calibration-coefficient anomaly; VNP46A1 affected August 13–September 28 and VNP46A2 August 13–October 5. NASA states downstream products were affected.
- **September 2024:** Sensor_Zenith valid minimum changed from -90 to 0 in daily VNP46A1 and gap-filled VNP46A2; NASA says the prior mission period would not be reprocessed. A separate geolocation outage occurred September 26–27.
- **November 2024:** GPS/geolocation degradation November 2 at 22:15 UTC through November 4.
- **January 2025:** unrecoverable downlink gap January 20 17:12–20:12 UTC; Syria-tile intersection is unverified.
- **February–March 2025:** NASA reported reprocessing of DNB BRDF inputs for February 10–27 and cross-calibrated SNPP/NOAA-20 L1B inputs for March 3–6. Whether these inputs feed the local monthly VNP46A3 lineage is unverified.

The local metadata audit found all 24 expected VNP46A3 Collection 2 granules for the 12 event months (h21v05 and h22v05 per month). It also records monthly QA/Num/radiance context. These aggregates and 2025 production timestamps do not prove event impact or reprocessing lineage. The audit deliberately labels these as review windows, not confirmed contaminated months.

Status: NASA event windows screened; monthly VNP46A3 lineage and Syria spatial impacts remain unverified. Do not silently adjust or remove values. Closure requires authoritative lineage confirmation or controlled comparison against confirmed reprocessed inputs. Evidence: `known_calibration_event_2024_vnp46a3_audit.json`; reproducible audit: `scripts/audit_known_calibration_event_2024.py`. NASA source register: https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS.

## 5E. Suomi-NPP data delivery cessation and archive horizon
NOAA's final Update #4 confirms permanent cessation of Suomi-NPP science-product delivery took effect November 2, 2026 at 15:40 UTC (the earlier 13:00 UTC schedule was superseded). NOAA directs users to NOAA-21 (primary) and NOAA-20 (secondary) science products. This does not invalidate the existing historical SNPP archive (January 2023–May 2025), but it means the project cannot extend its SNPP series with newly delivered observations after the cessation time. A successor-platform series must remain separate until product availability, calibration, temporal overlap and methodological comparability are independently established. Historical SNPP archive availability is distinct from ongoing data delivery. Source: https://www.nesdis.noaa.gov/news/update-4-cessation-of-suomi-national-polar-orbiting-partnership-s-npp-data-users-november-02-2026-1540-utc-and-decommissioning-issued-november-2-2026-1800-utc.


## 5F. VNP46A3 InputPointer audit — daily-input lineage

A read-only audit parsed the global `InputPointer` attribute in all 24 VNP46A3 monthly granules covering the 12 NASA event-window months (two tiles per month). All 24 granules contained the attribute and all 1,368 listed daily input filenames parsed successfully. A theoretical full-calendar list for both VNP46A1 and VNP46A2 would contain 1,460 records, but the product guide does not state that every calendar day must be represented. The 92-record difference is therefore a comparison with theoretical full coverage, not a confirmed count of missing required inputs. In all 24 local granules, `NumberofInputGranules` matches the count of VNP46A2 pointers, while the full `InputPointer` list contains both A1 and A2 references; all pointer counts reconcile to the extracted daily-input CSV. VNP46A1 and VNP46A2 date sets are not identical in several months.

Dates not referenced in the local InputPointer lists (not assumed to be missing required product inputs):
- January 2024: VNP46A2 does not list January 31.
- May 30–31 and June 1–3, 2024: neither VNP46A1 nor VNP46A2 is listed. NASA's GPS-anomaly notice states that C2/SNPP data from May 25–29 were to be reprocessed, while C1/C2 data from May 30–June 3 were to be hidden; science-product availability resumed June 4 at 00:00 UTC. The InputPointer pattern is consistent with that documented availability window, but does not prove the local daily inputs' geolocation quality or pixel-level impact.
- July 9–16, 2024: most dates are absent from the lists; only July 16 appears in VNP46A1. NASA documents the final GPS/geolocation outage through July 16 at 17:36 UTC.
- July 24–29, 2024: VNP46A1 lists July 24 and 29 only; VNP46A2 lists none of those dates. NASA documents a CDP reset outage through July 29 at 15:18 UTC.
- September 26–27, 2024: VNP46A1 omits September 26; VNP46A2 omits both dates. These overlap the NASA GPS/geolocation outage.
- November 3–4, 2024: neither daily product is listed for those dates; this overlaps the documented November GPS/geolocation suspension. VNP46A1/A2 list November 2, which is the date the event began late in the day.

For the August–October 2024 Black Marble calibration-coefficient anomaly, the local monthly InputPointer lists 92 VNP46A1 references across 46 dates in the NASA VNP46A1 impact window (August 13–September 28) and 104 VNP46A2 references across 52 dates in the VNP46A2 impact window (August 13–October 5), across both tiles. The referenced VNP46A1 files were produced December 3, 2024 and January 14–15, 2025; the referenced VNP46A2 files were produced February 10–12, 2025. All are later than NASA's October 10, 2024 issue notice. This is consistent with later daily-product production/reprocessing, but the filenames do not expose the calibration LUT identifier or reprocessing disposition. Therefore, use of corrected calibration inputs is **not confirmed**. The monthly VNP46A3 granules were produced April 29 or May 19, 2025 for these months, also after the daily inputs, but that does not prove the corrected LUT was used.

The InputPointer lists are evidence of the filenames declared as monthly inputs, not proof that every input was scientifically valid, reprocessed with the corrected LUT, or spatially affected over Syria. The audit does not infer cause from missing dates and does not modify any raw or production data.

Evidence:
- `scripts/audit_vnp46a3_inputpointer_event_overlap.py`
- `data/readiness/project_closure_2026_11/vnp46a3_inputpointer_event_overlap_monthly_v2.csv`
- `data/readiness/project_closure_2026_11/vnp46a3_inputpointer_daily_inputs_v2.csv`
- `data/readiness/project_closure_2026_11/vnp46a3_inputpointer_event_overlap_summary_v2.json`

NASA references: [GPS anomaly (May–June 2024)](https://landweb.modaps.eosdis.nasa.gov/displayissue?id=608), [GPS anomaly (July 2024)](https://landweb.modaps.eosdis.nasa.gov/knownissue?sensor=VIIRS), [CDP anomaly (July 2024)](https://landweb.modaps.eosdis.nasa.gov/displayissue?id=716), [Black Marble calibration anomaly (Aug–Oct 2024)](https://landweb.modaps.eosdis.nasa.gov/displayissue?id=876).


## 5G. MAIAC MCD19A2 Collection 6.1 aerosol pilot

A single-date access and QA pilot was completed for 2024-08-13 using the public NASA LP DAAC MCD19A2 Collection 6.1 product (DOI 10.5067/MODIS/MCD19A2.061). Two daily HDF4 granules were downloaded through the existing Earthdata token after CMR discovery and a successful binary-object preflight: h20v05 and h21v05. No EULA or license acceptance page was encountered; no account was created. The two MODIS sinusoidal tiles together intersect all 14 Syrian ADM1 governorate polygons.

The pilot read 3 orbit slices from h20v05 and 4 from h21v05. The pixel-center masks contain 219,138 Syria footprint pixels and 855,552 pixel-orbit records. Of these, 470,982 records have non-fill AOD_QA; 415,011 carry the AOD_QA best-quality code 0000; and 414,899 also satisfy the explicit clear-cloud, land-surface, normal-adjacency, no-glint (bit 12 = 0) and valid-AOD filters. The final v3 audit found 0 glint-flagged records among the best-quality-code population, so adding this explicit filter did not change the strict count; v2 is retained as a preliminary run and is superseded by v3. An independent rollup validator reconciled all 14 governorate rows against 72 orbit/governorate rows, all 12 shared QA/model count fields and pixel-orbit footprint totals, with zero errors.

AOD_QA bits 13–14 encode the MAIAC aerosol model: 00 background, 01 smoke, 10 dust. In this one-day pilot, 423,802 valid AOD records were classified as background, 60 as dust and 0 as smoke. Only 6 of the 60 dust-model records passed the strict best-quality filter; these six are algorithm model labels, not ground-truth dust observations. This date was selected as an access/QA pilot in the Black Marble event window, not because it had been independently established as a dust storm day. The result cannot establish that dust was absent from Syria.

**Metadata discrepancy:** the current Collection 6.1 User Guide gives Optical_Depth_047/055 valid range [-100, 8000], while both downloaded granules' SDS attributes state [-100, 6000]. The primary pilot uses the current Collection 6.1 User Guide range and reports the granule-attribute range as a sensitivity check. For this Syria/date sample, the strict-quality record count is identical under both ranges (0 records differ). Do not silently replace either source definition in future processing.

Both granules report `ScienceQualityFlag=Not Investigated`; their global QA metadata report 32% and 45% out-of-bounds data respectively. These flags must remain visible in any further analysis. The User Guide also cautions about persistent high AOD or missing retrievals over bright salt pans, coastal artifacts, snow, and high terrain. The product's dust model is an algorithm classification within the same retrieval, not an independent reference measurement.

No AOD was applied as a correction to VNP46A3 and no production indicator was modified. This is a one-day source/QA pilot only, not a completed aerosol validation.

Evidence:
- `scripts/acquire_mcd19a2_pilot.py`
- `scripts/acquire_mcd19a2_pilot_h20.py`
- `scripts/audit_mcd19a2_pilot.py`
- `data/raw/aerosol/mcd19a2_pilot/`
- `data/readiness/project_closure_2026_11/mcd19a2_pilot_2024_08_13_syria_summary_v3.json`
- `data/readiness/project_closure_2026_11/mcd19a2_pilot_2024_08_13_syria_governorates_v3.csv`
- `data/readiness/project_closure_2026_11/mcd19a2_pilot_2024_08_13_syria_orbit_governorates_v3.csv`
- Preliminary v2 outputs are retained but superseded because v3 explicitly filters the separate glint QA bit.

NASA documentation: [MAIAC Collection 6.1 User Guide](https://modis-land.gsfc.nasa.gov/pdf/MCD19_UserGuide_C61_V3.1.pdf), [MCD19A2 dataset record](https://doi.org/10.5067/MODIS/MCD19A2.061).

## 5H. MERRA-2 dust/AOD source access gate

MERRA-2 `M2TMNXAER` monthly aerosol diagnostics (DOI 10.5067/FH9A0MLJPC7N) are a potentially useful independent reanalysis source because the collection includes dust aerosol optical thickness and other aerosol components at 0.625° × 0.5° resolution. The August 2024 CMR granule was discovered and its download preflight returned HTTP 200, but the actual GET returned HTTP 403 with the explicit error `EULA Acceptance Failure`.

The attempt was stopped. No acceptance URL was followed, no terms were accepted, no file or partial file was created, and no account was created. MERRA-2 is therefore **not acquired** and must not be represented as an input to the project. Revisit only after the user independently accepts the GES DISC EULA through their own account/browser.

Evidence: `scripts/acquire_merra2_monthly_aerosol_pilot.py` and `data/readiness/project_closure_2026_11/merra2_monthly_aerosol_pilot_access.json`.


## 5I. MOD10CM Collection 6.1 monthly snow cross-product screen

A 29-month MODIS/Terra MOD10CM Collection 6.1 series was acquired for 2023-01 through 2025-05. CMR returned one V061 monthly granule for every target month; 28 files were newly downloaded and the existing February 2024 pilot file was reused. The resulting audit has 29 months × 14 governorates = 406 governorate-month rows. The 0.05° (~5 km) global CMG grid contributes 7,428 pixel-center cells to the Syria ADM1 footprint.

The primary metric is the area-weighted mean of `Snow_Cover_Monthly_CMG` values (0–100 percent snow in cell), using approximate cell-area weights proportional to cos(latitude). `Snow_Spatial_QA=0` is the primary population; QA=1 is retained as a sensitivity population. The special values 211 (night), 250 (cloud), 253 (no decision), 254 (water) and 255 (fill) are not treated as snow. Across the 29 months, 7,415 of 7,428 Syria cells (99.825%) have valid QA0 values; the remaining 13 cells are water-mask cells. QA0+QA1 yields the same count in this footprint.

The strongest monthly mean snow-cover signal is January 2024 (0.687% area-weighted mean; 9.08% of cells have a positive snow-cover value). Other winter peaks include February 2025 (0.400%; 7.61% positive cells) and December 2024 (0.344%; 7.23% positive cells). These are MODIS monthly product estimates, not ground measurements. Small governorates have few 5-km cells; Damascus has only five cells, so local mountain snow can be under-represented.

All 29 granules report `ScienceQualityFlag=Not Investigated` and `AutomaticQualityFlag=Passed`. Preserve both: automatic QA passing is not equivalent to independent science-quality validation. MOD10CM is derived from MODIS/Terra daily MOD10C1 observations, so it is independent of VIIRS VNP46A3 but not independent of the MODIS snow retrieval algorithm.

### VNP46A3 cross-product comparison

The 406 matched governorate-month rows were compared with VNP46A3 `Snow_Covered` QA0 valid-radiance counts normalized by governorate footprint. The pooled Spearman correlation between MOD10CM mean snow cover and VNP46A3 Snow_Covered QA0 availability is 0.278. The median within-governorate correlation across 14 governorates is 0.472 (8 positive, 2 negative, 4 undefined); the median within-month cross-governorate correlation is -0.051. The Snow-Free QA0 control correlation is -0.280.

This is mixed evidence: there is some temporal co-movement within several governorates, but little spatial ranking agreement within a given month. VNP46A3 QA2 gap-filled pixels are excluded from direct-observation interpretation; QA1 is not used in the primary comparison because Collection 2.0 defines QA1 as Poor quality. Num is a separate observation-count field; QA1/Num>3 combinations are descriptive cross-tab values, not conflicts. QA0 availability is not a snow-area measurement. The result does not validate a snow mask or justify a radiance correction.

## 5J. MOD10A1 daily snow pilot — cloud-limited

A single MODIS/Terra MOD10A1 500-m daily pilot was acquired for 2024-02-13 across h20v05 and h21v05. The Syria footprint contains 876,410 pixels, but 842,022 (96.1%) carry the cloud code 250; only 34,151 pixels (3.9%) have valid NDSI snow-cover values. There are 1,677 snow-coded pixels in the QA0/QA1 population and 1,021 in the conservative flag-filtered subset.

This single day is too cloud-limited to represent national snow cover. It is retained as a data-access/QA diagnostic only; MOD10CM monthly is the primary independent-from-VIIRS cross-product screen. No VNP46A3 correction or snow mask was applied.

Evidence:
- `scripts/acquire_mod10cm_monthly_series.py`
- `scripts/audit_mod10cm_monthly_series.py`
- `scripts/compare_mod10cm_vnp46a3_snow_crossproduct.py`
- `data/raw/snow/mod10cm_monthly_2023_2025/series_manifest.json`
- `data/readiness/project_closure_2026_11/mod10cm_monthly_series_acquisition.json`
- `data/readiness/project_closure_2026_11/mod10cm_snow_2023_01_2025_05_summary.json`
- `data/readiness/project_closure_2026_11/mod10cm_vnp46a3_snow_crossproduct_2023_01_2025_05_summary.json`
- `scripts/acquire_mod10a1_snow_pilot.py`, `scripts/audit_mod10a1_snow_pilot.py`, `scripts/diagnose_mod10a1_snow_pilot_codes.py`

NASA documentation: [MOD10CM Collection 6.1 data record](https://doi.org/10.5067/MODIS/MOD10CM.061), [MOD10CM V061 User Guide](https://nsidc.org/sites/default/files/mod10cm-v061-userguide_0.pdf), [MODIS Snow Products Collection 6.1 User Guide](https://nsidc.org/sites/default/files/c61_modis_snow_user_guide.pdf).


## 5K. MAIAC MCD19A2 C6.1 AOD range documentation discrepancy

A read-only diagnostic revisited the one-day 2024-08-13 MCD19A2 pilot because the granule SDS attributes state an Optical_Depth_047/055 raw valid range of -100..6000, while Table 5.3 of the NASA Collection 6.1 User Guide states -100..8000. The same guide's Section 2 says Collection 6.1 increased the maximum AOD at 0.47 µm to 6.0, which corresponds to raw 6000. The guide is therefore internally inconsistent; the granule metadata agree with its narrative statement, not its Table 5.3 upper bound.

The diagnostic scanned all orbit slices and all pixels in both existing granules (h20v05 and h21v05). The maximum non-fill raw value was 4000; no values fell in 6001–8000 or above 8000. In the Syria footprint, the strict clear-land/best-quality population contained 414,899 records under either range policy, with zero policy-difference records. Thus, this documentation conflict has no numerical effect on the current pilot sample.

Do not silently choose a universal future range. Retain the guide table and granule attribute as conflicting metadata, use the conservative -100..6000 intersection only as an explicitly documented provisional policy if processing requires a bound, and seek authoritative clarification before scaling the aerosol workflow. This one-day diagnostic does not validate AOD retrieval accuracy, dust labels, or any 29-month aerosol correction.

Evidence: mcd19a2_aod_range_discrepancy_diagnostic.json; script: scripts/diagnose_mcd19a2_aod_range_discrepancy.py. The initial diagnostic run was superseded after a logic correction and is retained with an explicit _initial_superseded filename. No raw aerosol files, raw VNP46A3 granules, or historical production outputs were modified.


Additional follow-up evidence: `vnp46a3_event_input_production_lineage_v2.json`; script: `scripts/diagnose_vnp46a3_event_input_production_lineage.py`. It confirms all 24 `NumberofInputGranules` attributes match VNP46A2 pointer counts and records daily-input production dates for the calibration anomaly window.


## 5I. Monthly VNP46A3 reprocessing-metadata inventory

A read-only inventory inspected the root metadata of all 58 local monthly VNP46A3 granules. None contains `ReprocessingPlanned`, `ReprocessingActual`, or `ScienceQualityFlag` attributes. All 58 report `PGEVersion=2.0.5` and `AlgorithmVersion=NPP_PR46A3 2.0.0`. These monthly metadata fields do not identify the calibration LUT used to generate the referenced daily A1/A2 inputs. Therefore, neither the monthly PGE/algorithm version nor later monthly production dates establish that the August–October 2024 daily inputs used the corrected LUT. Corrected-calibration lineage remains unconfirmed.

Evidence: `vnp46a3_reprocessing_metadata_inventory_v1.json`; script: `scripts/inspect_vnp46a3_reprocessing_metadata.py`. The daily input HDF5 granules are not present locally, so their own reprocessing metadata could not be inspected. No raw HDF5 or historical production output was modified.


## NASA CMR UMM metadata reconciliation for calibration-event daily inputs

The local daily granule references extracted from the 24 monthly VNP46A3 InputPointer attributes were checked against the public NASA CMR UMM metadata endpoint for the known 2024 calibration-anomaly windows. This was a metadata-only query using the Syria bounding box; no Earthdata token, authenticated download, HDF5 payload, or download URL was used.

- VNP46A1: all 92 local event-window producer granule IDs matched CMR UMM records.
- VNP46A2: all 104 local event-window producer granule IDs matched CMR UMM records.
- Filename production timestamps matched CMR `DataGranule.ProductionDateTime` exactly for all 196 matched records.
- CMR `PGEVersion`: VNP46A1 = 2.0.14 (92/92); VNP46A2 = 2.0.5 (104/104).
- CMR `ProviderDates` Insert/Update values describe catalogue lifecycle timestamps and must not be treated as production timestamps or evidence of LUT correction.
- CMR UMM did not expose a calibration LUT identifier, coefficient-table version, or corrected-LUT flag.

This closes the metadata identity and timestamp reconciliation, but it does **not** establish corrected calibration LUT provenance, successful pixel-level reprocessing, or the spatial effect within Syria. The project remains `PARTIALLY_COMPLETE`.

Evidence: `data/readiness/project_closure_2026_11/vnp46a1_a2_cmr_event_metadata_v3.json`.


## LAADS API-V2 file-details metadata probe

The public LAADS API-V2 `content/details` endpoint was tested with one event-window file from each daily product. Both metadata-only POST requests succeeded without an Earthdata/LAADS token or browser login.

- VNP46A1 sample: archive set 5200, collection `viirs-c2`, file ID 8667974206.
- VNP46A2 sample: archive set 5200, collection `viirs-c2`, file ID 8704490071.
- Each response contained 19 catalogue fields, including file ID, archive set, collection, acquisition date, mtime, online status, size, checksum, and geographic bounds.
- Neither response exposed HDF5 science provenance fields (`PGEVersion`, `PGE_Name`, `AlgorithmVersion`, `ReprocessingPlanned`, `ReprocessingActual`) or a calibration LUT identifier.

NASA's Collection 2 User Guide documents processing and reprocessing provenance in HDF5 global metadata attributes (Appendix A/B), while the LAADS file-details endpoint returns archive/file catalogue metadata. The guide's attribute examples do not document a LUT-version field. CMR UMM remains the accessible public source for PGEVersion across all 196 event-window references, but corrected LUT provenance remains unverified. No HDF5 payload was downloaded.

References:
- LAADS API-V2 content specification: https://ladsweb.modaps.eosdis.nasa.gov/tools-and-services/api-v2/specs/content
- LAADS API-V2 quick-start guide: https://ladsweb.modaps.eosdis.nasa.gov/tools-and-services/api-v2/quick-start-guide/
- Black Marble Collection 2.0 User Guide: https://landweb.modaps.eosdis.nasa.gov/data/userguide/BlackMarbleUserGuide_Collection2.0_20241203.pdf

Evidence: `data/readiness/project_closure_2026_11/laads_v2_file_metadata_event_samples_v1.json`.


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


## Temporal co-movement with product QA (25 November 2026)

A further audit aligned the 29-month national temporal diagnostics with the 29-month national QA strata and aligned 406 governorate-month metric rows with their QA strata. It computes month-to-month radiance changes and compares them with **percentage-point** changes in QA1/QA2 shares and valid coverage; it does not use relative percentage changes for the QA shares.

Nationally, the Spearman rank correlation between monthly mean-radiance percentage change and QA1-share percentage-point change is **0.256** (28 paired changes); for P95 radiance it is **0.388**. At governorate-month level, the pooled correlation is **0.420** (392 paired changes). This pooled panel includes repeated observations within governorates and shared monthly conditions, so it is descriptive and not an independent-sample or causal estimate. Excluding January 2024 leaves the pooled correlation at **0.414**; excluding Hama, Lattakia, and Tartous across all months reduces it to **0.264**.

A clear localized QA1 concentration appears in January 2024: QA1 represents **8.653%** of valid-radiance pixels in Tartous and **7.489%** in Lattakia, with **1.087%** in Hama. In Tartous, QA0-only mean radiance differs from the all-valid mean by **-1.228%** that month; in Lattakia the difference is **-0.740%**, and in Hama **-0.790%**. These differences are limited compared with the QA1 share, but they warrant explicit annotation rather than treating all governorates as having identical QA composition. The source audit confirms the counts are internally partitioned; no evidence here establishes why the QA distribution shifted.

The largest governorate-month mean-radiance percentage change is **+213.378%** in Tartous in August 2024, while valid coverage remains 100.000% and QA1 share changes by only **+0.047 percentage points**. This is a large relative change from a low prior monthly mean (0.1921 to 0.6020), not evidence of a QA-induced jump. It remains a descriptive radiance change requiring independent interpretation.

Governorate PIP change comparisons have only **14** non-null paired observations in the harmonized production metrics, because governorate PIP production values are available only for April-May 2025; no broad historical governorate PIP/QA relationship is claimed. National PIP has 29-month coverage. QA categories are product-derived and are not independent atmospheric observations. Dust/AOD remains untested because no validated series has been acquired.


## January 2024 QA1 spatial concentration audit (25 November 2026)

A read-only raster-space audit revisited the January 2024 Snow-Free QA1 concentration in Hama, Lattakia, and Tartous using the locally held VNP46A3 granules. The governorate code mapping was verified directly against the GeoPackage attribute table (Hama=SY05, Lattakia=SY06, Tartous=SY10) before the corrected run. The first exploratory run used incorrect governorate codes; it was superseded and must not be cited.

The corrected run found, within the h21v05 footprints: Hama **688/63,270** valid-radiance pixels QA1 (**1.087%**), Lattakia **1,023/13,660** (**7.489%**), and Tartous **922/10,655** (**8.653%**). The corresponding 8-connected QA1 component counts are **55**, **38**, and **45**. The largest component contains 82 Hama pixels (11.9% of that governorate's QA1 pixels), 434 Lattakia pixels (42.4%), and 421 Tartous pixels (45.7%). Thus QA1 is not one single contiguous patch in any of the three governorates; Lattakia and Tartous each have a more influential largest connected component than Hama, while QA1 also occurs in many smaller components. This is a description of adjacency on the native tile grid, not a causal or atmospheric diagnosis.

The h22v05 tile has no rasterized footprint pixels for these three governorates in this boundary/tile configuration. The audit therefore reports six governorate-tile rows, including explicit zero-footprint rows, rather than silently omitting them. A companion CSV records non-empty 100-by-100 source-pixel grid bins using tile row/column indices only; these are not geographic coordinates or a georeferenced map. The QA1 mask is intersected with finite, non-negative, non-Fill Snow-Free radiance; valid zero radiance is retained. QA codes, radiance Fill, and governorate masks remain distinct. No production values were changed.

Reproducible outputs: `scripts/audit_jan2024_qa1_spatial_concentration.py`, `jan2024_qa1_spatial_governorate_tile.csv`, `jan2024_qa1_spatial_grid_bins.csv`, and `jan2024_qa1_spatial_summary.json` under `data/readiness/project_closure_2026_11/`. Four internal checks passed: six expected governorate-tile rows, QA partition bounded by valid radiance, connected-component counts bounded by QA1 pixels, and grid-bin counts reconciling exactly to QA1 totals. These diagnostics do not explain why QA1 occurred and do not substitute for independent atmospheric or ground validation.


## January 2024 QA × Land/Water × Snow-layer cross-tab (25 November 2026)

A read-only intersection audit was run for all 14 governorates using both local January 2024 VNP46A3 tiles. Snow-Free QA classes were intersected pixelwise with the product Land_Water_Mask, while Snow-Covered QA and radiance were summarized separately. All six internal checks passed: 14 governorates present; Snow-Free and Snow-Covered QA partitions each reconcile to their own valid-radiance populations; Land_Water_Mask classes reconcile to the footprint; and QA0/QA1 intersections reconcile to their respective Snow-Free QA populations.

For the three governorates with elevated Snow-Free QA1, the QA1 pixels are predominantly in the Land no Desert class: Hama **674/688 (98.0%)**, Lattakia **1,014/1,023 (99.1%)**, and Tartous **904/922 (98.0%)**. Coastal-class QA1 counts are 12, 8, and 12 respectively. These counts show that the previously observed QA1 concentration in the coastal governorates is not primarily assigned to the product's Coastal class. It is mostly in the Land no Desert class. The audit does not establish why those pixels have QA1, and the LWM class is a product categorical layer, not a ground-truth land-cover map.

Other spatial combinations demonstrate why a single nationwide interpretation would be unsafe: Aleppo has **873/1,034** Snow-Free QA1 pixels in the Inland Water class, while Ar-Raqqa has **81/106** there. These are cross-tab counts only; they do not prove water contamination or explain the QA flag. Coastal class 5 remains separate from land classes 0/1 and water classes 2/3; unknown/fill LWM values are also retained separately.

Snow-Covered is a distinct composite observation subset and must not be pixelwise paired with Snow-Free QA1 or interpreted as a direct snow correction. In January 2024 its QA2 counts are 50,314 in Hama, 13,538 in Lattakia, and 10,522 in Tartous; QA1 shares within that separate Snow-Covered valid-radiance layer are 18.15%, 0.89%, and 1.25%, respectively. These marginal summaries do not establish snow extent or atmospheric cause. No raw or production data were modified.

Reproducible artifacts: `scripts/audit_jan2024_qa_snow_landwater_intersections.py`, `tests/test_jan2024_qa_snow_landwater_intersections.py`, and `jan2024_qa_snow_landwater_intersections.csv/json` under `data/readiness/project_closure_2026_11/`.


## January 2024 Snow-Free QA x Num x Land/Water audit (25 November 2026)

A read-only pixel-center cross-tab was generated for the two local January 2024 VNP46A3 Collection 2.0 tiles, covering 14 governorates (17 non-empty governorate/tile footprints) and 88 observed QA/Land-Water category combinations. QA and Land/Water meanings were verified from local HDF5 Description attributes. The AllAngle_Composite_Snow_Free_Num long_name, units, _FillValue, and valid_range attributes identify it as a separate number-of-observations field (units: number of observations; valid 0-65534; fill 65535). It is not treated as a cloud-free-night count.

The audit found 48 QA/Num fill-status disagreements inside the Syria governorate footprints. This is not a reconciliation failure: QA and Num are separate SDS layers with distinct fill semantics, and the HDF5 attributes do not specify that their fill masks must coincide. In h21v05, 1,160 QA=255 pixels across the full tile had valid Num values, while no Num=65535 values were present. Accordingly, no equality constraint is imposed between QA=255 and Num=65535. Each table row independently reconciles valid Num plus Num fill to its pixel count, and Num<=3 plus Num>3 to valid Num.

The intersections are descriptive product diagnostics only. They do not establish why a pixel received a QA class, atmospheric conditions, land-cover truth, or a causal relationship between observation count and quality. The Coastal class is retained exactly as encoded and is not merged with land or water. Reproducible artifacts: scripts/audit_jan2024_qa_num_lwm_governorate.py, tests/test_jan2024_qa_num_lwm_governorate.py, jan2024_qa_num_lwm_governorate.csv, and jan2024_qa_num_lwm_governorate.json. Raw HDF5 and production outputs were not modified.

 
## QA/Num metadata and distribution stability across 29 months (25 November 2026)

A read-only audit inspected all 58 local VNP46A3 Collection 2.0 granules (29 monthly pairs, tiles h21v05 and h22v05) over the union of the 14 Syria ADM1 governorate polygons. The Snow-Free QA metadata has one identical signature across all granules: Fill 255, documented classes 0=Good, 1=Poor, 2=Gap filled, 255=Fill. The Snow-Free Num metadata also has one identical signature: number of observations, valid range 0-65534, Fill 65535. The observed valid Num range inside the Syria footprints is 0-31.

QA categories partition the Syria footprint in all 58 granules; valid Num plus Num Fill also partitions the footprint in all 58. Across the full archive, 681 pixels have QA=255 with valid Num, and zero pixels have non-Fill QA with Num=65535. These independent SDS fill masks must not be forced to match. The January 2024 total is 48 pixels: 47 in h21v05 and 1 in h22v05. This reconciles with the earlier governorate cross-tab total of 48; the 47-pixel h21v05 count alone excludes the one h22v05 pixel.

This audit validates metadata consistency and arithmetic partitions, not the scientific cause of QA or the meaning of Num beyond the product's documented number-of-observations definition. Monthly Num distributions are descriptive and should not be interpreted as cloud-free-night counts or as an atmospheric-quality correction. Reproducible artifacts: scripts/audit_qa_num_metadata_distribution_29_months.py, tests/test_qa_num_metadata_distribution_29_months.py, qa_num_metadata_and_distribution_29_months.csv, and qa_num_metadata_and_distribution_29_months.json. Raw HDF5 and production outputs were not modified.


## Independent raw QA/Num/radiance reconciliation against harmonized tables (25 November 2026)

A separate read-only recomputation from all 58 local VNP46A3 HDF5 granules was compared with the 406 governorate-month rows in the harmonized release candidate. All 406 rows matched every field populated in the corresponding source schema; there were zero mismatches.

The comparison follows the original monthly source-code definitions rather than treating similarly named fields as having one universal denominator:

- Snow-Free QA class counts over the full governorate footprint match in all 406 rows. QA fields changed names in the harmonized schema; the audit resolves the old and new names to the same concepts. QA counts on valid-radiance cells are available and match for 98 rows (January-July 2023); the later schema does not populate those separate fields, so 308 comparisons are explicitly unavailable, not failed.
- Num descriptive statistics (minimum, median, mean, maximum) are calculated on the monthly workflow's valid-radiance population, matching the source scripts in all 406 rows. num_valid_pixels is therefore the count of radiance-valid cells used for Num statistics, not the count of all non-Fill Num SDS cells. This field is populated in 308 rows and matches all 308. num_fill_count is a separate full-footprint count and matches all 406 rows.
- Radiance valid count, fill count, mean, and footprint count match in all 406 rows. radiance_sum_float64 is populated in 322 rows and matches all 322; the first 84 rows have no source sum field and are reported as unavailable.
- Schema missingness is retained as UNAVAILABLE_IN_SOURCE_SCHEMA; it is never converted into a mismatch or imputed.

This audit resolves the apparent earlier discrepancies: they arose from an incorrect initial comparison against all non-Fill Num cells and from not applying schema aliases. No production correction was warranted. The monthly source scripts were inspected to confirm the valid-radiance population. Raw HDF5 and production outputs were not modified.

Reproducible artifacts: scripts/audit_raw_qa_num_radiance_harmonized_reconciliation.py, tests/test_raw_qa_num_radiance_harmonized_reconciliation.py, raw_qa_num_radiance_harmonized_reconciliation_29_months.csv, and raw_qa_num_radiance_harmonized_reconciliation_29_months.json.


## Release-candidate temporal field coverage and schema periods (25 November 2026)

A read-only coverage audit reviewed all six harmonized tables (174 table-field records, 12 source-schema periods and 128 table-month records). All three governorate tables contain 14 governorates in each of 29 consecutive months, January 2023-May 2025. National metrics cover 17 consecutive months, January 2024-May 2025. National quality and land/water tables each cover 12 consecutive months, June 2024-May 2025. These are table coverage windows, not a claim that all metrics have identical definitions or independent validation.

Important field coverage constraints:
- Governorate PIP (radiance greater than 1) is populated for only 28 of 406 rows, April-May 2025. National PIP is populated for 2 of 17 months, April-May 2025. Neither is a 29-month historical time series.
- Governorate radiance sum is populated for 322/406 rows; January-June 2023 are absent.
- QA counts restricted to valid-radiance cells are populated only for 98/406 rows, January-July 2023. Later QA all-footprint fields use different field names/availability.
- num_valid_pixels is populated for 308/406 rows, August 2023-May 2025, and denotes the valid-radiance population used for Num statistics, not all non-Fill Num observations.
- National QA and land/water tables have no rows before June 2024 in the current release candidate.

No gaps were found inside the stated monthly coverage periods for the six tables, and row counts are 14 per governorate month or one per national month. Missing values were not imputed. A common period alone does not guarantee comparable semantics: source schema, denominator, aggregation method, QA subset and calibration lineage still need to be checked before trend interpretation. PIP must not be backfilled or presented as a full-period trend.

Artifacts: scripts/audit_release_candidate_temporal_coverage.py, tests/test_release_candidate_temporal_coverage.py, release_candidate_field_temporal_coverage.csv, release_candidate_schema_periods.csv, release_candidate_month_row_coverage.csv, and release_candidate_temporal_coverage_audit.json.


## National/governorate aggregation comparability (25 November 2026)

A read-only comparison covered the 17 overlapping months January 2024-May 2025, with all 14 governorates present each month. The national mean reconciles to the pooled governorate radiance sums divided by pooled valid-pixel counts in all 17 months (maximum absolute difference 0.00004843, within the 0.000051 tolerance used for stored precision).

The unweighted average of the 14 governorate means is not a substitute for the pooled national mean. Its absolute difference from the pooled mean reached 1.57197 radiance units (median 1.25681) over this period. This is expected where governorates have different valid pixel populations. To derive a pooled mean, weight by each governorate's valid pixel count or use the directly pooled raw pixel population.

National median and percentile statistics (P25/P75/P95/P99) are computed from the pooled pixel population. They cannot be recreated by averaging governorate medians or percentiles. Such averages describe a different statistic and must not be labeled as national quantiles. Quantiles are not additive; the observed difference is not itself a data error.

This audit tests aggregation arithmetic only. It does not validate sensor calibration, radiometric accuracy, product quality, or scientific interpretation. The 17-month overlap is the only period tested for the national-vs-governorate harmonized comparison.

Artifacts: scripts/audit_national_governorate_aggregation_comparability.py, tests/test_national_governorate_aggregation_comparability.py, national_governorate_aggregation_comparability.csv, and national_governorate_aggregation_comparability.json.


## VNP46A3 h21v05/h22v05 tile seam and governorate attribution (25 November 2026)

A read-only spatial integrity audit inspected all 58 locally held VNP46A3 Collection 2.0 HDF5 granules (29 monthly pairs, January 2023-May 2025). Every file reports the expected tile bounds in its own root metadata, all four inspected SDS arrays have shape 2400x2400, and all report 15 arc-second resolution. The west tile h21v05 spans 30-40°E and the east tile h22v05 spans 40-50°E; both span 30-40°N. The common meridian is exactly 40°E in all 58 files.

The two tile footprints therefore meet edge-to-edge: the shared edge is equal, the longitude gap is zero, and the overlap width is zero. Pixel centers are distinct and ordered across the seam; no center is duplicated. The production pipeline's horizontal concatenation (h21 west, h22 east) is consistent with these bounds and equal array dimensions, with no resampling implied by the source grid geometry.

For governorate attribution, each tile was independently rasterized using pixel-center inclusion (all_touched=False). The audit records the per-governorate footprint and radiance/QA/Num/Land-Water counts separately for each tile over all 29 months (812 governorate-month-tile rows), including explicit zero-footprint tile/governorate combinations. Tile-level rows preserve the evidence needed to inspect how each governorate's contribution is split at the tile boundary.

This is a grid metadata and pixel-center accounting check, not an independent geolocation accuracy assessment. Pixel-center assignment is not fractional polygon-area weighting; it can exclude edge cells whose centers fall outside a governorate. The audit does not validate VIIRS radiometric calibration, atmospheric effects, or scientific interpretation. No raw HDF5, production raster, or historical production table was modified.

Reproducible artifacts: scripts/audit_tile_boundary_spatial_integrity.py, tests/test_tile_boundary_spatial_integrity.py, tile_boundary_governorate_split_29_months.csv, tile_boundary_governorate_geometry_footprint.csv, tile_boundary_hdf_metadata_checks.csv, and tile_boundary_spatial_audit.json under data/readiness/project_closure_2026_11/.


## Source HDF georeferencing and planned mosaic grid (25 November 2026)

A GDAL/Rasterio read-only inspection checked five VNP46A3 SDS layers in all 58 locally held granules (29 months x two tiles): AllAngle Snow-Free radiance, its QA, Snow-Covered radiance, Snow-Free Num, and Land/Water Mask. All 290 subdatasets passed checks for 2400x2400 dimensions, EPSG:4326, exact tile bounds, and affine transform matching the expected 15-arc-second grid. The audit uses exact subdataset-name matching to avoid ambiguous substring matches (for example, Snow-Free also appears in the names of its QA and Num layers).

The pipeline's planned in-memory mosaic definition is consistent with the source grids: horizontal order h21v05 west then h22v05 east, `np.hstack`, width 4800, height 2400, bounds 30-50°E and 30-40°N, EPSG:4326, and 1/240 degree pixel spacing. No reprojection or resampling is implied by this concatenation.

**Important limitation:** `data/processed/rasters/` contains zero GeoTIFFs and zero VRTs (and the project-wide scan found no TIFF/VRT outputs). Consequently, the actual written mosaic files could not be checked for transform, band descriptions, compression, NoData, or seam pixels. The result is `SOURCE_AND_CODE_GRID_PASS_OUTPUT_UNVERIFIED`, not a pass of output-file integrity. No raster was generated or modified by this audit. A GDAL `NotGeoreferencedWarning` occurs when opening the HDF5 container itself; the individual science subdatasets expose the expected EPSG:4326 georeferencing and are what the 290 checks evaluate.

Artifacts: `scripts/audit_hdf_subdataset_georeferencing_mosaic_grid.py`, `tests/test_hdf_subdataset_georeferencing_mosaic_grid.py`, `hdf_subdataset_georeferencing_58_granules.csv`, and `hdf_subdataset_georeferencing_mosaic_grid.json` under `data/readiness/project_closure_2026_11/`.


## 5H. Supplemental calibration reprocessing-lineage reconciliation — 25 November 2026

A reproducible read-only audit independently parsed all 1,368 rows in the existing VNP46A3 InputPointer extraction, re-derived each daily input acquisition date and production timestamp from its filename, and reconciled the local producer-granule IDs against the public NASA CMR UMM metadata.

For the exact NASA issue 876 windows:
- **VNP46A1, 2024-08-13 through 2024-09-28:** 92 local daily references across 46 acquisition dates. All 92 filename production dates are after the 2024-10-10 NASA notice (26 produced 2024-12-03; 40 on 2025-01-14; 26 on 2025-01-15).
- **VNP46A2, 2024-08-13 through 2024-10-05:** 104 local daily references across 52 acquisition dates. All 104 filename production dates are after the notice (14 produced 2025-02-10; 69 on 2025-02-11; 21 on 2025-02-12).
- CMR contains all 92/92 local VNP46A1 and 104/104 local VNP46A2 IDs. All **196/196** filename production timestamps exactly match CMR `ProductionDateTime`; there are zero missing local IDs and zero timestamp mismatches. CMR reports PGE 2.0.14 for the A1 records and PGE 2.0.5 for A2.

A boundary nuance matters: 14 A1 references for 2024-09-29 through 2024-10-05 fall inside the longer VNP46A2 event window but **outside** the A1-specific anomaly window, which ended 2024-09-28. Twelve of those 14 have pre-2024-10-10 production dates. They are not evidence of pre-notice A1 inputs inside the A1-affected acquisition window.

Six event-window date/tile references are absent from the monthly InputPointer lists: VNP46A1 omits 2024-09-26 for both tiles; VNP46A2 omits 2024-09-26 and 2024-09-27 for both tiles. These dates coincide with NASA's separately documented SNPP GPS/geolocation outage (final outage 2024-09-26 00:00 through 2024-09-27 17:30 UTC). This is temporal overlap, not proof of why the entries are absent or of their impact on Syria.

**Why corrected LUT provenance remains unconfirmed:** NASA issue 876 says a new LUT would be delivered and used to reprocess the impacted days. The local daily-input production dates post-date that notice, which is consistent with later production and possible reprocessing. However, the CMR UMM records expose no LUT identifier or corrected-LUT flag. The public NASA Production Change Record further shows that PGE554 2.0.14 (VNP 24-016) changed metadata attributes, while PGE555 2.0.5 (VNP 24-018) includes metadata changes and an NRT ocean-fill bug fix; neither record identifies the calibration LUT used for the affected dates. Therefore neither PGE version nor production timestamp is sufficient proof of corrected LUT lineage.

**Conclusion: PARTIAL_LINEAGE_SUPPORT_ONLY.** The local input identity and production-time evidence are reconciled; corrected calibration LUT provenance and Syria pixel-level impact remain unconfirmed. Do not apply an inferred radiance correction or declare the affected monthly composites clean.

Evidence:
- `scripts/audit_calibration_reprocessing_lineage.py`
- `tests/test_calibration_reprocessing_lineage.py`
- `data/readiness/project_closure_2026_11/calibration_reprocessing_lineage_audit_2026_11_25.json`
- `data/readiness/project_closure_2026_11/calibration_reprocessing_lineage_detail_2026_11_25.csv`

NASA references: [Issue 876 — Black Marble calibration anomaly](https://landweb.modaps.eosdis.nasa.gov/displayissue?id=876); [NASA Production Change Records](https://modaps.modaps.eosdis.nasa.gov/cgi-bin/PCR_list.cgi).
