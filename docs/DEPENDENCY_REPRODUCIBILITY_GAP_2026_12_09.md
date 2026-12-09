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

- `requirements-ci.txt` records exact direct package versions observed in the audited Python 3.13 workstation environment.
- `.github/workflows/public-source-tests.yml` creates a clean Ubuntu 24.04 / Python 3.13 runner, installs those direct requirements, runs `pip check`, and executes the public source-clone pytest suite with third-party pytest plugin autoload disabled.
- PyHDF 0.11.7 publishes a CPython 3.13 manylinux x86-64 wheel, so the HDF4 Python binding has a compatible binary distribution for this runner. See the [PyPI release files](https://pypi.org/project/pyhdf/0.11.7/).

These are a first CI bootstrap, not a complete dependency lock. `requirements-ci.txt` pins direct packages only; pip still resolves transitive dependencies at install time. The workflow has been committed but its first GitHub-hosted run has not yet been observed. Until it passes, do not claim clean installation success.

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

1. Observe the first GitHub Actions run; resolve any actual wheel, resolver, `pip check`, or test failures rather than guessing.
2. Capture the runner's resolved transitive package set and generate a reviewed, hash-checked lock for the CI test scope.
3. Keep the public source-clone CI scope separate from the complete private evidence-backed scientific test environment.
4. Only after the lock and CI matrix are validated, sign off the reproducibility gate and decide whether PR #10 is ready to merge.

Until those gates pass, PR #10 remains reviewable but is not ready for a reproducibility sign-off. The scientific project status remains `PARTIALLY_COMPLETE`.
