# Scientific Methodology & Indicator Framework (Phase 2 Revision)
## Syrian Nighttime Lights Monitoring

> **Historical candidate-methodology document — not the current production specification.** Several definitions below describe planned QA=0-only candidate indicators. The current core monthly series uses all valid radiance and reports QA independently; QA=0/known-land pilot indicators remain a separate candidate track. Use `docs/release_candidate_2026_11/METHODOLOGY.md` for current scope and `docs/release_candidate_2026_11/DATA_QUALITY.md` for current QA limitations.

This document details the administrative boundary specifications, mathematical formulations, quality assurance masking rules, and candidate indicator governance for the Syrian Nighttime Lights Monitoring System.

---

## 1. Quality Flag Handling & Gap-Filled Observation Policy

### 1.1 VNP46A3 Collection 2.0 Quality Semantics
In NASA Black Marble Collection 2.0, each monthly composite layer is accompanied by a dedicated per-pixel Quality Assessment (QA) layer (e.g., `AllAngle_Composite_Snow_Free_Quality`). The QA values are defined as:

| QA Flag Value | Semantic Classification | Processing Condition & Physical Meaning | Pilot Indicator Treatment |
| :---: | :--- | :--- | :--- |
| **`0`** | **Good Quality** | High-confidence clear-sky observations; number of valid clear-sky overpasses **$N_{\text{obs}} > 3$**. | **INCLUDED** in primary observed-radiance candidate statistics. |
| **`1`** | **Poor Quality** | Low-confidence observations; number of valid clear-sky overpasses **$N_{\text{obs}} \le 3$**. | **FLAGGED / DIAGNOSTIC**; excluded from pristine baseline, evaluated in sensitivity tests. |
| **`2`** | **Gap Filled** | Pixel lacked sufficient cloud-free observations during the month; value was synthetically estimated from historical/climatological temporal lookups. | **STRICTLY EXCLUDED** from observed-radiance statistics. |
| **`255`** | **Fill Value** | Unobserved surface, non-land surface, or permanent mask. | **EXCLUDED** (NoData). |

### 1.2 Independent Observation Count Layer
> [!CRITICAL]
> **Observation Count Independence**: The number of contributing daily observations **must not** be inferred from QA classes. The pipeline reads the **`AllAngle_Composite_Snow_Free_Num`** SDS layer directly to extract exact per-pixel observation counts ($N_{\text{obs}} \in [0, 65534]$).

---

## 2. Satellite Platform Consistency: Suomi-NPP vs. NOAA-20

- **Primary Platform (`VNP46A3`)**: Suomi-NPP VIIRS (starts April 2012; equator crossing at **~1:30 AM local solar time**). Primary continuous baseline.
- **Secondary Platform (`VJ146A3`)**: NOAA-20 (JPSS-1) VIIRS (starts January 2018; equator crossing at **~2:20 AM local solar time**).
- **Policy**: Zero silent blending. The 50-minute pass offset is treated as a **potential comparability issue** (curfews/load-shedding) and will be evaluated via cross-calibration regression on the 2018–present overlap period.

---

## 3. Pilot Candidate Indicators & Governance Rules

All candidate indicators are evaluated strictly over **qualified, quality-screened (`QA=0`), snow-free pixels**. Raw values and quality flags are preserved; observations are **not** silently suppressed or replaced when coverage is low.

Let:
- $g \in \{\text{SY01}, \dots, \text{SY14}\}$ denote a governorate polygon.
- $\mathcal{V}_{g,t}$ denote the set of valid pixels with **$\text{QA} = 0$** in month $t$.
- $N_{\text{good}} = |\mathcal{V}_{g,t}|$ denote the count of good quality pixels.
- $R_i$ denote the radiance of pixel $i \in \mathcal{V}_{g,t}$ in $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$.
- $A_i(\phi_i)$ denote the ground surface area ($\text{m}^2$) of cell $i$ at latitude $\phi_i$.

