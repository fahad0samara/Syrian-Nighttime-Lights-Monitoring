# Scientific release-gate reconciliation addendum ? 7 December 2026

**Determination: `PARTIALLY_COMPLETE`.** This addendum reconciles newer evidence with the 3 December gate audit. It updates stale inventory wording where overlap data now exist, but does not convert screening into causal validation.

## Updated gate decisions

| Gate | Updated disposition | Decision |
|---|---|---|
| Calibration LUT | `PARTIALLY_TRACED_MONTHLY_BUILD_UNCONFIRMED` | 52 sampled SDR references and 182 source-LUT references reconciled; monthly PGE556 build and exact monthly LWM processing remain unknown. |
| Snow residual | `SCREEN_COMPLETE_CAUSAL_AND_GROUND_VALIDATION_OPEN` | Spatial and event screens identify associations but do not prove snow causes platform bias; no correction. |
| Dust residual | `EVENT_SCREEN_CORROBORATED_SYSTEMATIC_VALIDATION_OPEN` | Candidate 2025-04-07 coarse-aerosol event supported by algorithmic MAIAC, near-border AERONET context and MERRA-2 reanalysis; no in-country ground truth or causal VIIRS attribution. |
| Platform comparability | `OVERLAP_SCREEN_COMPLETE_CAUSAL_EXPLANATION_OPEN` | Paired NOAA-20/SNPP data cover 29 months; stale `OPEN_NO_OVERLAP_DATA` label is superseded. Bias cause and correction remain unresolved. |
| Land/Water class 5 | `RESOLVED_SEMANTICS_AND_PARTITION` | Coastal remains separate. |
| QA vs Num | `RESOLVED_AS_SEPARATE_FIELDS` | Keep as distinct fields. |

## Important denominator correction

The exact Syria ADM1 mask contains **31,038,816 pixel-month positions** over 29 months, with **31,037,777 valid paired radiance observations** and **30,719,216 strict QA0/common-Land-Water residual pairs**. The previously quoted ~66.8 million count is the wider bounding-window footprint, not the Syria ADM1 denominator.

## Snow findings

In the ADM1-complete spatial screen, frequent-snow strata have a more negative residual than zero-exposure strata in all six eligible tile-months (median within-tile-month bias delta **?0.1764 nW/cm?/sr**); recurrent strata do so in 24 of 26. The IMS comparison also shows a consistent direction across nine eligible months, but IMS may share MODIS/VIIRS inputs. In the daily event screen, the unadjusted negative contrast does not persist after baseline-brightness stratification, and A2 contrasts are inconsistent. These are exposure associations, not causal proof.

**Decision: do not apply a snow mask or correction.** Independent ground validation and causal attribution remain open.

## Dust findings

The 116-period, 232-granule MCD19A2 screen found 18,283 best-quality algorithmic dust-model records among 32,641,832 strict clear-land best records (**0.0560%**). The 7 April 2025 period accounts for **72.26%** of those records; the top four dates account for **94.03%**. A same-day AERONET coarse-mode observation is outside Syria (~100.6 km from the boundary), while MERRA-2 provides a 24-hour reanalysis subset over 59 Syria grid-cell centres, with 06:30 UTC DUEXTTAU area-weighted mean **0.4168** near the 06:45 MAIAC/AERONET event window. Neither source is in-country ground truth; MERRA-2 is model reanalysis and AERONET coarse-mode AOD is not chemically specific.

**Decision: retain 7 April 2025 as a candidate regional coarse-aerosol event only. Do not attribute nighttime platform residual to dust or apply a correction.**

## Calibration and platform findings

The upstream SDR LUT crosswalk reconciles all **52/52** unique DNB SDR InputPointer references from eight sampled VJ146A1 daily granules and **182** normalized source-LUT references. NOAA-20/J1 LUT family versions transition from `v3.1.1.9_20240523` on 13 August 2024 to `v3.1.1.10_20240814` on seven later sampled dates. This is sampled upstream provenance, not the complete monthly pixel processing chain; it does not reveal the monthly PGE556 `2.0.5-0` versus `2.0.5-1` build or exact monthly Land/Water Mask code.

Paired NOAA-20/Suomi-NPP data are now available for 29 months and 58 tile-months. This supersedes the December 3 statement that there were no overlap data. The SNPP LDOPE 871 event-window directionality analysis does not show the positive shift expected if that issue alone dominated the Syrian monthly bias; it does not rule out a partial contribution. The cause of the platform difference remains unresolved.

## Final disposition

Keep overall project status `PARTIALLY_COMPLETE`. Screening and provenance work are materially more complete, but independent snow/dust validation, monthly LUT/build provenance and causal platform-bias explanation remain open. No raw inputs, production outputs, radiance values, masks or correction factors were changed.

## Source integrity

The private local JSON addendum records source paths, byte sizes and SHA-256 values for the evidence used in this reconciliation. The local v407 manifest and closure status remain private and are not included in this repository.
