from pathlib import Path
import json,re
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring"); C=R/"data/readiness/project_closure_2026_11"
s=json.loads((C/"closure_status.json").read_text(encoding="utf-8")); suite=s["validation"]["latest_full_suite"]; p=s["closure_artifact_manifest"]; name=Path(p["path"]).name; n=p["entries"]
block=f"""## Authoritative closure status

### Authoritative closure status - 10 December 2026

- Current closure artifact manifest: data/readiness/project_closure_2026_11/{name} ({n}/{n} entries verified; SHA-256 sidecar valid; pointer audit recorded in closure_status.json).
- Release status: PARTIALLY_COMPLETE. Qualified research release candidate, not operational or ministry-approved.
- Latest full suite: {suite['passed']} passed, 0 failed, 0 errors ({suite.get('warnings',0)} warnings) in {suite.get('duration_seconds',0)} seconds. This is the latest recorded pre-reconciliation run, not a post-10-December full-suite execution.
- Independent recalculation: 70/70 January-May 2023 governorate mean-radiance values matched independent NASA raw-input recomputation after four-decimal rounding; scope limited to that metric and period.
- A1/L1B V7: 16 A1 granules, 17 L1B geolocation swaths and 2,603,262 Syria grid cells; MAE 0.001973, RMSE 0.252809, r=0.999749. Within-platform source-radiance consistency only; not full L2G or cross-platform calibration validation.
- Dust/snow: OPEN_NOT_INDEPENDENTLY_VALIDATED. Associations are descriptive; no causal correction is supported.
- Platform calibration/provenance: cause unresolved; PGE556 2.0.5-0 versus 2.0.5-1 suffix unexposed; inferred UTC_Time swath crosswalk is not native per-pixel lineage.
- MERRA-2 monthly spatial subsets: 29 months acquired via authenticated CMR DAP4 on 10 December; this supersedes earlier monthly no-download wording for this collection only. LAADS VNP35_L2/VJ135_L2 access remains unresolved (ticket 116452).
- Coverage: raw monthly audit chain 29 months; national indicators 17 months; national quality and Land/Water 12 months. Do not describe the latter tables as complete 29-month series.
- Phase4DO post-audit reconciliation added: final raw-HDF5 reconciliation is controlling evidence for affected monthly LWM outputs.
- Phase4DO current-script review fixed an overwrite hole: legacy fixed-path audit outputs are protected by output-collision guards.
- Isolated Phase4DO re-execution completed successfully: only the documented isolated evidence scope is claimed; no full clean-environment pipeline rerun is claimed.
- Area-method sensitivity was quantified against WGS84 geodesic areas; retain the documented method and sensitivity bounds.
- Current scientific disposition: NOT_INDEPENDENTLY_VALIDATED for causal platform, dust and snow attribution. No correction factor is applied; raw and production data remain unchanged.
"""
for rel in ["README.md","docs/release_candidate_2026_11/PROJECT_ROADMAP.md"]:
 f=R/rel; t=f.read_text(encoding="utf-8-sig")
 pat=r"## Authoritative closure status[^\n]*\n.*?(?=\n---|\Z)"
 if not re.search(pat,t,re.S): raise RuntimeError("current section not found "+rel)
 t=re.sub(pat,block.rstrip(),t,count=1,flags=re.S); f.write_text(t,encoding="utf-8")
print("patched current authoritative sections")
