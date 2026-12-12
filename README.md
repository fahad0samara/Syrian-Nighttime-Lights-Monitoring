# Syrian Nighttime Lights Monitoring

**Current project disposition (12 December 2026): `CLOSED_WITH_LIMITATIONS`**  
**Scientific release status: `PARTIALLY_COMPLETE`**

This repository contains the analysis code, tests, methods, release documentation, and selected machine-readable closure evidence for a multi-year VIIRS Black Marble nighttime-lights study covering Syria's 14 governorates. Project execution and the bounded closure investigations are complete at the evidence available; this is not a claim that every scientific attribution or release gate has passed.

## Current scientific conclusions

- **NOAA-20 vs Suomi-NPP:** the exact Syria ADM1 comparison covers 29 months, 31,038,816 pixel-month positions, 31,037,777 valid pairs, and 30,719,216 strict QA0/common-Land-Water pairs. NOAA-20 minus Suomi-NPP mean bias is **-0.075285 nW/cm²/sr** (MAE **0.168939**, RMSE **5.851895**). The residual is heterogeneous; no single physical cause is identified from the current archive. Keep the platform series separate; do not blend or apply a correction.
- **Snow:** the available snow hypothesis screen does not establish a causal explanation for the national platform residual. No snow correction is applied. Localized effects are not universally excluded; same-day versus carried-forward MOD10A1F classification remains a limitation.
- **Dust:** the available dust/aerosol checks do not explain the national platform residual. No dust correction is applied; there is no independent in-country AERONET ground truth in the current archive.
- **LAADS / cloud mask:** VNP35_L2 is internal/non-public. Public CLDMSK_L2_SNPP v2.0 is a separate comparator and is not proven interchangeable with the internal VCM input.
- **Monthly processing provenance:** PGE556 2.0.5 / ProcessVersion 002 is confirmed for 58/58 paired month-tile records. The 2.0.5-0 versus 2.0.5-1 build suffix is not exposed by available granule metadata or the reviewed public PCR.
- **Issue 871 lineage:** 104/104 daily A2 and 4/4 monthly A3 metadata snapshots were retrieved. All 92 A1 issue-window granules are named by the August/September monthly A3 composites; all 4 local A3 HDF InputPointer sets match DAS exactly. The 210 linked SDR records include 146 older-LUT and 64 later-LUT references. This confirms named granule dependencies, not per-pixel radiometric contribution or causal impact.

## Authoritative closure status

### Authoritative closure status - 12 December 2026

- **Project disposition:** `CLOSED_WITH_LIMITATIONS`; scientific release remains `PARTIALLY_COMPLETE`.
- **Verification:** 977 passed, 0 failed, 0 errors, 16 warnings (10 December 2026) in 135.74 seconds. Focused closure/documentation suite: 19 passed, 0 failed, 0 errors (12 December 2026).
- **Current closure artifact manifest:** `data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_12_v467.json` (5390/5390 entries verified; SHA-256 sidecar valid; v466 retained as parent checkpoint; pointer in closure_status.json).
- **Independent validation boundary:** snow and dust are `NOT_INDEPENDENTLY_VALIDATED` against in-country ground truth; their hypothesis screens are nevertheless complete and do not support attributing the national platform residual to either factor.
- Phase4DO post-audit reconciliation added: final raw-HDF5 reconciliation is controlling evidence for affected monthly Land/Water outputs.
- Phase4DO current-script review fixed an overwrite hole: legacy fixed-path audit outputs are protected by output-collision guards.
- Isolated Phase4DO re-execution completed successfully: only the documented isolated evidence scope is claimed; no full clean-environment pipeline rerun is claimed.
- Area-method sensitivity was quantified against WGS84 geodesic areas; retain the documented method and sensitivity bounds.

Historical checkpoint retained for audit trail: **Authoritative closure checkpoint - 9 December 2026**. Earlier no-overlap / no-NOAA-20 statements in dated records are historical checkpoints and are superseded by the completed 29-month exact-Syria comparison.

## Closure evidence

- Current closure status: `data/readiness/project_closure_2026_11/closure_status.json`.
- Final closure reconciliation: `data/readiness/project_closure_2026_11/FINAL_PROJECT_CLOSURE_RECONCILIATION_2026_12_10.md`.
- Issue 871 A2/A3 evidence: `data/readiness/project_closure_2026_11/snpp_issue871_a2_a3_downstream_das_2026_12_12/` (108 DAS snapshots, crosswalk, summary, README and SHA-256 inventory).

The full manifest is an inventory of the local project archive. It does **not** mean every locally held source file is published in this Git repository.

## Public repository scope and local data

Large science payloads and generated products are intentionally excluded from ordinary Git commits. The local project archive contains approximately **25.9 GB** under `data/`, **268.6 MB** under `outputs/`, and additional scratch files. Raw HDF5/NetCDF/GeoTIFF/NPZ files and bulk generated outputs are retained locally and should be acquired or shared through their appropriate data providers/storage, not copied wholesale into Git history. GitHub rejects individual files larger than 100 MB unless a separately configured large-file workflow is used.

A small, reviewed subset of closure metadata and evidence is explicitly versioned under `data/readiness/project_closure_2026_11/`. The `.gitignore` continues to exclude the rest of `data/`, `outputs/`, `scratch/`, caches, temporary files, and local environments. **Never commit `.env`, Earthdata tokens, credentials, or account-specific secrets.** `.env.example` is the safe configuration template.

## Repository guide

- `scripts/` — acquisition, processing, audit, reconciliation and closure utilities.
- `tests/` — regression and scientific/engineering validation tests.
- `docs/PROJECT_STUDY_REGISTER_2026_12_09.md` — study-stream index.
- `docs/release_candidate_2026_11/` — methods, roadmap, reproducibility and release documentation.
- `requirements-ci.txt`, `requirements-ci.lock`, `requirements-ci.hash.lock` — public CI dependency inputs and hash-locked resolution.
- `.github/workflows/public-source-tests.yml` — clean-clone public-source CI workflow.

## Important limitations

A clean isolated end-to-end reproduction is not demonstrated: the project has no reviewed canonical dependency specification for the full local workflow, the shared interpreter has 11 unrelated `pip check` conflicts, and free disk at closure was below the 1.5 GiB safety floor. The exact monthly PGE556 sub-build, per-pixel impact of the older LUT inputs, original internal VCM-to-L2G pixel-selection provenance, and independent in-country snow/dust ground references remain unavailable. These limitations do not reopen the completed local investigations, but they constrain scientific claims and operational use.

No ministry approval, endorsement, operational readiness, or causal attribution is claimed.