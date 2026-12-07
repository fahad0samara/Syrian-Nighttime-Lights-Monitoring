# Controlled Pilot Methodology & Pre-Acquisition Audit Report
## Syrian Nighttime Lights Monitoring — Phase 2

> **Historical Phase 2 pre-acquisition report — superseded for current project status.** This report documents an earlier pilot checkpoint before raster acquisition. Its statements that raster acquisition had not started and pixel-level findings were unverified are historical, not current. Use the 7 December 2026 closure report and release-candidate reproducibility SOP for current status.

**Project**: Syrian Nighttime Lights Monitoring  
**Phase**: Phase 2 Controlled Pilot Pipeline & Boundary Harmonization (Pre-Acquisition Stage)  
**Status**: Pre-Acquisition Audit Completed — Raster Acquisition Paused Awaiting User Authorization  
**Author**: Antigravity Geospatial Intelligence  
**Scope**: Calendar Year 2023 (12 Consecutive Months), All 14 Syrian Governorates  
**Date**: November 2026  

---

## 1. Executive Summary & Verification Boundary Notice

> [!IMPORTANT]
> **Strict Verification Notice**: In accordance with scientific integrity guidelines, this report explicitly separates verified administrative boundary and catalog metadata findings from empirical raster measurements. **All findings dependent on pixel-level raster data (e.g., clear-night counts, QA percentages, valid coverage, snow amplification factors, and indicator behavior) are classified as `NOT YET VERIFIED`**, because raw satellite granules have not yet been downloaded.

### Status Summary:
1. **Administrative Boundaries**: **COMPLETED & VERIFIED**. UN OCHA COD-AB Syria Version 02 (updated April 2024) was downloaded, checked in native `EPSG:4326`, and verified in projected Equal-Area (`EPSG:6933`) and UTM 37N (`EPSG:32637`). Exactly 14 governorates, zero overlaps ($0.00\ \text{m}^2$), zero gap with ADM0 ($0.00\ \text{m}^2$). Exported to `data/processed/boundaries/syria_adm.gpkg`.
2. **NASA Catalog Query**: **COMPLETED & VERIFIED**. Automated querying of the official NASA Common Metadata Repository (CMR) API confirmed that all 12 calendar months of 2023 (`A2023001` through `A2023335`) are cataloged in NASA Black Marble Collection 2.0 (`.002`). Exactly two 10° × 10° tiles (`h21v05` and `h22v05`) cover Syria for every month (24 granules, 2,795.30 MB).
3. **Pipeline Code**: **WRITTEN & LOGIC-TESTED**. Python scripts for resumable downloads, lossless horizontal mosaicing (`np.hstack`), QA bitmask decoding, area-aware zonal statistics, and mountain test zone extraction are staged in `scripts/`.
4. **Raster Acquisition**: **NOT YET STARTED (PAUSED)**. No satellite granules have been downloaded. No Earthdata tokens are requested or stored.

---

## 2. Answers to the 10 Evaluation Questions (Pre-Acquisition Audit)

### Question 1: Were all 12 months available in the catalog?
**VERIFIED (Catalog Presence Only)**. Querying the official NASA CMR API confirmed that all 12 months of 2023 are present in the Collection 2.0 archive:
- `A2023001` (Jan), `A2023032` (Feb), `A2023060` (Mar), `A2023091` (Apr), `A2023121` (May), `A2023152` (Jun), `A2023182` (Jul), `A2023213` (Aug), `A2023244` (Sep), `A2023274` (Oct), `A2023305` (Nov), `A2023335` (Dec).

### Question 2: Were all required tiles available in the catalog?
**VERIFIED (Catalog Presence Only)**. Both required 10° × 10° tiles—**`h21v05`** and **`h22v05`**—are cataloged for all 12 months (24 granules total).

