# Dependency reproducibility status — 9 December 2026

## Disposition

**A clean, isolated installation has not yet been demonstrated.** A first public-clone CI bootstrap has now been added, but its GitHub Actions run must pass before installation or CI readiness can be signed off.

## Static source inventory

A read-only AST scan of the repository's `scripts/` and `tests/` trees found:

- 610 Python files scanned; 610 parsed successfully.
- 18 third-party import roots, mapped to 18 direct distribution names.
- 68 installed distributions in the observed transitive dependency closure.
- 45 dynamic import sites, which may introduce dependencies not visible from ordinary import statements.
- No missing core-analysis import roots in the audited core-analysis scope.
- One unresolved transitive requirement in the observed environment: `annotated-types>=0.6.0`, required by the installed `pydantic` distribution. This finding needs validation in a clean resolver run; it is not, by itself, proof that every project execution path fails.

The observed third-party import roots are: `PIL`, `affine`, `arabic_reshaper`, `bidi`, `geopandas`, `h5py`, `matplotlib`, `numpy`, `packaging`, `pandas`, `planetary_computer`, `pyhdf`, `pyproj`, `pytest`, `rasterio`, `requests`, `scipy`, and `shapely`. `PIL` maps to the `Pillow` distribution.

The selected core-analysis path imports `geopandas`, `h5py`, `numpy`, and `rasterio`; the selected test scope imports `numpy` and `pytest`. The separate AST scan of 207 test files found ten third-party roots directly imported by test modules; tests also import project scripts dynamically, so that ten-package count is not a complete runtime dependency list.

## CI bootstrap added — not yet validated

- `requirements-ci.txt` records the 18 direct package versions observed in the audited Python 3.13 workstation environment.
- `requirements-ci.lock` records the 68 exact package versions resolved by the first clean GitHub runner. It is a platform-specific version snapshot for Ubuntu 24.04 x86-64 / CPython 3.13.18; it does not yet include artifact hashes.
- `.github/workflows/public-source-tests.yml` now installs the 68-package snapshot, runs `pip check`, records `pip freeze`, and executes the public source-clone pytest suite with third-party pytest plugin autoload disabled.
- The first GitHub-hosted run (Python 3.13.18 on Ubuntu 24.04.5) installed all 18 direct pins successfully; `pip check` passed; the public suite returned **434 passed, 531 skipped, 0 failed, 15 warnings** in 19.23 seconds. Its clean `pip freeze` output contained 68 packages, including `annotated-types==0.8.0`, resolving the missing transitive package seen in the shared workstation inventory. [Run 48365607441](https://github.com/fahad0samara/Syrian-Nighttime-Lights-Monitoring/actions/runs/48365607441).
- That first run exposed a Node.js 20 deprecation annotation from the older action major versions. The workflow has since been updated to `actions/checkout@v6` and `actions/setup-python@v6`; the updated action versions are awaiting their own run.
- PyHDF 0.11.7 publishes a CPython 3.13 manylinux x86-64 wheel, so the HDF4 Python binding has a compatible binary distribution for this runner. See the [PyPI release files](https://pypi.org/project/pyhdf/0.11.7/).

This is a validated clean public-clone installation and test run for the initial CI definition. The 68-package `requirements-ci.lock` snapshot pins the complete observed transitive version set for the runner platform, but does not yet verify wheel/source artifact hashes. The revised workflow now installs this snapshot; its first run against the lock file is pending.

## Packaging gap

The repository has no canonical application package metadata or complete transitive lockfile. `requirements-ci.txt` is intentionally scoped to the public source-clone test runner; it is not a supported installation recipe for all acquisition, reporting, mapping, or research workflows. The 68 observed transitive versions describe one workstation at one point in time. They are not compatibility bounds or a reproducible lock.

The workstation's global `pip check` also reports environment-wide conflicts and invalid-distribution warnings; these were not repaired because they affect a shared Python installation and have not been attributed to this project's core dependency set.

## Verification boundary

- Source parsing completed without syntax errors.
- The public source-clone test run on the workstation is documented separately in `PUBLIC_CLONE_TESTING.md`.
- A clean isolated installation and end-to-end test run have **not** yet been completed.
- No package was installed, upgraded, removed, or downgraded on the workstation as part of this audit.
- No raw HDF5, production output, private evidence, or scientific result was modified.

## Required next gate

1. Confirm the revised Node.js 24-compatible action versions pass on the next PR run.
2. Confirm that installing `requirements-ci.lock` reproduces the same 68-package set and test result.
3. Add package artifact hashes to the reviewed lock and verify a `--require-hashes` installation.
4. Keep the public source-clone CI scope separate from the complete private evidence-backed scientific test environment; only then sign off reproducibility and reconsider PR #10 merge readiness.

Until those gates pass, PR #10 remains reviewable but is not ready for a reproducibility sign-off. The scientific project status remains `PARTIALLY_COMPLETE`.
