# Syrian Nighttime Lights Monitoring

**Release status: `PARTIALLY_COMPLETE`.** This is a qualified research/release candidate, not an operationally certified service and not a ministry-approved product.

A geospatial research project for monthly and daily VIIRS nighttime-light analysis across Syria's 14 governorates. The 29-month historical monthly series is one study stream within a broader project that also includes October 2026 daily VIIRS diagnostics, platform comparisons, snow/cryosphere, aerosol/dust, processing provenance, spatial context and publication outputs.

## Current scientific position

- **Exact Syria platform comparison (January 2023–May 2025):** 31,038,816 pixel-month positions; 31,037,777 valid paired observations; 30,719,216 strict QA0/common-Land-Water pairs. NOAA-20 minus Suomi-NPP mean difference is -0.0755568 nW/(cm² sr) for all valid pairs and -0.0752855 for the strict subset. Bias is non-uniform; no correction is validated.
- **Snow:** spatial associations are documented, but independent ground validation and causal attribution are not established. No snow mask or correction is applied.
- **Dust:** MAIAC/MCD19A2, regional AERONET, MERRA-2 and EarthCARE evidence provide context only; independent Syrian nighttime ground validation is not established. No dust correction is applied.
- **LUT/provenance:** sampled daily NOAA-20 SDR InputPointer lineage is partly reconciled. The exact monthly PGE556 2.0.5 sub-build and monthly Land/Water Mask build remain unverified.
- **PIP thresholds:** retain all nine scenarios; no universal physical lit/urban threshold is designated.

## October 2026 source-grid study (V7)

The 17–20 October A1/L1B diagnostic covers 16 A1 granules, 31 A1-to-swath uses, 17 selected geolocation swaths and 2,603,262 unique Syria grid cells. HDF-EOS latitude/longitude vectors are treated as upper/left cell edges, not pixel centres. For the L1B QA0 nearest-pixel comparison, 99.484% of pairs differ by no more than 0.0001 nW/(cm² sr), while p99.9 absolute error is 0.411 and the maximum is 303.745. The long tail is retained and reported. This is within-platform source-radiance lineage evidence, not cross-platform calibration validation or proof of the full L2G selection rule.

An independent public MVCM CLDMSK case-control comparison includes 452 tail cases, 452 matched controls and 13 public comparison granules. Aggregate associations do not establish that cloud screening caused L2G pixel selection. The public CLDMSK product is not the original A1-declared VCM input and is not treated as an equivalent substitute.

## Release and evidence documents

- [Final project-wide closure report](docs/release_candidate_2026_11/FINAL_CLOSURE_REPORT_2026_12_09.md)
- [Scientific gate decision — 9 December 2026](docs/release_candidate_2026_11/SCIENTIFIC_GATE_DECISION_2026_12_09.md)
- [October 2026 study details](docs/release_candidate_2026_11/OCTOBER_2026_STUDY.md)
- [Project study register](docs/PROJECT_STUDY_REGISTER_2026_12_09.md)
- [Public repository and reproducibility scope](docs/release_candidate_2026_11/PUBLIC_REPOSITORY_SCOPE.md)
- [Public-clone test results and skip policy](docs/PUBLIC_CLONE_TESTING.md)
- [Dependency reproducibility gap and CI readiness](docs/DEPENDENCY_REPRODUCIBILITY_GAP_2026_12_09.md)
- [CI direct dependency input](requirements-ci.txt), [resolved CI version snapshot](requirements-ci.lock), [SHA-256 hash lock](requirements-ci.hash.lock), and [GitHub Actions workflow](.github/workflows/public-source-tests.yml)
- [Archived long-form README chronology](docs/archive/README_HISTORICAL_SNAPSHOT_2026_12_09.md)
- [Issue 871 Collection 2 lineage decision](docs/release_candidate_2026_11/ISSUE871_COLLECTION2_LINEAGE_DECISION_2026_12_08.md)

## Data availability and reproducibility

This public repository is source-and-documentation only. The `data/` and `outputs/` trees, raw NASA/NOAA granules, generated evidence, local manifests and credentials are intentionally excluded. A public clone therefore cannot reproduce the numerical results from source code alone. See the [public repository scope](docs/release_candidate_2026_11/PUBLIC_REPOSITORY_SCOPE.md) for required inputs and the V7 reproduction path.

The principal V7 script is `scripts/analyze_a1_l1b_to_a1_grid_collocation_oct17_20_v7.py`. It requires the registered October raw inputs, selected-swath register and Syria ADM0 boundary in the local project layout.

## Verification checkpoint

- Latest focused regression after closure integration: **46 passed, 0 failed, 1 third-party deprecation warning**.
- Latest recorded private-workspace full-suite checkpoint: **963 passed, 0 failed, 0 errors, 16 warnings** (before the final documentation-only corrections).
- Clean public source clone: **434 passed, 531 skipped, 0 failed, 16 warnings** in 47.80 seconds. Evidence-dependent tests skip explicitly because their private data/outputs are excluded.
- GitHub Actions public-clone CI previously passed on a clean Ubuntu 24.04 / Python 3.13.18 runner: **434 passed, 531 skipped, 0 failed, 15 warnings** in 14.45 seconds; `pip check` passed and all 68 locked package versions matched `pip freeze`. The 68-package SHA-256 lock passed `pip install --require-hashes` and `pip check` in hosted run 48368816876; tests returned **434 passed, 531 skipped, 0 failed, 15 warnings**. A follow-up CI assertion now checks the exact 68-package `pip freeze` match.
- All 39 newly published Python scripts/tests pass targeted Ruff checks and Ruff formatting. Repository-wide Ruff remains non-clean: 404 findings and 62 older files requiring formatting; no repository-wide lint pass is claimed.

The local evidence manifest v456 records 5,229 verified artifacts with zero missing paths and zero hash mismatches. That manifest is retained locally and is not part of this public source repository.

## Change control

No raw input, production radiance value, mask or correction factor was changed during this closure integration. No cross-platform, snow or dust correction is authorized. The project remains **PARTIALLY_COMPLETE** until the stated scientific and provenance limitations are resolved.
