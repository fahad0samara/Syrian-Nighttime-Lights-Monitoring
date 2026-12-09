# Testing a public source clone

## Scope

The public GitHub repository intentionally excludes the project's local data/, raster/vector inputs, generated readiness evidence, and private closure registry. The complete evidence-backed test suite therefore cannot run in a source-only clone. Evidence-dependent tests are not silently converted into passes: the public-clone pytest hook marks tests that assert against missing local evidence as skipped, with an explicit reason.

The hook is active only when the private October evidence roots are absent. It is inactive in the complete project workspace, where the registered data and outputs are available and the full evidence-backed tests continue to execute.

## Reproduce the public-clone full-suite check

From the repository root, run:

    $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
    python -m pytest -q --tb=no

Observed on 9 December 2026 in the clean v456 source-only worktree (latest rerun):

**434 passed, 531 skipped, 0 failed, 16 warnings** in 47.80 seconds.

The skips cover tests that require private local data, generated CSV/JSON/raster evidence, or the closure registry. A mixed legacy module (scripts/test_indicators_semantics.py) is handled at test-item granularity: its 20 self-contained unit tests execute, while only the one test requiring the private Syria GeoPackage is skipped. The 434 passing tests execute source-level, import-safety, output-guard and self-contained checks. The 16 warnings are third-party deprecations and existing legacy invalid-escape SyntaxWarnings.

## GitHub Actions public-clone check

The workflow `.github/workflows/public-source-tests.yml` runs on pull requests, pushes to `main`, and manual dispatch. It uses Ubuntu 24.04 and Python 3.13, installs the 68-package resolved snapshot in `requirements-ci.lock` (generated from the direct inputs in `requirements-ci.txt`), runs `pip check`, records the resolved package set with `pip freeze`, then executes the same public-clone pytest suite. The first hosted run passed: **434 passed, 531 skipped, 0 failed, 15 warnings** in 19.23 seconds (run [48365607441](https://github.com/fahad0samara/Syrian-Nighttime-Lights-Monitoring/actions/runs/48365607441)). The workflow uses Node.js 24-compatible action versions and installs the 68-package version snapshot. The second hosted run verified all 68 pinned versions exactly, passed `pip check`, and again returned **434 passed, 531 skipped, 0 failed, 15 warnings** in 17.60 seconds (run [48366461092](https://github.com/fahad0samara/Syrian-Nighttime-Lights-Monitoring/actions/runs/48366461092)). The snapshot pins versions but does not yet include artifact hashes. See `DEPENDENCY_REPRODUCIBILITY_GAP_2026_12_09.md` for the dependency limitations and next gate.

## Focused October 2026 regression

The 12 October-study regression modules are included. They automatically skip in a clean public clone when the local October data/raw and outputs evidence trees are absent. With the complete local evidence present, the focused A1/L1B, public CLDMSK, geolocation, platform-bias, project-inventory and closure-documentation regression set passed **46 tests, 0 failures and 1 third-party deprecation warning** on 9 December 2026.

## Complete project workspace

The latest recorded private-workspace full-suite checkpoint is **963 passed, 0 failed, 0 errors and 16 warnings**. That checkpoint predates the final documentation-only corrections. It must not be conflated with the public-clone run above: the latter skips evidence-dependent tests because the corresponding local files are not distributed.

Run the full scientific/evidence suite only where the corresponding source data, generated evidence, geospatial assets and local closure registry are present. Preserve the raw pytest output and record the exact workspace/revision.

## Reproducibility boundary

- Do not manufacture placeholder CSV/JSON/geospatial files to make evidence assertions pass.
- Do not turn missing evidence into a pass.
- A public source clone is reviewable and has a passing source-only test run, but it is not a self-contained, clean-room scientific reproduction package.
- The local v456 artifact manifest (5,229 verified entries) remains in the private evidence store and is not published with the source repository.
- The project release status remains PARTIALLY_COMPLETE.
