# Syrian Nighttime Lights Monitoring — scientific closure status

**Checkpoint:** 8 December 2026  
**Release disposition:** `PARTIALLY_COMPLETE`  
**Scope:** research and release-candidate evidence; not an operational or ministry-approved product.

## Exact-Syria monthly platform comparison

The comparison covers 29 months and an exact Syria ADM1 footprint of **31,038,816 pixel-month positions**. Two populations must be kept distinct:

| Population | Matched pairs | NOAA-20 minus Suomi-NPP mean | MAE | RMSE |
|---|---:|---:|---:|---:|
| All valid paired observations | 31,037,777 | -0.0755568064 | 0.1695944860 | 5.8747124231 |
| Strict QA0 and common Land/Water | 30,719,216 | -0.0752854610 | 0.1689386733 | 5.8518945930 |

All radiance statistics are in nW/cm^2/sr. The values above are descriptive differences, not a validated harmonization or correction. The wider 66.79-million-pair bounding-window analysis is a different spatial population and must not be substituted for the exact-Syria results.

## Interpretation and remaining gates

- **Calibration provenance:** the examined 58/58 monthly granules on each platform expose PGE556 2.0.5 and `NPP_PR46A3 2.0.0`; the metadata does not expose the 2.0.5-0 versus 2.0.5-1 build suffix. Use of the specific Land/Water-mask fix therefore remains unconfirmed.
- **Snow:** spatial exposure is associated with more negative residuals in many comparable strata, but this is not causal attribution or a transferable correction. Independent ground validation remains open.
- **Dust:** available MAIAC/MERRA-2 evidence is contextual and event-specific; independent Syrian ground truth is unavailable. Causal attribution remains open.
- **Platform comparability:** exact-Syria descriptive decomposition is complete, but the physical cause of the residual remains unresolved.
- **PIP threshold:** retain all evaluated threshold scenarios; no single universal physical cutoff is designated.
- **Land/Water and QA semantics:** keep coastal class 5 separate; keep QA and Num as distinct fields.

No radiance correction factor, snow correction, or dust correction has been applied. Do not infer causality from association or from archive metadata alone.

## Reproducibility boundary

The public source repository intentionally excludes local `data/`, raw HDF5/raster inputs, and generated closure evidence. The complete evidence-dependent test suite therefore cannot be certified from a source-only clone. Use the complete local project workspace for evidence-backed regression tests; use the documented portable subset for public-clone checks. Missing evidence must not be replaced with placeholders or silently treated as a pass.

## Correction note

Some 8 December working summaries assigned the all-valid-pairs statistics to the strict QA0/common-Land-Water population. This note corrects that labeling using the original exact-Syria decomposition summary. The two populations and their values are listed separately above.
