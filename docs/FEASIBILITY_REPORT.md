# Comprehensive Data Feasibility & Source Audit Report (Phase 1.2 Revision)
## Syrian Nighttime Lights Monitoring System

**Project**: Syrian Nighttime Lights Monitoring  
**Document**: Feasibility Report & System Architecture  
**Author**: Antigravity Geospatial Intelligence  
**Status**: Completed Phase 1.2 Technical Review  
**Date**: November 2026  

---

## 1. Executive Summary

This feasibility audit investigates the technical, scientific, and infrastructural viability of building an independent, reproducible geospatial monitoring system to track monthly nighttime light (NTL) dynamics across all 14 Syrian governorates (ADM1) from 2012 to the present.

### Core Audit Findings (Post-Phase 1.2 Technical Review):
1. **System Viability**: **Fully Achievable**. NASA Black Marble (`VNP46A3`, Collection 2.0) provides the required physical rigor, incorporating lunar BRDF corrections, atmospheric radiative transfer modeling, dedicated `Snow_Free` composite layers, and per-pixel QA bitmasks.
2. **Quality Masking & Gap-Filled Governance**:
   - VNP46A3 Collection 2.0 explicitly classifies pixels into `0 = Good Quality`, `1 = Poor Quality`, `2 = Gap Filled`, and `255 = Fill Value`.
   - **Primary observed-radiance indicators strictly ingest Quality = 0 pixels**. Gap-filled pixels (QA = 2) represent model-generated climatological estimates and are **strictly excluded** from observed-radiance metrics.
   - Gap-filled pixels are tracked independently as a diagnostic indicator (**Gap-Filled Fraction, $\text{GFP}$**), ensuring complete transparency without corrupting observational integrity.
3. **Satellite Platform Consistency**:
   - **Suomi-NPP (`VNP46A3`)** is the sole continuous primary baseline (April 2012–present, overpass ~1:30 AM).
   - **NOAA-20 (`VJ146A3`)** is maintained as a separate, independent platform series (2018–present, overpass ~2:20 AM).
   - The 50-minute overpass offset is treated as a **potential comparability issue** (reflecting real municipal power curfews or load-shedding) and will be evaluated via cross-calibration regression on the 2018–present overlap period. **Zero silent blending**.
4. **Physical Definition of Radiance Integrals**:
   - Urban nocturnal lighting is strongly non-Lambertian due to luminaire shielding and building geometry. Multiplying at-nadir radiance by $\pi$ to report "Watts" is physically unverified.
   - **Approved Production Metric**: **Directional Radiant Intensity / Radiance-Area Integral ($I_{\text{sum}}$ in $\mu\text{W}\cdot\text{sr}^{-1}$)** and **Area-Weighted Mean Radiance ($\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$)**.
   - **Total Hemispheric Radiant Flux ($\Phi$ in Watts)** is classified as **EXPERIMENTAL** and excluded from production.
5. **Configurable Coverage Tiers**:
   - A rigid 90% valid observation coverage threshold is methodologically rejected because it would suppress all winter data in western Syria due to recurring frontal cloud cover.
   - The system implements a **configurable coverage threshold** (default 70% pilot baseline) categorized into four reliability tiers (Tier 1 $\ge 85\%$, Tier 2 $70-85\%$, Tier 3 $50-70\%$, Tier 4 $<50\%$), with sensitivity analysis across 60%, 70%, 80%, 85%, and 90% in Phase 2.
6. **Spatial Grid & Verified Tiling**:
   - VNP46A3 uses a **10° × 10° Geographic Linear Latitude/Longitude (Plate Carrée) grid**.
   - Syria ($32.31^\circ\text{N} - 37.32^\circ\text{N}$, $35.62^\circ\text{E} - 42.38^\circ\text{E}$) is completely covered by exactly two tiles: **`h21v05`** and **`h22v05`**.
7. **Empirical Gas Flaring Separation**:
   - Flaring in Deir-ez-Zor and Al-Hasakeh is identified using empirical **VIIRS Nightfire (VNF)** SWIR/MWIR Planck blackbody combustion detections and official World Bank GGFR catalogs, avoiding arbitrary buffers. Dual-track reporting (Territory-Wide vs. Settlement-Focused) isolates civil electrification from petroleum extraction flaring.

---

## 2. Comparison of VIIRS (NOAA/EOG) vs. NASA Black Marble