---

### Candidate Indicator 1: Mean Observed Radiance ($\overline{R}_{g,t}$)
- **Formula**: $\overline{R}_{g,t} = \frac{1}{N_{\text{good}}} \sum_{i \in \mathcal{V}_{g,t}} R_i$
- **Units**: $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$
- **Status**: **PILOT CANDIDATE**
- **Governance**: Calculated strictly over $\text{QA}=0$ pixels. Reported alongside valid observation coverage ($\text{VOP}$). Raw values are preserved regardless of coverage tier.

---

### Candidate Indicator 2: Median Observed Radiance ($\widetilde{R}_{g,t}$)
- **Formula**: $\widetilde{R}_{g,t} = \text{median}(\{R_i \mid i \in \mathcal{V}_{g,t}\})$
- **Units**: $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$
- **Status**: **PILOT CANDIDATE**
- **Governance**: Robust against localized flaring/industrial outliers.

---

### Candidate Indicator 3: Area-Weighted Mean Radiance ($\overline{R}_{\text{area}, g, t}$)
- **Formula**: $\overline{R}_{\text{area}, g, t} = \frac{\sum_{i \in \mathcal{V}_{g,t}} R_i A_i}{\sum_{i \in \mathcal{V}_{g,t}} A_i}$
- **Units**: $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$
- **Status**: **PILOT CANDIDATE**
- **Governance**: Integrates latitude-dependent cell area to ensure true spatial comparability across Syrian latitudes ($32.3^\circ\text{N}$ to $37.3^\circ\text{N}$).

---

### Candidate Indicator 4: Percentage of Illuminated Pixels ($\text{PIP}_{g,t}$)
- **Formula**: $\text{PIP}_{g,t} = \frac{\sum_{i \in \mathcal{V}_{g,t}} \mathbb{I}(R_i > T)}{N_{\text{good}}} \times 100\%$
- **Units**: Percent ($\%$)
- **Status**: **PILOT CANDIDATE**
- **Governance**: Baseline threshold established at $T = 1.0\ \text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$. Sensitivity is evaluated across $0.5$, $1.5$, and $2.0\ \text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$.

---

### Candidate Indicator 5: Valid Observation Coverage ($\text{VOP}_{g,t}$)
- **Formula**: $\text{VOP}_{g,t} = \frac{\sum_{i \in \mathcal{V}_{g,t}} A_i}{A_{\text{total}}} \times 100\%$
- **Units**: Percent ($\%$)
- **Status**: **PILOT CANDIDATE (Quality Metric)**
- **Governance**: Area-based metric. Evaluated across parameterized reliability tiers:
  - Tier 1 ($\ge 85\%$): High Reliability.
  - Tier 2 ($70-85\%$): Moderate Reliability.
  - Tier 3 ($50-70\%$): Low Reliability.
  - Tier 4 ($<50\%$): Severely Degraded.

---

### Candidate Indicator 6: Gap-Filled Fraction ($\text{GFP}_{g,t}$)
- **Formula**: $\text{GFP}_{g,t} = \frac{\sum_{\text{gap}} A_i}{A_{\text{total}}} \times 100\%$
- **Units**: Percent ($\%$)
- **Status**: **PILOT CANDIDATE (Diagnostic Metric)**
- **Governance**: Quantifies the spatial proportion of the governorate infilled by NASA climatological models.

---

### Candidate Indicator 7: Month-over-Month Change ($\Delta\text{MoM}, \%\text{MoM}$)
- **Formula**: $\Delta\text{MoM} = \overline{R}_t - \overline{R}_{t-1}$; $\%\text{MoM} = \frac{\Delta\text{MoM}}{\overline{R}_{t-1}} \times 100\%$
- **Units**: $\Delta$: $\text{nW}\cdot\text{cm}^{-2}\cdot\text{sr}^{-1}$; $\%$: Percent
- **Status**: **PILOT CANDIDATE**
- **Governance**: $\%MoM$ returns `NULL` if reference $\overline{R}_{t-1} \le 0.001$ or is unavailable.

