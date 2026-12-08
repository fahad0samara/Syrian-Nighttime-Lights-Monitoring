# Exact Syria ADM1 NOAA-20 / Suomi-NPP bias decomposition — 7 December 2026

- Scope: 29 months, 58 tile-month pairs; 31,038,816 exact Syria pixel-month positions.
- Valid paired radiance: 31,037,777; mean bias -0.075557 nW/cm²/sr.
- Strict QA0/common-LWM pairs: 30,719,216; mean bias -0.075285; MAE 0.168939; RMSE 5.851895.
- Median monthly strict bias -0.057932; range -0.384740 to 0.042628; positive months 3/29.

## Strict QA0/common-LWM decomposition by class

| LWM class | n | Bias | MAE | RMSE |
|---|---:|---:|---:|---:|
| 0 — Land & Desert | 16,309,992 | -0.023430 | 0.085007 | 4.939112 |
| 1 — Land no Desert | 14,049,394 | -0.134106 | 0.266320 | 6.822697 |
| 2 — Inland Water | 118,545 | -0.078975 | 0.083003 | 0.226356 |
| 3 — Sea Water | 493 | -0.222069 | 0.333682 | 0.561058 |
| 5 — Coastal | 240,792 | -0.153595 | 0.214110 | 0.630497 |

## Interpretation

- QA0/common-LWM filtering barely changes the exact Syria pooled mean; QA or mask mismatch alone is not a sufficient explanation.
- The mean difference varies by surface class and baseline radiance; a single constant offset or scale factor is not supported.
- Monthly bias is variable and predates the August 2024 NOAA-20 SDR LUT transition; temporal coincidence in August 2024 is not proof.
- The extreme radiance tail inflates RMSE. No values were removed, winsorized or corrected.
- Snow and dust are not established as causes: snow association weakens/reverses under baseline-brightness stratification; dust indicators are sparse and not ground truth.
- Angular/view geometry, temporal sampling/compositing, spatial response/resampling and upstream calibration harmonization remain plausible interacting mechanisms, not individually proven causes.

## Reproduction and preservation

- Script: scripts/audit_exact_syria_platform_bias_decomposition_20261207.py
- Inputs: 58 NOAA-20 polygon subsets, matched Suomi-NPP HDF5 granules, saved ADM1 masks and existing inventory.
- Raw inputs, accepted production outputs, radiance values and masks were not modified.