| Dimension | NOAA / EOG VIIRS DNB Composites | NASA Black Marble (VNP46A3 Collection 2.0) | Analytical Significance for Syria |
| :--- | :--- | :--- | :--- |
| **Lead Organization** | Colorado School of Mines (Payne Inst.) | NASA GSFC / MODAPS | NASA provides standardized Level-3 lineage. |
| **Product Version** | Monthly Cloud-Free Composites (v2.1 / v2.2) | Collection 2.0 (`VNP46A3` / `VJ146A3`) | Both offer multi-year monthly archives. |
| **Nominal Start Date** | April 2012 | January 2012 (Nominal) / April 2012 (Stable) | April 2012 is the earliest stable baseline. |
| **Lunar Treatment** | Discards/restricts moonlit nights | Physical Miller-Turner Irradiance + BRDF | Salvages clear-sky nights during moonlit phases. |
| **Cloud Treatment** | Screens clouds via VIIRS Cloud Mask | Screens clouds via daily VNP46 masks | Neither can observe through meteorological clouds. |
| **Gap-Filling** | Missing months left as empty / masked | Infilled via climatological model (QA=2) | **Gap-filled pixels must be explicitly filtered out**. |
| **Snow Handling** | Metadata flags; residual albedo risks | Dedicated `Snow_Free` SDS layer | Mitigates major winter mountain snow amplification. |
| **Viewing Geometry** | Average across entire swath | Stratified (Near-Nadir, Off-Nadir, All) | Isolates nadir-dominated observations. |
| **Stray Light** | `vcmcfg` (excluded) or `vcmslcfg` (corrected) | Flagged & corrected in daily VNP46A2 | Affects summer twilight observations. |
| **Grid Projection** | Geographic Plate Carrée | Geographic Plate Carrée (10° × 10° tiles) | Both natively align to `EPSG:4326`. |

---

## 3. Official Documentation & Source URLs

