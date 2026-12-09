# Dependency reproducibility status — 9 December 2026

## Disposition

**A clean, isolated installation and test run have now been demonstrated for the public source-clone scope on GitHub Actions.** The broader private evidence-backed scientific workspace is a separate environment and has not been validated by this public CI job.

## Static source inventory

A read-only AST scan of the repository's `scripts/` and `tests/` trees found:

- 610 Python files scanned; 610 parsed successfully.
- 18 third-party import roots, mapped to 18 direct distribution names.
- 68 installed distributions in the observed transitive dependency closure.
- 45 dynamic import sites, which may introduce dependencies not visible from ordinary import statements.
- No missing core-analysis import roots in the audited core-analysis scope.
- The shared workstation inventory reported `annotated-types>=0.6.0` as missing from the installed `pydantic` dependency chain. The clean GitHub runner resolved and installed `annotated-types==0.8.0`, and `pip check` passed; this was a workstation-environment gap, not a blocker for the public CI dependency set.

The observed third-party import roots are: `PIL`, `affine`, `arabic_reshaper`, `bidi`, `geopandas`, `h5py`, `matplotlib`, `numpy`, `packaging`, `pandas`, `planetary_computer`, `pyhdf`, `pyproj`, `pytest`, `rasterio`, `requests`, `scipy`, and `shapely`. `PIL` maps to the `Pillow` distribution.

The selected core-analysis path imports `geopandas`, `h5py`, `numpy`, and `rasterio`; the selected test scope imports `numpy` and `pytest`. The separate AST scan of 207 test files found ten third-party roots directly imported by test modules; tests also import project scripts dynamically, so that ten-package count is not a complete runtime dependency list.

## CI bootstrap and hash lock — validation pending

- `requirements-ci.txt` records the 18 direct package versions observed in the audited Python 3.13 workstation environment.
- `requirements-ci.lock` preserves the 68 exact package versions resolved by the clean GitHub runner. It remains the readable version-only reference snapshot for Ubuntu 24.04 x86-64 / CPython 3.13.18.
- `requirements-ci.hash.lock` pins the same 68 distributions and includes 1,201 SHA-256 digests collected from the PyPI release metadata for every published file of each exact version. The hashes are candidates until a clean runner successfully installs the selected artifacts with `pip --require-hashes`; that install is the integrity check, not the metadata lookup itself.
- `.github/workflows/public-source-tests.yml` now installs the 68-package hash lock with `pip --require-hashes`, runs `pip check`, records `pip freeze`, verifies the exact 68-distribution lock against that freeze output, and executes the public source-clone pytest suite with third-party pytest plugin autoload disabled.
- The first GitHub-hosted run (Python 3.13.18 on Ubuntu 24.04.5) installed all 18 direct pins successfully; `pip check` passed; the public suite returned **434 passed, 531 skipped, 0 failed, 15 warnings** in 19.23 seconds. Its clean `pip freeze` output contained 68 packages, including `annotated-types==0.8.0`, resolving the missing transitive package seen in the shared workstation inventory. [Run 48365607441](https://github.com/fahad0samara/Syrian-Nighttime-Lights-Monitoring/actions/runs/48365607441).
- The workflow was updated to `actions/checkout@v6` and `actions/setup-python@v6` to remove the Node.js 20 deprecation annotation. The second hosted run installed `requirements-ci.lock`, passed `pip check`, and reproduced all 68 pinned package versions exactly (`pip freeze` comparison: 68/68 match). The suite again returned **434 passed, 531 skipped, 0 failed, 15 warnings**, this time in 17.60 seconds. [Run 48366461092](https://github.com/fahad0samara/Syrian-Nighttime-Lights-Monitoring/actions/runs/48366461092). No Node.js 20 deprecation annotation appeared in that run. A third documentation-only hosted run also passed with **434 passed, 531 skipped, 0 failed, 15 warnings** in 14.45 seconds. [Run 48366864033](https://github.com/fahad0samara/Syrian-Nighttime-Lights-Monitoring/actions/runs/48366864033).
- PyHDF 0.11.7 publishes a CPython 3.13 manylinux x86-64 wheel, so the HDF4 Python binding has a compatible binary distribution for this runner. See the [PyPI release files](https://pypi.org/project/pyhdf/0.11.7/).

The earlier successful hosted runs validated exact-version installation from `requirements-ci.lock`, `pip check`, and the public-clone test result. The workflow now installs `requirements-ci.hash.lock` with `--require-hashes`; the new hosted run must pass before this hash-lock gate is considered closed.

## Packaging gap

The repository has no canonical application package metadata or hash-verified, cross-platform lockfile. `requirements-ci.txt` is intentionally scoped to the public source-clone test runner; it is not a supported installation recipe for all acquisition, reporting, mapping, or research workflows. `requirements-ci.lock` is a validated, exact-version snapshot for Ubuntu 24.04 x86-64 / Python 3.13.18, not a universal lock for every platform or project workflow.

The workstation's global `pip check` also reports environment-wide conflicts and invalid-distribution warnings; these were not repaired because they affect a shared Python installation and have not been attributed to this project's core dependency set.

## Verification boundary

- Source parsing completed without syntax errors.
- The public source-clone test run on the workstation is documented separately in `PUBLIC_CLONE_TESTING.md`.
- A clean isolated public-clone installation, `pip check`, and full public-clone test run have completed successfully on GitHub Actions. The complete private evidence-backed scientific environment has not been installed or tested by this CI workflow.
- No package was installed, upgraded, removed, or downgraded on the workstation as part of this audit.
- No raw HDF5, production output, private evidence, or scientific result was modified.

## Remaining reproducibility gates

1. Complete the hosted `pip install --require-hashes` run and confirm `pip check`, all 68 exact versions, and the public-clone tests.
2. Keep the public source-clone CI scope separate from the complete private evidence-backed scientific test environment.
3. Decide whether broader Python/platform coverage is required before CI sign-off; current validation target is Ubuntu 24.04 x86-64 / Python 3.13 only.
4. Only then sign off the reproducibility scope and reconsider PR #10 merge readiness.

The hash-locked install, `pip check`, exact dependency comparison, and public-clone test suite all passed in hosted run 48369384455. The workflow verified **68/68 exact distributions** against `pip freeze`; pytest returned **434 passed, 531 skipped, 0 failed, 15 warnings** in 21.42 seconds. [Run 48369384455](https://github.com/fahad0samara/Syrian-Nighttime-Lights-Monitoring/actions/runs/48369384455). PR #10 remains reviewable and is not being merged. The scientific project status remains `PARTIALLY_COMPLETE`.
