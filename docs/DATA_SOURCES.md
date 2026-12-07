# Satellite Data Sources & Technical Audit (Phase 2 Revision)
## Syrian Nighttime Lights Monitoring

> **Historical source specification notes — current scope and interpretation are governed by the release-candidate documentation.** The local archive is 29 monthly pairs (January 2023–May 2025), not the full 2012–present mission record. Correction (2026-11-25): Collection 2.0 defines QA=0 Good quality, QA=1 Poor quality, QA=2 Gap filled, QA=255 Fill; Num is a separate observation-count field. The 3,705 Snow-Free QA=1/Num>3 values are a descriptive cross-tab, not a conflict. See `docs/release_candidate_2026_11/DATA_QUALITY.md`.

This document provides a technical audit of satellite nighttime lights (NTL) datasets for Syria, updated following the Phase 2 pre-acquisition review.

---

## 1. NASA Black Marble (VNP46A3 Collection 2.0) Official Metadata Specifications

### 1.1 Product Identification & Provenance
- **Product Short Name**: `VNP46A3`
- **Long Name**: VIIRS/NPP Lunar BRDF-Adjusted Nighttime Lights Monthly L3 Global 15 arc-second Linear Lat Lon Grid
- **Collection Version**: `002` (Collection 2.0, reprocessed 2024–2025)
- **Sensor Instrument**: Visible Infrared Imaging Radiometer Suite (VIIRS) Day/Night Band (DNB)
- **Host Satellite Platform**: Suomi National Polar-orbiting Partnership (Suomi-NPP)
- **Archive Agency**: NASA Level-1 and Atmosphere Archive and Distribution System Distributed Active Archive Center (LAADS DAAC)
- **Spatial Resolution**: 15 arc-seconds (~500 m at equator; ~410 m × ~463 m at 35°N)
- **Coordinate Reference System**: Geographic Linear Latitude/Longitude (Plate Carrée), WGS 84 datum (`EPSG:4326`)
- **Tiling Grid**: Global 10° × 10° non-overlapping equal-angle land tiles ($2,400 \times 2,400$ grid cells per tile)
- **Syria Tile Identifiers**: **`h21v05`** and **`h22v05`**
- **File Format**: Hierarchical Data Format Earth Observing System Version 5 (HDF-EOS5, `.h5`)

### 1.2 Official Science Data Sets (SDS) & Layer Encoding
According to Table 11 of the *NASA Black Marble User Guide (Collection 2.0)*, VNP46A3 contains 28 internal SDS layers organized by viewing geometry and snow cover status.

The four operational datasets targeted for this project are:

| SDS Layer Name | Data Type | Units / Range | Scale Factor | Fill Value | Semantic Definition |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`AllAngle_Composite_Snow_Free`** | `Float32` | $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$ | `1.0` | `-999.9` | Monthly temporal radiance composite for all viewing angles during **snow-free** periods; NASA specifies valid values `>= 0.0`. |
| **`AllAngle_Composite_Snow_Free_Quality`** | `UInt8` | `[0, 255]` | None | `255` | Pixel-level quality flag associated with the snow-free composite. |
| **`AllAngle_Composite_Snow_Free_Num`** | `UInt16` | Count `[0, 65534]` | None | `65535` | Product-provided observation-count field associated with the monthly composite; treat it independently and do not interpret it as a cloud-free-night count without additional product-specific evidence. |
| **`AllAngle_Composite_Snow_Covered`** | `Float32` | $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$ | `1.0` | `-999.9` | Monthly temporal radiance composite for all viewing angles during **snow-covered** periods; NASA specifies valid values `>= 0.0`. |

### 1.3 Quality Assessment (QA) Layer Semantics & Encoding
The `AllAngle_Composite_Snow_Free_Quality` layer encodes pixel reliability using four discrete values:

- **`0 = Good Quality`**: The monthly Snow-Free composite is assigned the Good-quality QA class.
- **`1 = Poor Quality`**: The monthly Snow-Free composite is assigned the Poor-quality QA class. This is a quality category, not a statement that Num is three or fewer.
- **`2 = Gap Filled`**: The monthly composite is assigned the gap-filled QA class.
- **`255 = Fill Value`**: Fill or missing QA value.

The 29-month local raw-HDF5 audit found 3,705 Snow-Free QA=1 pixels with Num>3 (22.61% of QA=1 valid-radiance pixels). Under the Collection 2.0 definitions this is a descriptive cross-tab: QA=1 denotes Poor quality and Num is a separate observation count. Preserve both fields as stored; do not infer one from the other or silently recode either layer. See `docs/release_candidate_2026_11/DATA_QUALITY.md`.

> [!CRITICAL]
> **Observation Count Independence**: QA classes describe composite quality, not the number of observations. To measure actual observation counts, the system **must read the `AllAngle_Composite_Snow_Free_Num` layer directly**. Observation counts must never be inferred from QA classes.

---

## 2. 2023 Pilot Granule Catalog Metadata (Verified via NASA CMR API)

All 24 pilot granules for calendar year 2023 were verified in the NASA Common Metadata Repository catalog:

