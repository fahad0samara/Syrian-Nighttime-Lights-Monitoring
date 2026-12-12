from pathlib import Path
import json,hashlib,datetime,shutil,os
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring"); C=R/"data/readiness/project_closure_2026_11"; O=R/"outputs/new_study_2026"; S=C/"closure_status.json"; P=C/"closure_artifacts_manifest_2026_12_09_v456.json"; SIDE=Path(str(P)+".sha256")
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""): h.update(b)
 return h.hexdigest()
parent_sha="ca26a833308a7d309bd4661e7ac2fd72d83cba028f26cd16eab4c5d5777ac494"
if sha(P)!=parent_sha or SIDE.read_text(encoding="ascii").split()[0]!=parent_sha: raise RuntimeError("v456 parent mismatch")
backup=C/"closure_status.json.pre_v457_20261210.bak"
if backup.exists(): raise FileExistsError(backup)
shutil.copy2(S,backup)
report=C/"FINAL_PROJECT_CLOSURE_RECONCILIATION_2026_12_10.md"
report.write_text("""# Syrian Nighttime Lights Monitoring — final closure reconciliation
**Audit date:** 10 December 2026  
**Disposition:** PARTIALLY_COMPLETE. Evidence consolidation advanced; scientific limitations remain explicit.  
**Scope:** documentation/evidence reconciliation only. Raw source data and production tables were not modified; no radiance correction factor was applied.

## Executive disposition
The project has substantial validated evidence across the 29-month monthly Black Marble stream and separate October 2026 daily/upstream studies. The work supports a reproducible research release candidate, not a fully independently validated operational product or a causal explanation of NOAA-20/Suomi-NPP differences.

## Independent verification
1. Independent recalculation: January–May 2023 governorate mean-radiance values were recomputed from NASA raw inputs and original governorate masks; 70/70 matched production after four-decimal rounding. This validates only that metric and period.
2. Within-platform source comparison: V7 matched 16 A1 granules to 17 L1B geolocation swaths over 2,603,262 Syria grid cells for 17–20 October 2026. HDFEOS coordinates were correctly treated as grid edges, not pixel centres. MAE 0.001973, RMSE 0.252809, r=0.999749; max absolute error 303.745 remains a tail diagnostic. This does not validate the full L2G algorithm or cross-platform calibration.
3. External/contextual checks: snow, aerosol, AERONET, Sentinel-2, EarthCARE and MERRA-2 provide independent or partly independent context, but their temporal, spatial, product and ground-truth limitations prevent causal validation of the national monthly residual.
4. Provenance: UTC_Time-to-six-minute-swath assignment is inferred, not native per-pixel source lineage. Granule-index disagreement is 131,284 / 8,395,347 valid records (1.56377%). Temporary processing intermediates were confirmed unavailable.

## Platform comparison and scientific decisions
- Use the exact Syria ADM1 polygon/QA/common-Land-Water scope in the authoritative 7 December checkpoint; do not present the historical wider bounding-window statistic as Syria-only.
- Platform bias remains unexplained. Snow exposure and aerosol indicators show associations/sensitivity, not causality.
- No NOAA-20/SNPP correction factor is supported or applied.
- Monthly PGE556 2.0.5 build suffix (2.0.5-0 versus 2.0.5-1) remains unresolved in available metadata.
- PIP policy: retain all nine thresholds as sensitivity analysis; designate no universal physical lit/urban threshold.

## Dust and MERRA-2 — 10 December disposition
The 29 monthly MERRA-2 spatial subsets were successfully retrieved through authenticated CMR DAP4; this supersedes earlier statements that monthly MERRA-2 data had not been acquired via the previously blocked route. Monthly dust variables show weak or seasonally sensitive associations with national residuals; first-difference and month-of-year checks do not establish dust causality. Deep Blue/Dark Target, regional AERONET and event-day context are diagnostics, not Syrian ground truth. Dust screening is closed at the current evidence level with limitations; independent dust validation and local dust effects are not disproven.

## Snow disposition
The spatial IMS/MOD10A1F residual screen and selected Sentinel-2 checks show descriptive snow-related patterns. IMS/MODIS are not independent in-country ground truth; sample and class-prevalence limitations remain. No snow correction is authorized.

## Coverage rules
- Raw monthly audit chain: 29 months, January 2023–May 2025.
- National harmonized indicators: 17 months; national quality and Land/Water: 12 months. Do not label these tables as complete 29-month outputs.
- October 2026 daily/upstream analyses are bounded windows, not a continuous daily series.
- Historical wider bounding-window statistics must not be presented as Syria ADM1-only statistics.

## Engineering and release evidence
The parent manifest is v456 (5,229 entries; SHA-256 verified); this reconciliation publishes v457 and adds the 10 December evidence outputs and documents. Latest recorded full repository suite before this update: 963 passed, 0 failed, 0 errors, 16 warnings (9 December). Ruff was not clean in that recorded state (404 existing violations; 62 files require formatting). The focused closure-sync suite recorded 29 passed on 9 December. A fresh focused regression run is required after this documentation update; the 963-test result is not a post-10-December test run.

## External blockers and non-blocking follow-ups
LAADS ticket 116452 remains unresolved; VNP35_L2/VJ135_L2 access still returned HTTP 401 after redirect. Researcher email delivery/technical responses are pending and are not a prerequisite for this evidence-based disposition. Unavailable temporary intermediates and unexposed PGE556 suffix remain documented provenance limitations.

## Final release decision
Release status remains PARTIALLY_COMPLETE. Evidence is consolidated to the extent currently available; unresolved calibration/provenance and independent snow/dust validation prevent a full scientific-validation claim. No new feature work is authorized by this closure action. Preserve raw inputs and production outputs unchanged.
""",encoding="utf-8")
note=C/"noaa20_bias_dust_snow_monthly_screen_2026_12_06"/"MERRA2_MONTHLY_ACCESS_UPDATE_20261210.md"
note.write_text("""# MERRA-2 monthly access and closure update — 10 December 2026

Earlier project notes stating that monthly MERRA-2 aerosol data were not downloaded described the state before authenticated CMR DAP4 acquisition. On 10 December, 29 monthly spatial subsets from M2TMNXAER.5.12.4 were retrieved for six dust variables and 59 Syria grid-cell centres. No complete global granules were downloaded. Evidence: outputs/new_study_2026/merra2_monthly_dust_29months_20261210/.

This supersedes only the earlier monthly MERRA-2 access statement. It does not change the separate LAADS VNP35_L2/VJ135_L2 HTTP 401 status, nor establish dust causality or Syrian ground truth. Monthly associations are seasonally sensitive and first-difference checks are weak; no production correction is authorized.
""",encoding="utf-8")
for p,txt in [
(R/"README.md","\n\n## Current closure reconciliation — 10 December 2026\n\nThe current disposition remains **PARTIALLY_COMPLETE**. See data/readiness/project_closure_2026_11/FINAL_PROJECT_CLOSURE_RECONCILIATION_2026_12_10.md. The 29-month MERRA-2 monthly spatial subsets were successfully retrieved through authenticated CMR DAP4 on 10 December; this supersedes earlier no-download wording but does not close causal dust validation. V7 and UTC-time/swath results are within-platform consistency and inferred provenance evidence, not full L2G or cross-platform calibration validation. Raw audit coverage is 29 months; national harmonized indicators cover 17 months and quality/Land-Water cover 12 months. No NOAA-20/SNPP correction factor or production data change is authorized. LAADS ticket 116452 and exact PGE556 build suffix remain unresolved.\n"),
(R/"docs/PROJECT_STUDY_REGISTER_2026_12_09.md","\n\n## Closure reconciliation addendum — 10 December 2026\n\nRegistered 10 December evidence: V7 A1/L1B edge-coordinate-corrected source comparison; 29-month MERRA-2 dust subsets and seasonality-controlled residual analysis; Deep Blue/Dark Target eight-date comparison; UTC_Time six-minute swath inference and v4 residual stratification; researcher-guidance execution. Project-wide disposition and claim boundaries are in data/readiness/project_closure_2026_11/FINAL_PROJECT_CLOSURE_RECONCILIATION_2026_12_10.md. MERRA-2 monthly spatial access is now successful through CMR DAP4, superseding earlier monthly no-download wording. Release remains PARTIALLY_COMPLETE; no production correction or raw-data modification.\n")]:
 with p.open("a",encoding="utf-8") as f: f.write(txt)
