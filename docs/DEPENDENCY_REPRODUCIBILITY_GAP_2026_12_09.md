# Dependency reproducibility status — 9 December 2026

## Disposition

**A clean, isolated installation has not yet been demonstrated. Do not treat the workstation's installed packages as a project dependency lock, and do not publish an untested requirements file or CI workflow as if it were reproducible.**

## Static source inventory

A read-only AST scan of the repository's `scripts/` and `tests/` trees found:

- 610 Python files scanned; 610 parsed successfully.
- 18 third-party import roots, mapped to 18 direct distribution names.
- 68 installed distributions in the observed transitive dependency closure.
- 45 dynamic import sites, which may introduce dependencies not visible from ordinary import statements.
- No missing core-analysis import roots in the audited core-analysis scope.
- One unresolved transitive requirement in the observed environment: `annotated-types>=0.6.0`, required by the installed `pydantic` distribution. This finding needs validation in a clean resolver run; it is not, by itself, proof that every project execution path fails.

The observed third-party import roots are: `PIL`, `affine`, `arabic_reshaper`, `bidi`, `geopandas`, `h5py`, `matplotlib`, `numpy`, `packaging`, `pandas`, `planetary_computer`, `pyhdf`, `pyproj`, `pytest`, `rasterio`, `requests`, `scipy`, and `shapely`.

The selected core-analysis path imports `geopandas`, `h5py`, `numpy`, and `rasterio`; the selected test scope imports `numpy` and `pytest`. This scoped result is not a substitute for the full repository inventory above.

## Packaging gap

The repository currently has no tracked `pyproject.toml`, `setup.py`, `setup.cfg`, `tox.ini`, `pytest.ini`, requirements file, Conda environment specification, or dependency lockfile among the audited packaging candidates. Consequently, there is no project-owned, versioned installation contract to install in a clean environment.

The 68 observed transitive versions describe one workstation at one point in time. They are not compatibility bounds, a resolver result, or a lockfile. The workstation's global `pip check` also reports environment-wide conflicts and invalid-distribution warnings; these were not repaired because they affect a shared Python installation and have not been attributed to this project’s core dependency set.

## Verification boundary

- Source parsing completed without syntax errors.
- The public source-clone test run is documented separately in `PUBLIC_CLONE_TESTING.md`.
- A clean isolated installation and end-to-end test run have **not** been completed.
- No package was installed, upgraded, removed, or downgraded as part of this audit.
- No raw HDF5, production output, private evidence, or scientific result was modified.

## Required next gate

1. Establish a project-owned dependency specification from reviewed import scopes and supported Python/platform targets; distinguish core analysis, acquisition, reporting, and optional research tools rather than treating every historical script as one mandatory runtime.
2. Resolve and pin dependencies in a disposable clean environment, including transitive requirements and platform markers.
3. Run the public-clone suite in that environment and retain the resolver/install log, exact Python version, lock hash, and pytest output.
4. Only then add a CI workflow that installs the reviewed specification and runs the agreed test matrix.

Until those gates pass, PR #10 remains reviewable but is not ready for a reproducibility/CI sign-off. The scientific project status remains `PARTIALLY_COMPLETE`.
