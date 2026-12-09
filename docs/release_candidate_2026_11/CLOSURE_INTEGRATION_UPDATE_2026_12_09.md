> **Public repository scope:** this GitHub repository publishes source code and documentation only. The local `data/` and `outputs/` trees, raw NASA granules, generated tables, private evidence inventories and the local closure manifest are intentionally excluded by `.gitignore`. Paths to those artifacts in the reports identify the local evidence store; they are not files distributed in a public clone. No credentials or access tokens are included.
# Closure integration update — 9 December 2026

**Release status remains PARTIALLY_COMPLETE.** This update synchronizes the 9 December scientific-gate disposition and the October 2026 upstream A1/L1B diagnostic with the main closure report and study register. It does not replace earlier dated findings.

## Scientific-gate disposition

- **Snow:** association only; causal effect not established. Do not mask snow pixels or adjust radiance.
- **Dust:** not independently validated against Syrian nighttime ground truth; causal effect not established. MCD19A2 and MERRA-2 remain exploratory context only.
- **LUT provenance:** sampled daily NOAA-20 SDR InputPointer provenance is partly established; the exact monthly PGE556 sub-build and monthly LWM build remain unverified.
- **Platform bias:** exact-Syria NOAA-20 minus Suomi-NPP bias is quantified (strict QA0/common-LWM mean **-0.07529 nW/cm²/sr**), but causal attribution is not established. No additive or multiplicative correction is authorized.

Public decision record: [SCIENTIFIC_GATE_DECISION_2026_12_09.md](SCIENTIFIC_GATE_DECISION_2026_12_09.md). The detailed local evidence-store disposition remains under data/readiness/project_closure_2026_11/scientific_gate_final_disposition_2026_12_09/.

## October 2026 A1/L1B source-grid result (V7)

The corrected HDF-EOS interpretation treats latitude/longitude coordinates as upper/left cell edges; cell centres are offset half a cell south/east. The 17–20 October V7 diagnostic covers 16 A1 granules, 31 A1-to-swath uses, 17/17 selected geolocation swaths and 2,603,262 unique Syria A1 cells. For L1B QA0 nearest-pixel matches, MAE is 0.001973 nW/(cm² sr), RMSE 0.252809 and Pearson r 0.999749; 99.484% are within 0.0001 and 99.983% within 1.0 nW/(cm² sr). The p99.9 absolute error is 0.411 and the maximum is 303.745. The long tail remains material. This is within-platform source-radiance lineage evidence for four days, not cross-platform calibration validation and not proof of the complete L2G selection algorithm.

Reproduction: python scripts/analyze_a1_l1b_to_a1_grid_collocation_oct17_20_v7.py. Evidence: outputs/new_study_2026/A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V7.md and .json.

## Independent public CLDMSK case-control screen

The 17–20 October sample contains 452 residual-tail cases and 452 matched controls from 13 verified public MVCM granules. Aggregate clear classification was 406/452 cases versus 384/452 controls (matched OR 1.76, p=0.0183); cloud adjacency was 95/452 versus 130/452 (OR 0.62, p=0.0049). Effects weaken or become inconsistent by platform/day and are not significant in the 309-pair same-surface-only sensitivity. Selected-versus-nearest-centre comparisons within cases were not significant. The public MVCM product is not the A1-declared VNP35_L2/VJ135_L2 input mask; original VCM pointer coverage remains incomplete (39 unique referenced files versus 17 in the earlier acquisition manifest). Therefore this does not establish cloud-screening causality or the L2G source-pixel selection rule.

Evidence: outputs/new_study_2026/A1_PUBLIC_CLDMSK_CASE_CONTROL_INTERPRETATION_OCT17_20_V1.md. No substitute is treated as equivalent to the original VCM inputs.

## Current technical checkpoint

The existing closure_status.json records the 9 December full suite as **963 passed, 0 failed, 0 errors, 16 warnings** (114.54 seconds). This is a recorded completed run; this documentation synchronization did not rerun the historical suite. The authoritative local closure manifest is v456 (5,229/5,229 verified entries); it remains in the private local evidence store and is excluded from the public source repository. The project remains a qualified research/release candidate, not an operationally certified service or ministry-approved product.

## Data and change control

No raw HDF5/NetCDF inputs, production radiance arrays, monthly output tables, masks, or accepted scientific values were changed. No downloads, reprocessing, or correction factors were applied. Existing source-control changes were preserved; no commit, push, cleanup, or deletion was performed as part of this synchronization.


## Focused regression after closure integration

The targeted A1/L1B, public CLDMSK, geolocation, platform-bias, project-inventory and closure-documentation regression set completed with **46 passed, 0 failed, 1 third-party deprecation warning**. The manifest-pointer regression now follows the authoritative status pointer rather than hard-coding an obsolete historical manifest version. The original VCM status is documented as LICENSE_REQUIRED for the 17 entries in the earlier acquisition manifest; the separate pointer audit still identifies 39 unique referenced files, including 22 outside that manifest.
