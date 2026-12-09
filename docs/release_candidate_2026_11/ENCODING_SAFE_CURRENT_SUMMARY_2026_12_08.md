# Current project summary - 8 December 2026

## Authority and scope

This UTF-8 document is the current readable summary for the 8 December 2026 closure checkpoint. It supplements, but does not rewrite, the historical README, roadmap, reproducibility guide, or private closure report. Some older text contains irreversible character substitutions (for example, question marks replacing scientific symbols). Those passages are retained as historical evidence and must not be treated as clean source text for reconstruction.

The project release disposition remains **PARTIALLY_COMPLETE**. This is a research/release-candidate state, not an operational or ministry-approved product.

## Monthly A3 platform comparison - Syria footprint

- Exact Syria ADM1 footprint: 31,038,816 pixel-month positions.
- Strict QA0 and common Land/Water matched population: 30,719,216 pixel-month pairs.
- Difference direction: NOAA-20 minus Suomi-NPP.
- Mean difference: -0.0755568 nW/cm?/sr.
- Mean absolute error: 0.1695945 nW/cm?/sr.
- Root mean square error: 5.8747124 nW/cm?/sr.

These are comparison statistics, not a validated harmonization or correction. The wider 66.79-million-pair bounding-window population is different and must not be substituted for the Syria-only result. No radiance correction has been applied.

## Daily A2 three-platform pilot

A separate pilot covers 7-8 February 2025 and compares NOAA-20, NOAA-21, and Suomi-NPP daily A2 observations. It uses a strict common QA/Land-Water/night subset of 756,627 pixels and spatial block-bootstrap uncertainty estimates. It is a two-day pilot only; it is not a 29-month estimate and does not establish the cause of the monthly A3 differences. A2 does not provide the independent A3 Land_Water_Mask layer, so its QF-derived screening must not be described as identical to A3 masking.

## Calibration provenance

The examined monthly metadata confirms PGE556 version 2.0.5, but does not expose the 2.0.5-0 versus 2.0.5-1 build suffix. Use of the specific land-water-mask fix therefore remains unconfirmed. Archive identifiers and processing timestamps do not prove the exact LUT/build used in every production input.

## Snow and dust

Snow exposure is associated with more negative residuals in many comparable spatial/monthly strata, but this does not establish causality or a transferable correction. Dust evidence is contextual and event-specific; independent Syrian ground validation is unavailable. No snow, dust, or cross-platform radiance correction has been applied.

## Coverage and verification boundaries

The raw audit chain spans 29 months. Standardized national tables have narrower coverage: 17 months for indicators and 12 months for quality and Land/Water. They must not be described as complete 29-month tables.

The latest recorded full repository test run completed with 947 passed, 0 failed, 0 errors, and 16 warnings. Repository-wide Ruff remains non-clean (195 lint findings; 45 files require formatting). The test result does not imply that repository-wide lint or formatting checks passed.

## Publication boundary

Do not claim validated cross-platform harmonization, causal dust/snow attribution, ministry approval, or operational readiness. Raw observations and production outputs were not changed as part of this closure update. The private closure manifest and evidence inventory remain separate from this public summary.