---

### Excluded Indicators (Pre-Acquisition Review)

- **Directional Radiant Intensity ($\sum R_i A_i \cdot 10^{-5}$)**: **EXCLUDED FROM PILOT**. Excluded pending independent dimensional verification and physical unit validation.
- **Total Hemispheric Radiant Flux ($\pi \sum R_i A_i$)**: **EXCLUDED FROM PILOT**. Excluded due to the unproven Lambertian assumption for directional nocturnal lighting.
- **Year-over-Year Change ($\text{YoY}$)**: **NULL (Out of Scope)**. Requires 2022 reference data not included in the single-year 2023 pilot.
- **Climatological $Z$-Score**: **NULL (Out of Scope)**. Requires a multi-year historical baseline not included in the single-year 2023 pilot.

---

## 4. Master Indicator Governance Table

| Indicator Name | Mathematical Definition | Candidate Status | Pre-Acquisition Governance Rule |
| :--- | :--- | :---: | :--- |
| **Mean Observed Radiance** | $\frac{1}{N_{\text{good}}} \sum_{\text{good}} R_i$ | **PILOT CANDIDATE** | Strictly QA=0. Excludes QA=2 (Gap-Filled). Values preserved with coverage flags. |
| **Median Observed Radiance** | $\text{median}(\{R_i \mid \text{good}\})$ | **PILOT CANDIDATE** | Strictly QA=0. Values preserved with coverage flags. |
| **Area-Weighted Mean Radiance** | $\frac{\sum_{\text{good}} R_i A_i}{\sum_{\text{good}} A_i}$ | **PILOT CANDIDATE** | Strictly QA=0. Accounts for latitude-dependent cell area. |
| **Percentage of Illuminated Pixels ($\text{PIP}$)** | $\frac{\sum \mathbb{I}(R_i > T)}{N_{\text{good}}} \times 100\%$ | **PILOT CANDIDATE** | Baseline threshold $T = 1.0\ \text{nW}$; sensitivity tested at 0.5, 1.5, 2.0 nW. |
| **Valid Observation Coverage ($\text{VOP}$)** | $\frac{A_{\text{good}}}{A_{\text{total}}} \times 100\%$ | **PILOT CANDIDATE** | Area-based percentage. Parameterized tiers: Tier 1 ($\ge 85\%$), Tier 2 ($70-85\%$), etc. |
| **Gap-Filled Fraction ($\text{GFP}$)** | $\frac{A_{\text{gap}}}{A_{\text{total}}} \times 100\%$ | **PILOT CANDIDATE** | Area-based percentage measuring proportion of governorate infilled by NASA models. |
| **Month-over-Month Change ($\Delta\text{MoM}, \%\text{MoM}$)** | $\overline{R}_t - \overline{R}_{t-1}$ | **PILOT CANDIDATE** | Evaluated alongside coverage flags. Percentage returns NULL if reference $\le 0$. |
| **Directional Radiant Intensity** | $\sum R_i A_i \cdot 10^{-5}$ | **EXCLUDED FROM PILOT** | Excluded pending independent dimensional analysis and unit validation. |
| **Total Hemispheric Radiant Flux** | $\pi \cdot 10^{-5} \sum R_i A_i$ | **EXCLUDED FROM PILOT** | Excluded; unproven Lambertian assumption. |
| **Year-over-Year Change ($\text{YoY}$)** | $\overline{R}_{2023} - \overline{R}_{2022}$ | **NULL (Out of Scope)** | Single-year pilot; 2022 baseline is not ingested. |
| **Climatological $Z$-Score** | $\frac{\overline{R} - \mu}{\sigma}$ | **NULL (Out of Scope)** | Single-year pilot; multi-year baseline not ingested. |