| Month | Tile | Granule Filename | Size (MB) | Direct LAADS DAAC Download URL |
| :---: | :---: | :--- | :---: | :--- |
| **2023-01** | `h21v05` | `VNP46A3.A2023001.h21v05.002.2025160181733.h5` | 103.52 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023001.h21v05.002.2025160181733.h5) |
| **2023-01** | `h22v05` | `VNP46A3.A2023001.h22v05.002.2025160181415.h5` | 121.18 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023001.h22v05.002.2025160181415.h5) |
| **2023-02** | `h21v05` | `VNP46A3.A2023032.h21v05.002.2025160190735.h5` | 119.85 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023032.h21v05.002.2025160190735.h5) |
| **2023-02** | `h22v05` | `VNP46A3.A2023032.h22v05.002.2025160190731.h5` | 135.10 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023032.h22v05.002.2025160190731.h5) |
| **2023-03** | `h21v05` | `VNP46A3.A2023060.h21v05.002.2025160195013.h5` | 94.53 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023060.h21v05.002.2025160195013.h5) |
| **2023-03** | `h22v05` | `VNP46A3.A2023060.h22v05.002.2025160195756.h5` | 111.48 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023060.h22v05.002.2025160195756.h5) |
| **2023-04** | `h21v05` | `VNP46A3.A2023091.h21v05.002.2025160204144.h5` | 98.76 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023091.h21v05.002.2025160204144.h5) |
| **2023-04** | `h22v05` | `VNP46A3.A2023091.h22v05.002.2025160204223.h5` | 113.42 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023091.h22v05.002.2025160204223.h5) |
| **2023-05** | `h21v05` | `VNP46A3.A2023121.h21v05.002.2025160212635.h5` | 107.66 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023121.h21v05.002.2025160212635.h5) |
| **2023-05** | `h22v05` | `VNP46A3.A2023121.h22v05.002.2025160212744.h5` | 119.02 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023121.h22v05.002.2025160212744.h5) |
| **2023-06** | `h21v05` | `VNP46A3.A2023152.h21v05.002.2025160221503.h5` | 117.18 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023152.h21v05.002.2025160221503.h5) |
| **2023-06** | `h22v05` | `VNP46A3.A2023152.h22v05.002.2025160221444.h5` | 129.58 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023152.h22v05.002.2025160221444.h5) |
| **2023-07** | `h21v05` | `VNP46A3.A2023182.h21v05.002.2025161114013.h5` | 134.19 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023182.h21v05.002.2025161114013.h5) |
| **2023-07** | `h22v05` | `VNP46A3.A2023182.h22v05.002.2025161114326.h5` | 147.82 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023182.h22v05.002.2025161114326.h5) |
| **2023-08** | `h21v05` | `VNP46A3.A2023213.h21v05.002.2025160225929.h5` | 126.96 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023213.h21v05.002.2025160225929.h5) |
| **2023-08** | `h22v05` | `VNP46A3.A2023213.h22v05.002.2025160225948.h5` | 141.65 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023213.h22v05.002.2025160225948.h5) |
| **2023-09** | `h21v05` | `VNP46A3.A2023244.h21v05.002.2025160233952.h5` | 114.79 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023244.h21v05.002.2025160233952.h5) |
| **2023-09** | `h22v05` | `VNP46A3.A2023244.h22v05.002.2025160234300.h5` | 128.78 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023244.h22v05.002.2025160234300.h5) |
| **2023-10** | `h21v05` | `VNP46A3.A2023274.h21v05.002.2025161002459.h5` | 93.02 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023274.h21v05.002.2025161002459.h5) |
| **2023-10** | `h22v05` | `VNP46A3.A2023274.h22v05.002.2025161002751.h5` | 108.61 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023274.h22v05.002.2025161002751.h5) |
| **2023-11** | `h21v05` | `VNP46A3.A2023305.h21v05.002.2025161122631.h5` | 100.91 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023305.h21v05.002.2025161122631.h5) |
| **2023-11** | `h22v05` | `VNP46A3.A2023305.h22v05.002.2025161123203.h5` | 113.68 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023305.h22v05.002.2025161123203.h5) |
| **2023-12** | `h21v05` | `VNP46A3.A2023335.h21v05.002.2025161130427.h5` | 98.77 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023335.h21v05.002.2025161130427.h5) |
| **2023-12** | `h22v05` | `VNP46A3.A2023335.h22v05.002.2025161131225.h5` | 114.39 | [Link](https://data.laadsdaac.earthdatacloud.nasa.gov/prod-lads/VNP46A3/VNP46A3.A2023335.h22v05.002.2025161131225.h5) |

---

## 3. Official Documentation References

- **NASA Black Marble User Guide (Collection 2.0)**: [https://viirsland.gsfc.nasa.gov/PDF/VIIRS_Black_Marble_UserGuide_v1.2.pdf](https://viirsland.gsfc.nasa.gov/PDF/VIIRS_Black_Marble_UserGuide_v1.2.pdf)
- **Primary Scientific Reference**: Román, M. O., et al. (2018). *NASA's Black Marble nighttime lights product suite*. Remote Sensing of Environment, 210, 113–143.
- **NASA CMR API Granule Endpoint**: `https://cmr.earthdata.nasa.gov/search/granules.json?short_name=VNP46A3&version=2`
