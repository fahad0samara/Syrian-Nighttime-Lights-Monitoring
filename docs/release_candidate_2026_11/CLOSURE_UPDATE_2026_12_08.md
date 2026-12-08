# Closure update - 8 December 2026

## Release disposition

The Syrian Nighttime Lights Monitoring project remains `PARTIALLY_COMPLETE`. This update is a qualified research/release-candidate summary, not an operational or ministry-approved product.

## Syria-only monthly platform comparison

The exact Syria ADM1 footprint contains 31,038,816 pixel-month positions. The strict QA0/common-Land-Water comparison contains 30,719,216 matched pixel-month pairs. For NOAA-20 minus Suomi-NPP, the recorded mean difference is -0.0755568 nW/cm^2/sr, MAE is 0.1695945 nW/cm^2/sr, and RMSE is 5.8747124 nW/cm^2/sr. These are comparison statistics, not a validated correction. The wider 66.79-million-pair bounding-window result is a different population and must not be presented as the Syria-only estimate.

## Daily three-platform A2 pilot

A separate two-day pilot (7-8 February 2025) compared NOAA-20, NOAA-21, and Suomi-NPP daily A2 observations. It used spatial block bootstrap uncertainty estimates and a strict common QA/Land-Water/night subset of 756,627 pixels. This short pilot is not a 29-month estimate and does not establish the cause of the monthly A3 differences.

## Calibration provenance

The monthly metadata crosswalk confirms PGE556 2.0.5 for the examined granules, but the available metadata does not expose the 2.0.5-0 versus 2.0.5-1 build suffix. Therefore, use of the specific land-water-mask fix remains unconfirmed. Matching archive identifiers and processing timestamps do not independently prove the exact LUT/build used in every production input.

## Snow and dust disposition

Snow exposure is associated with more negative residuals in many comparable spatial/monthly strata, but the analysis does not establish causality or a transferable correction. Dust evidence is contextual and event-specific; independent Syrian ground validation is not available. No snow, dust, or cross-platform radiance correction has been applied.

## Verification

The latest recorded full repository test run completed with 947 passed, 0 failed, 0 errors, and 16 warnings. The latest recorded focused scientific-gate reconciliation batch completed with 49 passed, 0 failed, 0 errors, and 2 dependency deprecation warnings. It covered gate reconciliation, sampled SDR LUT lineage, the 29-month NOAA-20/Suomi-NPP spatial residual screen, daily snow-event residual analysis, the 116-period MCD19A2 dust screen/event concentration, and the 7 April 2025 MERRA-2 subset. This regression suite does not independently establish scientific causality. Repository-wide Ruff remains non-clean (195 lint findings; 45 files require formatting). The current local closure manifest and its evidence inventory are maintained separately in the private working copy and are not included in this public update.

The current gate-by-gate scientific determinations and exact-Syria denominator/statistics are recorded in [the 8 December scientific gate decision](SCIENTIFIC_GATE_DECISION_2026_12_08.md). That decision supersedes earlier summaries only where explicitly updated; historical audit records remain unchanged.

## Publication boundary

Publish these findings only with the limitations above. Do not claim validated cross-platform harmonization, causal dust/snow attribution, ministry approval, or operational readiness. The raw observations and production outputs were not changed as part of this closure update.