dec=O/"researcher_guidance_execution_20261210"/"DECISION_NOTE.md"
with dec.open("a",encoding="utf-8") as f:
 f.write("\n\n## Project-wide closure reconciliation — 10 December 2026\n\nThe project remains PARTIALLY_COMPLETE. The 29-month MERRA-2 spatial subsets were successfully retrieved via authenticated CMR DAP4; earlier blocked-access wording is superseded for the monthly spatial subset only. This does not establish dust causality or close independent dust validation. See data/readiness/project_closure_2026_11/FINAL_PROJECT_CLOSURE_RECONCILIATION_2026_12_10.md.\n")
s=json.loads(S.read_text(encoding="utf-8")); s["audit_date"]="2026-12-10"; s["last_verification_date"]="2026-12-10"; s["release_status"]="PARTIALLY_COMPLETE"
s["december_10_closure_reconciliation"]={"date":"2026-12-10","status":"EVIDENCE_CONSOLIDATED_WITH_LIMITATIONS","report":"data/readiness/project_closure_2026_11/FINAL_PROJECT_CLOSURE_RECONCILIATION_2026_12_10.md","researcher_guidance_execution":"outputs/new_study_2026/researcher_guidance_execution_20261210/","v7_source_collocation":"outputs/new_study_2026/A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V7.md","merra2_monthly_dust":"outputs/new_study_2026/merra2_monthly_dust_29months_20261210/","merra2_access_update":"data/readiness/project_closure_2026_11/noaa20_bias_dust_snow_monthly_screen_2026_12_06/MERRA2_MONTHLY_ACCESS_UPDATE_20261210.md","utc_swath_inference":"outputs/new_study_2026/utc_swath_inference_20261210_v3/","utc_swath_residual_stratification":"outputs/new_study_2026/utc_swath_mismatch_radiance_stratification_20261210_v4/","aerosol_eight_date":"outputs/new_study_2026/aerosol_8date_deepblue_darktarget_analysis_20261210/","independent_recalculation":"70/70 Jan-May 2023 governorate mean-radiance values matched after four-decimal rounding; scope limited to this metric and period.","v7_metrics":{"matched_syria_grid_cells":2603262,"mae_nw_cm2_sr":0.001973,"rmse_nw_cm2_sr":0.252809,"pearson_r":0.999749,"interpretation":"within-platform source-radiance consistency for 17-20 October 2026 only; not full L2G or cross-platform calibration"},"utc_swath":{"valid_records":8395347,"granule_index_mismatch_records":131284,"mismatch_fraction":0.0156377,"interpretation":"inferred six-minute crosswalk, not native pixel lineage"},"merra2_monthly":{"months":29,"grid_cells":59,"variables":["DUEXTTAU","DUANGSTR","DUCMASS","DUSMASS","DUEXTT25","DUCMASS25"],"access":"authenticated CMR DAP4 spatial subsets; no full global granules"},"limitations":["platform-bias cause unresolved","PGE556 2.0.5-0 versus 2.0.5-1 suffix unexposed","independent in-country snow/dust ground validation unavailable","LAADS support ticket 116452 unresolved","national harmonized tables: indicators 17 months; quality and Land/Water 12 months"],"raw_or_production_data_modified":False,"correction_factor_applied":False,"prior_full_suite":{"date":"2026-12-09","passed":963,"failed":0,"errors":0,"warnings":16,"note":"pre-update run; not a post-10-Dec test result"}}
tmp=S.with_name("closure_status.json.tmp_v457"); tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
with tmp.open("rb+") as f: os.fsync(f.fileno())
os.replace(tmp,S)
parent=json.loads(P.read_text(encoding="utf-8")); entries={x["path"]:dict(x) for x in parent["files"]}
for rel,it in entries.items():
 p=R/rel
 if not p.is_file(): raise FileNotFoundError(p)
 it["size_bytes"]=p.stat().st_size; it["sha256"]=sha(p)