### Question 3: Was complete Syrian geographic coverage achieved?
**VERIFIED (Spatial Geometry Only)**. The geographic bounding box of Tile `h21v05` ($[30^\circ\text{E}, 40^\circ\text{E}] \times [30^\circ\text{N}, 40^\circ\text{N}]$) and Tile `h22v05` ($[40^\circ\text{E}, 50^\circ\text{E}] \times [30^\circ\text{N}, 40^\circ\text{N}]$) completely encapsulates Syria's national bounding box ($[35.61^\circ\text{E}, 42.39^\circ\text{E}] \times [32.32^\circ\text{N}, 37.32^\circ\text{N}]$). Physical ground coverage within the rasters is `NOT YET VERIFIED` until granules are downloaded and unmasked.

### Question 4: Were all 14 governorates validated?
**VERIFIED (Vector Topology Audit Completed)**. The official UN OCHA COD-AB dataset was audited in both native `EPSG:4326` and projected equal-area `EPSG:6933`:
- Exactly 14 governorates verified with official P-codes (`SY01`–`SY14`) and Arabic/English names.
- All 14 geometries are strictly valid (`is_valid = True`).
- Zero polygon overlaps ($0.00\ \text{m}^2$).
- Zero gap with national ADM0 boundary ($0.00\ \text{m}^2$).

### Question 5: How many valid observations were available by governorate and month?
**NOT YET VERIFIED**. Observation counts cannot be determined from catalog records or inferred from QA classes. The official `AllAngle_Composite_Snow_Free_Num` layer must be downloaded and read directly to measure actual clear-sky overpass counts per pixel.

### Question 6: How much data was excluded as poor quality, gap-filled, or missing?
**NOT YET VERIFIED**. Pixel classification into Good (`QA=0`), Poor (`QA=1`), Gap-Filled (`QA=2`), and Fill (`QA=255`) requires inspecting the actual `AllAngle_Composite_Snow_Free_Quality` layer after acquisition.

### Question 7: Did snow produce measurable differences?
**NOT YET VERIFIED**. Four mountain test areas have been defined (Mount Hermon, Anti-Lebanon, Coastal Range, Jabal al-Druze), but empirical comparisons between `AllAngle_Composite_Snow_Free` and `AllAngle_Composite_Snow_Covered` cannot be made until rasters are acquired.

### Question 8: Which indicators behaved reliably?
**NOT YET VERIFIED**. The mathematical formulations and code have been staged, but indicator behavior and sensitivity across Syrian terrain cannot be evaluated until real raster values are ingested.

### Question 9: What problems were discovered?
1. **Catalog vs. Download Authentication**: NASA CMR API metadata search is unauthenticated, but downloading the binary HDF5 granules from LAADS DAAC requires an authorized Earthdata Login Bearer Token.
2. **Resumable Download Requirement**: Granules average ~116.5 MB each (~2.8 GB total); downloads must support HTTP Range requests and `.part` file staging to prevent network interruption corruption.
3. **Unit & Dimensional Ambiguity in Radiant Intensity**: Directional Radiant Intensity involves directional flux per steradian; it has been excluded from pilot candidate indicators pending independent dimensional verification.

### Question 10: Is the pipeline reproducible and ready for expansion?
**NOT YET EXPANSION-READY**. While boundary harmonization and catalog checks are completed and scripts are prepared, the pipeline cannot be declared reproducible or ready for expansion until it has executed end-to-end on real satellite data and its outputs are audited.

---

## 3. Pilot Candidate Indicators (Status Table)

