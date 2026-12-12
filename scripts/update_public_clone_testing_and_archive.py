from pathlib import Path
import subprocess

R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring-release-v456")

old=subprocess.run(["git","show","HEAD:README.md"],cwd=R,capture_output=True,check=True).stdout.decode("utf-8-sig")
archive=R/"docs/archive/README_HISTORICAL_SNAPSHOT_2026_12_09.md"
archive.parent.mkdir(parents=True,exist_ok=True)
archive.write_text(
    "# Historical README snapshot — 9 December 2026\n\n"
    "> Archived from the base GitHub branch before the v456 release summary was introduced. "
    "This file preserves the earlier detailed chronology and dated checkpoints; it is not the current authoritative status. "
    "Use the repository-root README and the 9 December final closure report for current disposition.\n\n"
    + old.rstrip() + "\n",
    encoding="utf-8",
)

public_testing = """# Testing a public source clone

## Scope

The public GitHub repository intentionally excludes the project's local data/, raster/vector inputs, generated readiness evidence, and private closure registry. The complete evidence-backed test suite therefore cannot run in a source-only clone. Evidence-dependent tests are not silently converted into passes: the public-clone pytest hook marks tests that assert against missing local evidence as skipped, with an explicit reason.

The hook is active only when the private October evidence roots are absent. It is inactive in the complete project workspace, where the registered data and outputs are available and the full evidence-backed tests continue to execute.

## Reproduce the public-clone full-suite check

From the repository root, run:

    $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
    python -m pytest -q --tb=no

Observed on 9 December 2026 in the clean v456 source-only worktree:

**398 passed, 567 skipped, 0 failed, 16 warnings** in 52.64 seconds.

The skips cover test modules that require private local data, generated CSV/JSON/raster evidence, or the closure registry. The 398 passing tests still execute source-level, import-safety, output-guard and self-contained checks. The 16 warnings are third-party deprecations and existing legacy invalid-escape SyntaxWarnings.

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
"""
(R/"docs/PUBLIC_CLONE_TESTING.md").write_text(public_testing,encoding="utf-8")

p=R/"README.md"
s=p.read_text(encoding="utf-8")
needle="- [Public repository and reproducibility scope](docs/release_candidate_2026_11/PUBLIC_REPOSITORY_SCOPE.md)\n"
replace=needle+"- [Public-clone test results and skip policy](docs/PUBLIC_CLONE_TESTING.md)\n- [Archived long-form README chronology](docs/archive/README_HISTORICAL_SNAPSHOT_2026_12_09.md)\n"
if needle not in s: raise SystemExit("README link anchor missing")
p.write_text(s.replace(needle,replace,1),encoding="utf-8")
print("Archived historical README; updated public-clone test policy and linked both documents.")