added=[]
folders=[O/"researcher_guidance_execution_20261210",O/"merra2_monthly_dust_29months_20261210",O/"merra2_duangstr_seasonality_control_20261210",O/"utc_swath_inference_20261210_v3",O/"utc_swath_mismatch_radiance_stratification_20261210_v4",O/"aerosol_8date_deepblue_darktarget_analysis_20261210"]
for folder in folders:
 if not folder.is_dir(): raise FileNotFoundError(folder)
 for p in folder.rglob("*"):
  if p.is_file():
   rel=p.relative_to(R).as_posix()
   if rel not in entries: entries[rel]={"path":rel,"size_bytes":p.stat().st_size,"sha256":sha(p)}; added.append(rel)
for p in [report,note,R/"README.md",R/"docs/PROJECT_STUDY_REGISTER_2026_12_09.md",dec,backup]:
 rel=p.relative_to(R).as_posix()
 if rel not in entries: entries[rel]={"path":rel,"size_bytes":p.stat().st_size,"sha256":sha(p)}; added.append(rel)
entries.pop("data/readiness/project_closure_2026_11/closure_status.json",None)
ordered=[entries[k] for k in sorted(entries)]; D=C/"closure_artifacts_manifest_2026_12_10_v457.json"; DS=Path(str(D)+".sha256")
if D.exists() or DS.exists(): raise FileExistsError(D)
payload={"manifest_type":parent["manifest_type"],"created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"version":457,"entries":len(ordered),"file_count":len(ordered),"files":ordered,"note":"v456 plus 10 December evidence folders, project-wide closure reconciliation, MERRA-2 access correction, README/register synchronization and closure-status backup. Raw/production data unchanged; no correction applied; PARTIALLY_COMPLETE.","parent_manifest":{"path":P.name,"sha256":parent_sha,"entries":parent["entries"]}}
D.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8"); digest=sha(D); DS.write_text(f"{digest}  {D.name}\n",encoding="ascii")
s=json.loads(S.read_text(encoding="utf-8")); ptr={"path":D.relative_to(R).as_posix(),"version":457,"entries":len(ordered),"file_count":len(ordered),"verified_count":len(ordered),"bad_hashes":0,"sha256":digest,"sha256_valid":True,"sidecar":DS.name,"scope":"v456 plus all six 10 December evidence folders and closure/documentation reconciliation; raw/production data unchanged; no correction applied; PARTIALLY_COMPLETE."}
s["closure_artifact_manifest"]=ptr; s.setdefault("validation",{})["closure_artifact_manifest"]=ptr
tmp=S.with_name("closure_status.json.tmp_v457_pointer"); tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
with tmp.open("rb+") as f: os.fsync(f.fileno())
os.replace(tmp,S)
m=json.loads(D.read_text(encoding="utf-8")); bad=[]
for x in m["files"]:
 p=R/x["path"]
 if not p.is_file() or p.stat().st_size!=x["size_bytes"] or sha(p)!=x["sha256"]: bad.append(x["path"])
if bad: raise RuntimeError("manifest hash failures "+repr(bad[:10]))
if sha(D)!=DS.read_text(encoding="ascii").split()[0]: raise RuntimeError("manifest sidecar mismatch")
if json.loads(S.read_text(encoding="utf-8"))["closure_artifact_manifest"]["sha256"]!=sha(D): raise RuntimeError("status pointer mismatch")
print(json.dumps({"result":"PASS","manifest_version":457,"entries":len(ordered),"new_entries":len(added),"sha256":digest,"bad_hashes":len(bad),"release_status":"PARTIALLY_COMPLETE","report":str(report),"backup":str(backup)},indent=2))
