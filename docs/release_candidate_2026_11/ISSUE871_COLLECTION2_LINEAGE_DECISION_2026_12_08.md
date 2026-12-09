# SNPP Issue 871 and Collection 2 lineage decision ? 8 December 2026

## Decision

The project's August and September 2024 monthly SNPP VNP46A3 files are already **Black Marble Collection 2.0** products (`VersionID=002`, `PGE556`, `PGEVersion=2.0.5`, `AlgorithmVersion=NPP_PR46A3 2.0.0`, `ProcessingCenter=LandSIPS`). The local August files have the same complete filenames and production timestamps as the LAADS ArchiveSet 5200 entries. No blanket Collection 2 download or replacement is required for this check.

The Issue 871 upstream daily A1-to-SDR provenance is resolved for the 92 current CMR A1 granules found (92/94 possible tile/date records) and 210 unique linked VNP02DNB SDR granules. However, the family-level LUT split must be described precisely: the 146 SDRs from 2024-08-13 through 2024-09-12 do **not** carry one uniform v3.1.0.35 LUT. Each records three families at `v3.1.0.35_20240809` (CAL_STATIC, CAL_RSB_DYNAMIC, CMN) and two at `v3.1.0.37_20240709` (CAL_DNB_DYNAMIC, CAL_STRAYLIGHT_DYNAMIC). The 64 SDRs from 2024-09-13 through 2024-09-28 record all five families at `v3.1.0.36_20240913`. All 210 SDR DAS snapshot SHA-256 values verify.

**Release disposition remains `PARTIALLY_COMPLETE`.** This establishes the exact LUT filenames declared by the SDR granules linked from the current daily A1 products. It does not establish that the mixed v3.1.0.35/v3.1.0.37 family set fully corrected the Issue 871 calibration error, nor quantify its impact on Syria monthly radiance. NASA's public Issue 871 page still has status `Note` and does not publish closure confirmation. No correction factor is justified.

## Evidence

### 1. Collection 2 status of the local monthly A3 files

The local August 2024 A3 files are:

- `VNP46A3.A2024214.h21v05.002.2025119201530.h5`
- `VNP46A3.A2024214.h22v05.002.2025119201559.h5`

Their global metadata report VersionID/ProcessVersion `002`, PGE556 2.0.5, AlgorithmVersion `NPP_PR46A3 2.0.0`, LandSIPS, and ProductionTime 2025-04-29. The LAADS ArchiveSet 5200 directory for 2024/214 lists those same filenames and production timestamps for h21v05 and h22v05. LAADS product documentation identifies ArchiveSet 5200 as Collection 2.0 and PGE556 for VNP46A3.

### 2. Direct daily A1 input lineage

The existing metadata-only audit covers 92 current A1 granules (46 dates, 2 tiles) out of 94 possible records. Their InputPointer attributes resolve to 336 SDR references and 210 unique VNP02DNB granules. All 210 SDR DAS snapshots and all 92 A1 DAS snapshots were hash-verified in the source audit. The 146/64 cohort split is date-contiguous: 146 SDRs across 31 observed dates from August 13 through September 12; 64 SDRs across 15 observed dates from September 13 through September 28. No observed date mixes the two family-version combinations.

The correct family interpretation is:

| SDR cohort | Unique SDRs | CAL_STATIC | CAL_RSB_DYNAMIC | CAL_DNB_DYNAMIC | CAL_STRAYLIGHT_DYNAMIC | CMN |
|---|---:|---|---|---|---|---|
| 2024-08-13 to 2024-09-12 | 146 | v3.1.0.35 | v3.1.0.35 | v3.1.0.37 | v3.1.0.37 | v3.1.0.35 |
| 2024-09-13 to 2024-09-28 | 64 | v3.1.0.36 | v3.1.0.36 | v3.1.0.36 | v3.1.0.36 | v3.1.0.36 |

Therefore, the earlier shorthand ?146 old-LUT SDRs? is imprecise. The 146 count refers to SDR granules containing three v3.1.0.35 family references, while the DNB dynamic and straylight families are already v3.1.0.37. The later 64-granule cohort is uniform v3.1.0.36 across all five families. The 438/320/292 totals in the audit summary are family-level filename-reference counts, not counts of unique SDRs.

### 3. Link from monthly A3 to daily A1/A2 inputs

The local August monthly A3 files each list 31 A1 and 31 A2 daily inputs. For each tile, the 19 A1 inputs within the Issue 871 window (August 13?31) match the daily A1 crosswalk exactly. The other 12 A1 inputs predate the issue window.

The local September monthly A3 files each list 29 A1 and 28 A2 daily inputs. For each tile, 27 A1 inputs within the Issue 871 window (September 1?28, excluding September 26) match the daily A1 crosswalk; two additional A1 inputs are outside that issue window. The A3 files therefore demonstrate that the monthly products consume the daily A1/A2 streams, consistent with the Collection 2.0 User Guide. The A2 daily InputPointer/LUT lineage itself remains unverified because the A2 DAS retrieval path in the earlier audit redirected to Earthdata Login.

### 4. What is and is not resolved

- Resolved: the local monthly A3 products are Collection 2.0; the current A1 SDR InputPointer chain and exact LUT family filenames are reconciled for 92/94 possible records; all 210 SDR DAS hashes verify; A3 monthly pointers connect to the A1/A2 daily product families.
- Not resolved: whether the v3.1.0.35/v3.1.0.37 mixed family set fully removes the Issue 871 radiometric defect; exact A2 upstream SDR/LUT lineage; byte-level confirmation of any payload replacement under an unchanged CMR concept; causal explanation of the 29-month NOAA-20/Suomi-NPP Syria bias.
- No new science payloads downloaded; no raw or production data modified; no radiance correction applied.

## Reproduction artifacts

- `data/readiness/project_closure_2026_11/snpp_issue871_daily_lut_full_crosswalk_2026_12_07/daily_a1_inputpointer_crosswalk.csv`
- `data/readiness/project_closure_2026_11/snpp_issue871_daily_lut_full_crosswalk_2026_12_07/dnb_sdr_lut_crosswalk.csv`
- `data/raw/rasters/VNP46A3.A2024214.h21v05.002.2025119201530.h5`
- `data/raw/rasters/VNP46A3.A2024214.h22v05.002.2025119201559.h5`
- `data/raw/rasters/VNP46A3.A2024245.h21v05.002.2025139151955.h5`
- `data/raw/rasters/VNP46A3.A2024245.h22v05.002.2025139152020.h5`

## External references

- NASA LDOPE Issue 871: https://landweb.modaps.eosdis.nasa.gov/displayissue?id=871
- LAADS VNP46A3 product/ArchiveSet 5200 metadata: https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VNP46A3/
- LAADS August 2024 Collection 2 archive directory: https://ladsweb.modaps.eosdis.nasa.gov/archive/allData/5200/VNP46A3/2024/214/
- NASA Black Marble Collection 2.0 User Guide: https://landweb.modaps.eosdis.nasa.gov/data/userguide/BlackMarbleUserGuide_Collection2.0_20241203.pdf
- NASA LDOPE announcement of completed SNPP/JPSS-1 Collection 2 reprocessing (2026-08-07): https://landweb.modaps.eosdis.nasa.gov/news
