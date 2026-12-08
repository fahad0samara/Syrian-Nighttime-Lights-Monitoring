# Scientific release-gate decision — 8 December 2026

**Release determination: PARTIALLY_COMPLETE.** New direct monthly metadata, exact-Syria residual statistics and a formal PIP threshold policy decision have been reconciled. The remaining scientific gates are bounded and explicitly documented; they are not silently marked complete.

## Updated gate decisions

| Gate | Updated disposition | Decision |
|---|---|---|
| Monthly PGE provenance | PASS_58_OF_58_PGE556_2_0_5_CONFIRMED; BUILD_SUFFIX_UNEXPOSED | Both platforms expose PGE556 2.0.5 / NPP_PR46A3 2.0.0 / ProcessVersion 002 for 58/58 matched monthly granules. The 2.0.5-0/-1 suffix remains unknown. |
| Daily SDR LUT provenance | PASS_52_OF_52_SAMPLED_INPUTPOINTERS_RECONCILED | 182 normalized source-LUT references across eight sampled NOAA-20 daily A1 granules; not complete monthly pixel lineage. |
| Snow residual | SCREEN_COMPLETE_GROUND_VALIDATION_OPEN | Sentinel-2 corroboration is partial; IMS/MODIS/VIIRS associations are not ground truth. No correction. |
| Dust residual | EVENT_SCREEN_CORROBORATED_SYSTEMATIC_VALIDATION_OPEN | MAIAC, nearby AERONET and MERRA-2 support regional event context; no in-country ground truth or causal VIIRS attribution. No correction. |
| Platform comparability | OVERLAP_SCREEN_COMPLETE_CAUSAL_EXPLANATION_OPEN | Exact Syria ADM1 overlap and descriptive decomposition are complete; physical cause remains unresolved. |
| PIP threshold | RESOLVED_RELEASE_POLICY_NO_SINGLE_THRESHOLD_DESIGNATED | Keep all nine scenarios; no universal physical cutoff claimed. |
| Land/Water class 5 | RESOLVED_SEMANTICS_AND_PARTITION | Coastal remains separate. |
| QA vs Num | RESOLVED_AS_SEPARATE_FIELDS | Keep as distinct fields. |

## Exact Syria denominator and bias

The exact ADM1 mask contains **31,038,816 pixel-month positions** across 29 months, **31,037,777 valid paired observations**, and **30,719,216 strict QA0/common-Land-Water pairs**.

NOAA-20 minus Suomi-NPP mean difference is **-0.0755568 nW/cm^2/sr** for valid pairs; MAE is **0.1695945** and RMSE **5.8747124**. The strict QA0/common-LWM mean is **-0.0752855**, MAE **0.1689387**, and RMSE **5.8518946**. Bias varies by surface class, brightness and month; a single constant correction is not supported.

The former 66.79-million / -0.1368 summary uses the wider bounding-window footprint and is historical context only, not the Syria ADM1 statistic.

## Monthly processing provenance

Authenticated OPeNDAP DAS metadata was retrieved for all 58 NOAA-20 monthly VJ146A3 granules and paired with all 58 local Suomi-NPP VNP46A3 granules. All 116 granules expose PGE556 2.0.5, AlgorithmVersion NPP_PR46A3 2.0.0 and ProcessVersion 002. Neither platform's metadata exposes PGE556 2.0.5-0 versus 2.0.5-1; the PCR 25-001 Land/Water Mask fix therefore cannot be confirmed for these exact granules.

The daily NOAA-20 upstream SDR crosswalk reconciles 52/52 unique DNB InputPointer references from eight sampled VJ146A1 daily granules and 182 source-LUT references. It does not establish full 29-month daily/monthly pixel contribution history.

## PIP threshold decision

No single threshold is designated. The nine thresholds (0.1, 0.25, 0.5, 1, 1.5, 2, 3, 5 and 10 nW/cm²/sr) remain descriptive sensitivity scenarios. The reported percentage is a share of valid raster pixels, not a land-area, built-up, population or physical lit-area share. SY01's 652-pixel footprint remains a small-denominator caveat.

## Snow and dust decisions

Snow: Sentinel-2 cross-sensor corroboration covers selected cells/events only; daily residual contrasts are sensitive to brightness stratification and A2 results are inconsistent. No snow correction; ground validation and causality remain open.

Dust: 116-period MAIAC sampling, the 7 April 2025 event, nearby AERONET coarse-mode context and one MERRA-2 daily subset support a regional coarse-aerosol hypothesis only. EarthCARE profile matchups are sparse and not simultaneous for both VIIRS platforms. No dust correction; systematic validation remains open.

## Preservation and release status

No raw inputs, production outputs, radiance values, masks or correction factors were changed. Overall status remains PARTIALLY_COMPLETE; this is a qualified research release candidate, not an operational or ministry-approved product.


## Authority and use

This document is the current scientific gate decision for the 8 December 2026 closure review. It supersedes earlier gate-status summaries only where explicitly updated above; it does not rewrite historical audit records. The detailed evidence files remain in the local closure evidence inventory. No correction factor is authorized by these results.