| Indicator Name | Mathematical Definition | Candidate Status | Pre-Acquisition Governance Rule |
| :--- | :--- | :---: | :--- |
| **Mean Observed Radiance** | $\frac{1}{N_{\text{good}}} \sum_{\text{good}} R_i$ | **PILOT CANDIDATE** | Strictly QA=0. Excludes QA=2 (Gap-Filled). Values preserved with coverage flags. |
| **Median Observed Radiance** | $\text{median}(\{R_i \mid \text{good}\})$ | **PILOT CANDIDATE** | Strictly QA=0. Values preserved with coverage flags. |
| **Area-Weighted Mean Radiance** | $\frac{\sum_{\text{good}} R_i A_i}{\sum_{\text{good}} A_i}$ | **PILOT CANDIDATE** | Strictly QA=0. Accounts for latitude-dependent cell area. |
| **Percentage of Illuminated Pixels ($\text{PIP}$)** | $\frac{\sum \mathbb{I}(R_i > T)}{N_{\text{good}}} \times 100\%$ | **PILOT CANDIDATE** | Baseline threshold $T = 1.0\ \text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$; sensitivity tested at 0.5, 1.5, 2.0 nW. |
| **Valid Observation Coverage ($\text{VOP}$)** | $\frac{A_{\text{good}}}{A_{\text{total}}} \times 100\%$ | **PILOT CANDIDATE** | Area-based percentage. Parameterized tiers: Tier 1 ($\ge 85\%$), Tier 2 ($70-85\%$), Tier 3 ($50-70\%$), Tier 4 ($<50\%$). |
| **Gap-Filled Fraction ($\text{GFP}$)** | $\frac{A_{\text{gap}}}{A_{\text{total}}} \times 100\%$ | **PILOT CANDIDATE** | Area-based percentage measuring proportion of governorate infilled by NASA models. |
| **Month-over-Month Change ($\Delta\text{MoM}, \%\text{MoM}$)** | $\overline{R}_t - \overline{R}_{t-1}$ | **PILOT CANDIDATE** | Evaluated alongside coverage flags. Percentage returns NULL if reference $\le 0$. |
| **Directional Radiant Intensity** | $\sum R_i A_i \cdot 10^{-5}$ | **EXCLUDED FROM PILOT** | Excluded pending independent dimensional analysis and unit validation. |
| **Total Hemispheric Radiant Flux** | $\pi \cdot 10^{-5} \sum R_i A_i$ | **EXCLUDED FROM PILOT** | Excluded; unproven Lambertian assumption. |
| **Year-over-Year Change ($\text{YoY}$)** | $\overline{R}_{2023} - \overline{R}_{2022}$ | **NULL (Out of Scope)** | Single-year pilot; 2022 baseline is not ingested. |
| **Climatological $Z$-Score** | $\frac{\overline{R} - \mu}{\sigma}$ | **NULL (Out of Scope)** | Single-year pilot; multi-year baseline not ingested. |

---

## 4. Mountain Snow Test Areas (Definition Only — Empirical Results Pending)

Four high-elevation test polygons were defined in `data/processed/boundaries/mountain_test_zones.geojson`:
1. **Mount Hermon (*Jabal al-Shaykh*)**: Lon $[35.75^\circ\text{E}, 36.00^\circ\text{E}]$, Lat $[33.25^\circ\text{N}, 33.50^\circ\text{N}]$ ($2,000 - 2,814\ \text{m}$).
2. **Anti-Lebanon Crest**: Lon $[36.05^\circ\text{E}, 36.35^\circ\text{E}]$, Lat $[33.60^\circ\text{N}, 34.10^\circ\text{N}]$ ($1,800 - 2,400\ \text{m}$).
3. **Syrian Coastal Range (*Jabal al-Ansariyya*)**: Lon $[35.95^\circ\text{E}, 36.30^\circ\text{E}]$, Lat $[35.10^\circ\text{N}, 35.65^\circ\text{N}]$ ($1,200 - 1,560\ \text{m}$).
4. **Jabal al-Druze**: Lon $[36.60^\circ\text{E}, 36.90^\circ\text{E}]$, Lat $[32.55^\circ\text{N}, 32.85^\circ\text{N}]$ ($1,400 - 1,803\ \text{m}$).