### 3.1 NASA Black Marble (Primary Dataset)
- **Product Name**: VIIRS/NPP Lunar BRDF-Adjusted Nighttime Lights Monthly L3 Global 15 arc-second Linear Lat Lon Grid (`VNP46A3`).
- **Official Documentation**: [NASA Black Marble User Guide v1.2 / v2.0](https://viirsland.gsfc.nasa.gov/PDF/VIIRS_Black_Marble_UserGuide_v1.2.pdf)
- **Primary Citation**: Román, M. O., et al. (2018). *NASA's Black Marble nighttime lights product suite*. Remote Sensing of Environment, 210, 113-143.
- **Product Landing Page**: [NASA LAADS DAAC VNP46A3](https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VNP46A3/)
- **API Search Endpoint**: NASA Common Metadata Repository (CMR) API:
  `https://cmr.earthdata.nasa.gov/search/granules.json?short_name=VNP46A3&version=2`
- **Access Protocol**: HTTPS download via NASA Earthdata Login with OAuth Bearer Token.
- **License**: NASA Open Data Policy (CC0 / Public Domain equivalent).

### 3.2 Authoritative Syrian Vector Boundaries
- **Source**: United Nations OCHA Syria / Humanitarian Data Exchange (HDX).
- **Dataset**: *Syrian Arab Republic - Subnational Administrative Boundaries (COD-AB)*.
- **Version**: Version 02 (Reviewed/Updated April 1, 2024; Valid from December 17, 2020).
- **URL**: [https://data.humdata.org/dataset/cod-ab-syr](https://data.humdata.org/dataset/cod-ab-syr)
- **Format**: GeoPackage (`.gpkg`), WGS 84 (`EPSG:4326`).
- **License**: Creative Commons Attribution for Intergovernmental Organisations (CC BY-IGO).

---

## 4. Master Indicator Decision Table

| Indicator Name | Mathematical Definition | Physical Units | Processing Status | Governance & QA Rules |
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

## 5. Syria Administrative Coverage (14 Governorates)

| ADM1 P-Code | English Name | Arabic Name | Approx. Pixels | Area ($\text{km}^2$) | Tiling & Flaring Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `SY01` | Damascus | دمشق | $\approx 640$ | $\approx 118$ | Tile `h21v05`; high sensitivity to cloud edge coverage drops. |
| `SY02` | Rural Damascus | ريف دمشق | $\approx 102,500$ | $\approx 18,032$ | Tile `h21v05`; winter snowpack in Anti-Lebanon mountains. |
| `SY03` | Quneitra | القنيطرة | $\approx 10,600$ | $\approx 1,861$ | Tile `h21v05`; Mount Hermon winter snow validation zone. |
| `SY04` | Dara'a | درعا | $\approx 21,200$ | $\approx 3,730$ | Tile `h21v05`; southern agricultural plains. |
| `SY05` | As-Sweida | السويداء | $\approx 31,600$ | $\approx 5,550$ | Tile `h21v05`; Jabal al-Druze volcanic plateau and winter snow. |
| `SY06` | Homs | حمص | $\approx 241,000$ | $\approx 42,223$ | Tile `h21v05`; central industrial spine and eastern Badiya. |
| `SY07` | Tartous | طرطوس | $\approx 10,800$ | $\approx 1,892$ | Tile `h21v05`; coastal plain and winter frontal cloud systems. |
| `SY08` | Lattakia | اللاذقية | $\approx 13,100$ | $\approx 2,297$ | Tile `h21v05`; coastal mountain range and winter snow. |
| `SY09` | Hama | حماة | $\approx 50,500$ | $\approx 8,883$ | Tile `h21v05`; Orontes agricultural valley canopy phenology. |
| `SY10` | Idlib | إدلب | $\approx 34,700$ | $\approx 6,097$ | Tile `h21v05`; displaced population settlement clusters. |
| `SY11` | Aleppo | حلب | $\approx 105,200$ | $\approx 18,482$ | Tile `h21v05`; historic industrial metropolis. |
| `SY12` | Ar-Raqqa | الرقة | $\approx 111,800$ | $\approx 19,616$ | Spans `h21v05` & `h22v05` across $40^\circ\text{E}$ meridian. |
| `SY13` | Deir-ez-Zor | دير الزور | $\approx 188,400$ | $\approx 33,060$ | Tile `h22v05`; major oil/gas flaring (VNF dual-track required). |
| `SY14` | Al-Hasakeh | الحسكة | $\approx 132,600$ | $\approx 23,334$ | Tile `h22v05`; upstream hydrocarbon flaring (VNF dual-track required). |

---

## 6. Open Questions & Unverified Assumptions

1. **VNF Radial Bloom Extent**: The empirical radiance falloff curve around confirmed VIIRS Nightfire flaring coordinates in Deir-ez-Zor and Al-Hasakeh under varying aerosol loads will be calibrated in Phase 2.
2. **Platform Comparability in Syrian Cities**: Whether municipal generator cutoffs between 1:30 AM (Suomi-NPP) and 2:20 AM (NOAA-20) introduce statistically significant offsets across Syrian urban centers will be evaluated during the 2018–present overlap validation.
3. **Optimal Operational Coverage Cutoff**: The exact operational threshold ($\tau_{\text{cov}}$) will be finalized following the Phase 2 sensitivity analysis across 60%, 70%, 80%, 85%, and 90% tiers.

---

## 7. Final Feasibility Decision & Strategic Answers

### 1. Is VNP46A3 suitable as the primary monthly dataset?
**Yes.** VNP46A3 Collection 2.0 provides the required physical rigor, incorporating lunar BRDF corrections, atmospheric radiative transfer modeling, dedicated `Snow_Free` composite layers, and per-pixel QA bitmasks that allow explicit exclusion of gap-filled values.

### 2. What is the verified historical coverage?
**April 2012 to Present.** Nominal product catalog starts January 1, 2012, but April 2012 is the verified operational baseline following on-orbit instrument checkout. Specific monthly file availability will be inventoried via automated CMR API queries in Phase 2.

### 3. What is the actual spatial grid and tile coverage?
VNP46A3 uses a **10° × 10° Geographic Linear Latitude/Longitude (Plate Carrée) grid**. Syria ($32.31^\circ\text{N}-37.32^\circ\text{N}$, $35.62^\circ\text{E}-42.38^\circ\text{E}$) is 100% covered by exactly two tiles: **`h21v05`** and **`h22v05`**.

### 4. Which indicators are scientifically defensible?
The 10 production indicators defined in the Master Indicator Decision Table are scientifically defensible. Total Hemispheric Radiant Flux in Watts is classified as experimental, and unweighted pixel summing is permanently excluded.

### 5. What limitations remain unresolved?
- Residual sub-pixel snow contamination in mountain ranges.
- Empirical determination of the flare blooming footprint radius around VNF coordinates in Deir-ez-Zor and Al-Hasakeh.
- Empirical quantification of overpass time differences (1:30 AM vs 2:20 AM) across Syrian cities.

### 6. Is the project ready for a limited pilot?
**Yes.** The project is fully prepared to execute a limited Phase 2 pilot on a 12-month sample (e.g., 2023–2024) to validate tile mosaicing, boundary clipping, the mountain snow test, VNF flare footprint calibration, and coverage threshold sensitivity.
