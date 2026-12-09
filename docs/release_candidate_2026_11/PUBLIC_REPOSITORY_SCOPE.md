# Public repository and reproducibility scope

## What is published

This repository publishes Python source code, selected regression tests, study registers, scientific decision records and the qualified closure report.

## What is not published

The following are deliberately excluded from GitHub by `.gitignore`:

- `data/`: raw NASA/NOAA granules, boundaries, acquisition manifests, intermediate data, local inventories and closure evidence.
- `outputs/`: generated CSV/JSON/Markdown results, maps, plots and derived tables.
- `.env` and other environment files: credentials, tokens and machine-specific settings.
- Local logs, backups, temporary files and binary scientific data.

The exclusion is intentional. A source-only public clone is not a complete data package and cannot reproduce the numerical results without the registered local inputs and evidence.

## Reproducing the October 2026 V7 source-grid diagnostic

The main script is:

`scripts/analyze_a1_l1b_to_a1_grid_collocation_oct17_20_v7.py`

It expects the local October study inputs under `data/raw/new_study_2026/`, the selected-swath register under `outputs/new_study_2026/`, and the Syria ADM0 boundary at `data/raw/boundaries/unzipped/syr_admin0.shp`. It writes its JSON and Markdown outputs under `outputs/new_study_2026/`.

The script requires Python packages including NumPy, h5py, GeoPandas and Shapely. The public repository does not distribute these input data or credentials. Obtain and validate the source granules through their authoritative NASA/NOAA archive routes and preserve the associated acquisition manifests and SHA-256 records before running the analysis.

The V7 registration rule treats HDF-EOS latitude/longitude coordinate vectors as upper/left cell edges. The corresponding cell centres are offset half a cell south/east. The script maps L1B source pixel centres into A1 cells, applies the exact Syria ADM0 polygon to A1 cell centres, and gates by the A1 Granule pointer index. It is a nearest-pixel diagnostic, not proof of the complete L2G source-pixel selection algorithm.

## Tests

The 12 October-study regression modules are included. They automatically skip in a clean public clone when the local October `data/raw` and `outputs` evidence trees are absent. A collection hook also skips other modules that assert against private evidence snapshots or generated analytical outputs; on the private project workspace, this hook is inactive and the evidence-backed tests continue to execute.

The clean public source-only worktree completed with **434 passed, 531 skipped, 0 failed and 16 warnings** in 47.80 seconds. The skips are explicit and correspond to private evidence/data that is intentionally not distributed. The latest hosted GitHub Actions run [48371036536](https://github.com/fahad0samara/Syrian-Nighttime-Lights-Monitoring/actions/runs/48371036536) independently passed hash-locked installation, `pip check`, exact dependency comparison (**68/68**) and the public-clone tests (**434 passed, 531 skipped, 0 failed, 15 warnings**). With the local evidence present, the focused 9 December regression set passed **46 tests, 0 failures and 1 third-party deprecation warning**.

The latest recorded private-workspace full-suite checkpoint is 963 passed, 0 failed, 0 errors and 16 warnings; it predates the final documentation-only corrections. All 39 newly published Python files pass targeted Ruff check and Ruff format. Repository-wide Ruff remains non-clean (404 findings; 62 older files requiring formatting) and is not represented as a passing gate.