*Official Layer Purpose*:
- `AllAngle_Composite_Snow_Free`: Aggregates observations from clear passes on nights when the ground was classified as **snow-free**.
- `AllAngle_Composite_Snow_Covered`: Aggregates observations from clear passes on nights when **ground snow was present**.
- *Empirical differences between these layers across the test areas remain `NOT YET VERIFIED` until raster download.*

---

## 5. Official SDS & QA Verification (NASA Black Marble VNP46A3 Collection 2.0)

### Official Documentation Provenance
- **Direct Official NASA User Guide URL**: [`https://viirsland.gsfc.nasa.gov/PDF/BlackMarbleUserGuide_Collection2.0.pdf`](https://viirsland.gsfc.nasa.gov/PDF/BlackMarbleUserGuide_Collection2.0.pdf)
- **Document Version**: *Black Marble User Guide (Collection 2.0 / VNP46 Version 1.3)*
- **Authors**: Zhuosen Wang, Miguel O. Román, Virginia L. Kalb, et al., NASA Goddard Space Flight Center (GSFC) Terrestrial Information Systems Laboratory.
- **Publication Date**: October 2024.
- **Table 11 Citation**: Printed page **15** (PDF page 18), "*Table 11: Scientific datasets included in VNP46A3/A4 (VJ146A3/A4) NTL composite products*".
- **Table 12 Citation**: Printed page **24** (PDF page 27), "*Table 12: Values of the Quality Flag in VNP46A3/A4 (VJ146A3/A4) product*".
- **Appendix C Citation**: Printed pages 31–36, "*Appendix C: Global and Granule Attributes and Metadata for VNP46 Collection 2.0 Products*".

### Exact SDS Metadata Entries (Table 11 & Table 12)

| Science Data Set (SDS) Name | Data Type & Dimensions | Fill Value | Valid Range | Scale & Offset | Units | Official Specification & Encoding | Documentation Reference |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `AllAngle_Composite_Snow_Free` | `float` (`float32`)<br>($2400 	imes 2400$) | `-999.9` | N/A | Scale: `1.0`<br>Offset: `0.0` | $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$ | Mean composite radiance across all viewing zenith angles for passes under snow-free ground conditions. Radiance values are already floating point; scale is 1.0. | User Guide Col 2.0, Table 11, p. 15 |
| `AllAngle_Composite_Snow_Covered` | `float` (`float32`)<br>($2400 	imes 2400$) | `-999.9` | N/A | Scale: `1.0`<br>Offset: `0.0` | $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$ | Mean composite radiance across all viewing zenith angles for passes where ground snow was detected. | User Guide Col 2.0, Table 11, p. 15 |
| `AllAngle_Composite_Snow_Free_Quality` | `ubyte` (`uint8`)<br>($2400 	imes 2400$) | `255` | $0 - 2$ | Scale: `None`<br>Offset: `None` | Unitless / Class Flag | Exact official QA definitions (Table 12):<br>• `0`: **Good quality; more than 3 observations used in the composite**<br>• `1`: **Poor quality; 3 or fewer observations used**<br>• `2`: **Gap-filled using historical data**<br>• `255`: **Fill value**. | User Guide Col 2.0, Table 12, p. 24 |
| `AllAngle_Composite_Snow_Covered_Quality` | `ubyte` (`uint8`)<br>($2400 	imes 2400$) | `255` | $0 - 2$ | Scale: `None`<br>Offset: `None` | Unitless / Class Flag | Exact official QA definitions identical to Snow-Free (`0` = Good quality, `1` = Poor quality, `2` = Gap-filled, `255` = Fill value). | User Guide Col 2.0, Table 12, p. 24 |
| `AllAngle_Composite_Snow_Free_Num` | `ushort` (`uint16`)<br>($2400 	imes 2400$) | `65535` | $0 - 65534$ | Scale: `None`<br>Offset: `None` | Counts | Exact official definition: **"the number of observations of the temporal radiance composite."** Raw values are preserved as recorded; FillValue is 65535. | User Guide Col 2.0, Table 11, p. 15 |
| `AllAngle_Composite_Snow_Covered_Num` | `ushort` (`uint16`)<br>($2400 	imes 2400$) | `65535` | $0 - 65534$ | Scale: `None`<br>Offset: `None` | Counts | The number of observations of the temporal snow-covered radiance composite. FillValue is 65535. | User Guide Col 2.0, Table 11, p. 15 |
| `Land_Water_Mask` | `ubyte` (`uint8`)<br>($2400 	imes 2400$) | `255` | $0 - 5$ | Scale: `None`<br>Offset: `None` | Class Flag | Authoritative surface type flag:<br>• `0`: Land & Desert<br>• `1`: Land no Desert<br>• `2`: Inland Water<br>• `3`: Sea Water<br>• `5`: Coastal<br>• `255`: Fill value | User Guide Col 2.0, Table 11, p. 15 |

---

## 6. Downloader Integrity & Resilience Audit

The acquisition module [`scripts/download_pilot_granules.py`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/scripts/download_pilot_granules.py) and test suite [`scripts/test_downloader_integrity.py`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/scripts/test_downloader_integrity.py) were reviewed and validated against all edge cases:

1. **HTTP 206 Partial Content & Range Validation**:
   - Parses `Content-Range: bytes <start>-<end>/<total>` using regex.
   - Strictly verifies that `<start>` equals the requested `resume_byte_pos`.
   - Validates that returned range length (`<end> - <start> + 1`) matches the received byte stream.
   - Rejects mismatched or malformed ranges immediately without appending to `.part`.
2. **HTTP 200 When Range Request is Ignored**:
   - If a server responds with `HTTP 200 OK` after a Range request, the downloader restarts from byte zero with write mode `'wb'`.
   - **Never appends** a full HTTP 200 stream to an existing partial file.
3. **Full HDF5 Structural Integrity Verification**:
   - Executed before promoting any `.part` file to `.h5` (in `verify_hdf5_granule`):
     * Checks file size against expected catalog metadata.
     * Checks magic binary HDF5 header (`\x89HDF\r\n\x1a\n`).
     * Opens the file with `h5py` and inspects dataset hierarchy.
     * Confirms that required SDS layers exist for both Snow-Free and Snow-Covered suites (`AllAngle_Composite_Snow_Free`, `Quality`, `Num`, `AllAngle_Composite_Snow_Covered`, `Quality`, `Num`, `Land_Water_Mask`).
     * Confirms that dataset dimensions are strictly 2D $(2400 \times 2400)$ and data types match official specs (`float32`, `uint8`, `uint16`).
   - If HDF5 verification fails, raises `ValueError`, preserves `.part` file untouched for diagnostic inspection, and **does not promote** it.
4. **HTTP 416 Range Not Satisfiable**:
   - Does NOT promote based only on size and magic signature.
   - Executes the exact same full HDF5 structural audit (`verify_hdf5_granule`).
   - If structural checks pass, promotes to final destination; if checks fail, raises `RuntimeError` and preserves `.part`.
5. **Existing Valid Destination Files**: Checked prior to issuing network requests. If the destination `.h5` file exists, matches expected catalog file size, and passes full HDF5 verification, it is preserved and skipped (`SKIPPED_EXISTING`).

4. **Complete HDF5 Attribute Metadata Validation**:
   - Explicitly distinguishes between **mandatory** and **optional** metadata attributes per official User Guide Table 11:
     * **Mandatory Attributes** (strictly enforced):
       - Radiance layers (`AllAngle_Composite_Snow_Free` & `Snow_Covered`): `_FillValue` (`-999.9`), `scale_factor` (`1.0`), `add_offset` (`0.0`), `units` (semantic radiance check).
       - Quality layers (`_Quality`): `_FillValue` (`255`).
       - Observation count layers (`_Num`): `_FillValue` (`65535`).
       - Surface mask (`Land_Water_Mask`): `_FillValue` (`255`).
     * **Optional Attributes** (validated if present; malformed values strictly rejected):
       - Quality layers: `valid_range` (must match `[0, 2]`), `units` (string type).
       - Observation count layers: `valid_range` (must match `[0, 65534]`), `units` (string type).
       - Radiance layers: `valid_range` (Table 11 documents `None`; no undocumented range is mandated. If present, must be numeric 2-tuple `[min, max]`).
   - **Semantic Radiance Unit Validation**: Verifies that unit strings semantically satisfy the physical dimensions of spectral radiance $\text{Power} / (\text{Area} \cdot \text{Solid Angle}) \rightarrow \text{nW} / (\text{cm}^2 \cdot \text{sr})$ (accepting `nW/(cm^2*sr)`, `nW*cm^-2*sr^-1`, `nW cm-2 sr-1`), and rejects incomplete units (e.g. `nW/cm^2`, `W/m^2`, `arbitrary`).
   - *Note on Acquisition Status*: Granule metadata rules are derived strictly from the official NASA User Guide. Actual on-disk granule metadata has not yet been verified because zero real granules have been downloaded.

**Unit Test Results (`scripts/test_downloader_integrity.py`)**:
```text
Ran 12 tests in 12.067s
OK
1. test_existing_valid_file_never_overwritten: PASS
2. test_hdf5_attribute_validation_malformed_rejection: PASS
3. test_hdf5_attribute_validation_success: PASS
4. test_hdf5_inverted_or_degenerate_valid_range_rejection: PASS
5. test_hdf5_malformed_units_and_metadata_rejection: PASS
6. test_hdf5_mandatory_vs_optional_attributes: PASS
7. test_http_200_range_ignored_overwrites_part: PASS
8. test_http_206_mismatched_content_range_rejected: PASS
9. test_http_206_valid_content_range: PASS
10. test_http_416_invalid_part_raises_and_preserves_part: PASS
11. test_http_416_valid_part_promoted_after_full_hdf5_check: PASS
12. test_missing_snow_covered_datasets_fails_and_preserves_part: PASS
```

---

## 7. Fill-Value Classification, Boundary Intersection & Observation Semantics

### A. Observation-Count Metric Definition
- **Renamed Metric**: `mean_num_observations_good_pixels` (formerly `actual_avg_observations`).
- **Official Meaning**: Arithmetic mean of `_Num` ("the number of observations of the temporal radiance composite") strictly among pixels classified as **Good quality (`QA=0`)** within the governorate. Fill values (`65535`) are excluded from calculation.
- **Statistical Distribution**: Reported alongside the mean to describe the per-pixel distribution rather than assuming uniform coverage:
  - `median_num_observations_good_pixels`
  - `min_num_observations_good_pixels`
  - `max_num_observations_good_pixels`
  - `q25_num_observations_good_pixels` (25th percentile)
  - `q75_num_observations_good_pixels` (75th percentile)

### B. Decoupled Surface Classification & Known Land Denominators
Geophysical surface type (`Land_Water_Mask`) and temporal retrieval quality (`Quality`) represent two completely independent orthogonal dimensions:

1. **Independent Surface Classification (Table 11, p. 15)**:
   - **Known Land**: Classes `0` (Land & Desert), `1` (Land no Desert). Forms the strict primary terrestrial denominator.
   - **Permanent Water**: Classes `2` (Inland Water), `3` (Sea Water).
     * Excluded from known land and from primary observed radiance across all QA values (QA=0, 1, 2, 255).
   - **Coastal Mixed**: Class `5` (Coastal transition). Kept strictly separate from permanent water and known land.
   - **Unknown Surface**: Class `255` or unrecognized classes. Excluded from primary known-land denominator.

2. **Orthogonal Cross-Tabulation Matrix**:
   Every pixel in the governorate is mapped onto a 2D cross-tabulation matrix:
   $$\mathbf{M}_{s, q} = \sum_{p \in \text{poly}} \mathbf{1}(S_p = s \land Q_p = q)$$
   Evaluating counts and authalic areas for all combinations $(s, q)$ where $s \in \{\text{Known Land}, \text{Permanent Water}, \text{Coastal Mixed}, \text{Unknown Surface}\}$ and $q \in \{\text{Good (0)}, \text{Poor (1)}, \text{Gap-Filled (2)}, \text{Fill (255)}\}$.

3. **Strict Denominators & Coverage Metrics**:
   - **Total Governorate Geographic Area**:
     $$A_{\text{total\_polygon}} = A_{\text{known\_land}} + A_{\text{water}} + A_{\text{coastal\_mixed}} + A_{\text{unknown\_surface}}$$
   - **Known Land Area (Primary Terrestrial Denominator)**:
     $$A_{\text{known\_land}} = \sum_q A_{\text{land}, q}$$
     *Primary land coverage indicators are computed strictly against $A_{\text{known\_land}}$:*
     $$\text{VOP}_{\text{known\_land}} (\%) = \frac{A_{\text{land, good}}}{A_{\text{known\_land}}} \times 100$$
     $$\text{GFP}_{\text{known\_land}} (\%) = \frac{A_{\text{land, gap}}}{A_{\text{known\_land}}} \times 100$$
   - **Unknown Surface Metrics (Reported Separately)**:
     $$A_{\text{unknown\_surface}} = \sum_q A_{\text{unknown}, q} \quad \text{and} \quad P_{\text{unknown}} (\%) = \frac{A_{\text{unknown\_surface}}}{A_{\text{total\_polygon}}} \times 100$$
   - **Broader Terrestrial Denominator (Documented Explicitly)**:
     $$A_{\text{broad\_terrestrial}} = A_{\text{known\_land}} + A_{\text{unknown\_surface}}$$
     $$\text{VOP}_{\text{broad\_terrestrial}} (\%) = \frac{A_{\text{land, good}}}{A_{\text{broad\_terrestrial}}} \times 100$$
   - **Primary Observed Radiance**: Calculated strictly on confirmed Good-Quality Known Land ($S \in \text{Known Land} \land Q = 0$). Neither water, coastal, nor unknown surface is included.

### C. Pixel-Area Calculation & Resolution Physics
- **Nominal Resolution**: A $10^\circ \times 10^\circ$ tile with $2400 \times 2400$ pixels has an exact angular resolution of:
  $$\Delta\lambda = \Delta\phi = \frac{10^\circ}{2400} = \frac{1}{240}^\circ = 15'' = 7.2722 \times 10^{-5}\ \text{rad}$$
- **Authalic Surface Area Formula**: Evaluated on the WGS84 authalic sphere ($R = 6371008.8\ \text{m}$):
  $$A(\phi) = R^2 \cdot \Delta\lambda \cdot (\sin\phi_{\text{north}} - \sin\phi_{\text{south}})$$
- **Corrected Pixel Areas Across Syria**:
  - Northern Syrian border ($37.0^\circ\text{N}$): **$0.1714\ \text{km}^2$** ($171,434\ \text{m}^2$)
  - Southern Syrian border ($32.5^\circ\text{N}$): **$0.1810\ \text{km}^2$** ($181,041\ \text{m}^2$)
  *(The earlier preliminary text reference claiming ~0.70–0.76 $\text{km}^2$ was an arithmetic typographical artifact and has been eliminated).*

### D. Boundary Discretization Reconciliation vs. Footprint Gaps
The pipeline explicitly calculates the geometric polygon intersection with the raster mosaic footprint rather than hardcoding gap values:
1. **Vector Polygon Area ($A_{\text{vector}}$)**: Metric polygon area from UN OCHA COD-AB Syria ADM1 projected to Equal-Area CRS (EPSG:6933).
2. **Raster Selected Area ($A_{\text{raster}}$)**: Discrete sum of authalic areas for all grid cells whose centroids fall within the governorate polygon.
3. **Signed Boundary Discretization Difference ($\Delta A_{\text{boundary}}$)**:
   $$\Delta A = A_{\text{raster}} - A_{\text{vector}} \quad \text{and} \quad \Delta A\ (\%) = \frac{A_{\text{raster}} - A_{\text{vector}}}{A_{\text{vector}}} \times 100$$
   *This is a known geometric discretization artifact of centroid rasterization, NOT missing satellite data.*
4. **Genuine Satellite Footprint Gap ($A_{\text{genuine\_footprint\_gap}}$)**:
   - Calculated via Shapely geometric difference: $\text{geom}_{\text{outside}} = \text{poly}_{\text{eq}} \setminus \text{footprint}_{\text{eq}}$.
   - For Syria within the $30^\circ\text{E} - 50^\circ\text{E}$ and $30^\circ\text{N} - 40^\circ\text{N}$ tile domain (tiles `h21v05` and `h22v05`), the genuine satellite footprint gap evaluates dynamically to **$0.00\ \text{km}^2$ ($0.0\%$)**.
   - If a polygon partially extends outside the raster footprint, the non-zero metric area outside is reported as `genuine_footprint_gap_sqkm`, completely distinct from boundary discretization difference.

**Unit Test Results (`scripts/test_downloader_integrity.py` & `scripts/test_indicators_semantics.py`)**:
```text
Ran 26 tests in 12.135s (100% Passed)
OK
1. test_boundary_discretization_vs_footprint_gap: PASS
2. test_collection2_radiance_and_qa_semantics: PASS
3. test_footprint_calculation_failure_returns_none: PASS
4. test_mosaic_internal_tile_gap_detection: PASS
5. test_pixel_area_calculation_representative_latitudes: PASS
6. test_polygon_partially_outside_raster_footprint: PASS
7. test_qa_fill_vs_radiance_fill_separation: PASS
8. test_unexpected_qa_values_tracking: PASS
9. test_unknown_surface_with_valid_qa_values: PASS
10. test_water_and_coastal_pixels_across_all_qa_classes: PASS
11. test_zonal_indicators_fallback_without_mask: PASS
```

---

## 8. Artifact Manifest

- **Boundary GeoPackage**: [`data/processed/boundaries/syria_adm.gpkg`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/data/processed/boundaries/syria_adm.gpkg)
- **Boundary Manifest**: [`data/processed/boundaries/boundary_manifest.json`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/data/processed/boundaries/boundary_manifest.json)
- **Mountain Test Areas**: [`data/processed/boundaries/mountain_test_zones.geojson`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/data/processed/boundaries/mountain_test_zones.geojson)
- **Catalog Inventory (JSON)**: [`data/processed/acquisition_inventory_2023.json`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/data/processed/acquisition_inventory_2023.json)
- **Catalog Inventory (CSV)**: [`data/processed/acquisition_inventory_2023.csv`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/data/processed/acquisition_inventory_2023.csv)
- **Downloader Script**: [`scripts/download_pilot_granules.py`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/scripts/download_pilot_granules.py)
- **Downloader Test Suite**: [`scripts/test_downloader_integrity.py`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/scripts/test_downloader_integrity.py)
- **Pipeline Script**: [`scripts/process_pilot_pipeline.py`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/scripts/process_pilot_pipeline.py)
- **Semantics Test Suite**: [`scripts/test_indicators_semantics.py`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/scripts/test_indicators_semantics.py)
- **Boundary Validation Script**: [`scripts/validate_boundaries.py`](file:///c:/Users/fahad/OneDrive/Desktop/Syrian%20Nighttime%20Lights%20Monitoring/scripts/validate_boundaries.py)
