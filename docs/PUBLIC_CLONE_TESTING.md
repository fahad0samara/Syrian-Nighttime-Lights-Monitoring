# Testing a public source clone

## Scope

The public GitHub repository intentionally excludes the project's local `data/`, raster/vector inputs, generated readiness evidence, and private closure registry. Consequently, the complete test suite is **not expected to pass in a source-only clone**. Many tests validate exact project-specific counts, reconciliations, and evidence files; they cannot be meaningfully evaluated when those inputs are absent.

## Reproduce collection

From the repository root:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
python -m pytest --collect-only -q
```

A clean public clone collected 932 tests on 2026-12-07. Collection confirms that test modules can be discovered; it does not establish that evidence-dependent tests can execute.

## Self-contained test subset

A deliberately selected subset of import-safety, denominator-semantics, boundary-integrity, and wording tests was run in the public clone:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
python -m pytest -q --tb=short tests/test_additional_closure_scripts_import_safety.py tests/test_inspect_boundaries_import_safety.py tests/test_qa_num_cross_tab_spatial_import_safety.py tests/test_reconcile_snow_summaries_import_safety.py tests/test_viirs_spatial_pilot_parity_import_safety.py tests/test_project_monthly_inventory_import_safety.py tests/test_pip_sensitivity_denominator_semantics.py tests/test_boundary_hash_report_wording.py tests/test_tile_boundary_spatial_integrity.py
```

Observed on 2026-12-07: **14 passed**, with one third-party Python 3.13 deprecation warning. Ruff checks on these nine test modules also passed. This is a useful portable subset, not a substitute for the complete data-dependent suite.

## Full-suite observation

On the public verification clone, after the portability updates through commit `7094d36`:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
python -m pytest -q --tb=short -r fE
```

Observed result: **600 passed, 22 skipped, 306 failed, 4 errors**. The failures are not a valid project-wide regression verdict: the clone does not contain the local evidence tree or required geospatial/data assets. Examples include `data/readiness/project_closure_2026_11` JSON/CSV evidence, `data/processed/boundaries/syria_adm.gpkg`, and monthly release-candidate inputs.

Some tests that explicitly depend on private evidence now skip with a clear reason when that evidence is absent. This is intentionally not a blanket policy: remaining tests are not silently skipped, because doing so could hide genuine code regressions. A failure in this clone must be classified from its traceback before it is attributed to missing data or to a code defect.

## Correct validation environments

- **Source-only public clone:** use collection, syntax checks, Ruff, and tests whose fixtures are self-contained. Treat the full-suite result above as a source-clone limitation, not as a clean full-project pass.
- **Complete project workspace:** run the full suite only where the corresponding local source data, generated evidence, and geospatial assets are present. Preserve the raw pytest output and record the exact workspace/revision.
- **Release evidence:** never manufacture placeholder CSV/JSON/geospatial files to make evidence assertions pass. Do not convert missing evidence into a pass.

## Current interpretation

The public source repository is reviewable and its tests are discoverable, but the public clone is not a self-contained, clean-room reproducibility package. The full scientific/evidence test suite must be evaluated in the complete project workspace. This document does not change the project's `PARTIALLY_COMPLETE` release status.
