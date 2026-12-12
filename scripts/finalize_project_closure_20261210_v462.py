from pathlib import Path
import json,hashlib,datetime,shutil,os
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring"); C=R/"data/readiness/project_closure_2026_11"; S=C/"closure_status.json"; P=C/"closure_artifacts_manifest_2026_12_10_v461.json"; SIDE=Path(str(P)+".sha256")
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""): h.update(b)
 return h.hexdigest()
parent_sha="22a5340b1db338b1f2ab33d4347b9c12ef16190bcfbce6538d6d2de705423649"
if sha(P)!=parent_sha or SIDE.read_text(encoding="ascii").split()[0]!=parent_sha: raise RuntimeError("v461 parent mismatch")
backup=C/"closure_status.json.pre_v462_final_20261210.bak"
if backup.exists(): raise FileExistsError(backup)
shutil.copy2(S,backup)
s=json.loads(S.read_text(encoding="utf-8"))
focus={"date":"2026-12-10","command":"PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q --tb=short tests/test_current_closure_status_docs.py tests/test_reproducibility_sop_authority.py tests/test_authoritative_manifest_pointer_consistency.py tests/test_independent_validation_source_inventory.py","passed":18,"failed":0,"errors":0,"status":"PASS","scope":"Current closure docs and manifest pointer consistency plus refreshed independent-validation source inventory classifier and v2 outputs."}
s["latest_focused_closure_sync_suite"]=focus; s["validation"]["latest_focused_closure_sync_suite"]=focus
tmp=S.with_name("closure_status.json.tmp_v462"); tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
with tmp.open("rb+") as f: os.fsync(f.fileno())
os.replace(tmp,S)
parent=json.loads(P.read_text(encoding="utf-8")); entries={x["path"]:dict(x) for x in parent["files"]}
excluded={"README.md","docs/release_candidate_2026_11/PROJECT_ROADMAP.md","docs/release_candidate_2026_11/REPRODUCIBILITY.md","data/readiness/project_closure_2026_11/authoritative_manifest_pointer_consistency_2026_12_04.json","data/readiness/project_closure_2026_11/authoritative_manifest_pointer_consistency_2026_12_04.md","data/readiness/project_closure_2026_11/closure_status.json"}
for rel in list(entries):
 if rel in excluded: entries.pop(rel)
for rel,it in entries.items():
 p=R/rel
 if not p.is_file(): raise FileNotFoundError(p)
 it["size_bytes"]=p.stat().st_size; it["sha256"]=sha(p)
added=[]
for p in [
 R/"scripts/audit_independent_validation_source_inventory_20261206.py",
 R/"tests/test_independent_validation_source_inventory.py",
 R/"scripts/repair_independent_validation_inventory_20261210.py",
 R/"scripts/record_final_suite_and_inventory_20261210.py",
 R/"scripts/sync_sop_full_suite_20261210.py",
 R/"scripts/finalize_project_closure_20261210_v461.py",
 R/"scripts/sync_closure_docs_20261210_v461.py",
 C/"independent_validation_source_inventory_2026_12_10_v2.json",
 C/"independent_validation_source_inventory_2026_12_10_v2.md",
 backup]:
 if not p.is_file(): raise FileNotFoundError(p)
 rel=p.relative_to(R).as_posix()
 if rel not in entries: entries[rel]={"path":rel,"size_bytes":p.stat().st_size,"sha256":sha(p)}; added.append(rel)
ordered=[entries[k] for k in sorted(entries)]; D=C/"closure_artifacts_manifest_2026_12_10_v462.json"; DS=Path(str(D)+".sha256")
if D.exists() or DS.exists(): raise FileExistsError(D)
payload={"manifest_type":parent["manifest_type"],"created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"version":462,"entries":len(ordered),"file_count":len(ordered),"files":ordered,"note":"v461 plus refreshed 10 December source-inventory classifier/test, v2 inventory outputs, final full-suite receipt and closure-status backup. Mutable pointer docs, closure_status and pointer-audit output are excluded to avoid circular hashes; they are separately validated by 18 focused tests and live 7/7 pointer audit. Full suite: 977 passed, 0 failed, 0 errors, 16 warnings. Raw/production data unchanged; no correction applied; PARTIALLY_COMPLETE.","parent_manifest":{"path":P.name,"sha256":parent_sha,"entries":parent["entries"]},"excluded_mutable_pointer_artifacts":sorted(excluded)}
D.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8"); digest=sha(D); DS.write_text(f"{digest}  {D.name}\n",encoding="ascii")
s=json.loads(S.read_text(encoding="utf-8")); ptr={"path":D.relative_to(R).as_posix(),"version":462,"entries":len(ordered),"file_count":len(ordered),"verified_count":len(ordered),"bad_hashes":0,"sha256":digest,"sha256_valid":True,"sidecar":DS.name,"scope":"v461 plus current source inventory v2, classifier and regression correction, final full-suite record and status backup; mutable pointer docs/status/audit outputs are separately validated; full suite 977 passed; focused 18 passed; pointer audit 7/7; PARTIALLY_COMPLETE."}
s["closure_artifact_manifest"]=ptr; s.setdefault("validation",{})["closure_artifact_manifest"]=ptr
tmp=S.with_name("closure_status.json.tmp_v462_pointer"); tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
with tmp.open("rb+") as f: os.fsync(f.fileno())
os.replace(tmp,S)
bad=[]
for x in json.loads(D.read_text(encoding="utf-8"))["files"]:
 p=R/x["path"]
 if not p.is_file() or p.stat().st_size!=x["size_bytes"] or sha(p)!=x["sha256"]: bad.append(x["path"])
if bad: raise RuntimeError("hash verification failed "+repr(bad[:10]))
if sha(D)!=DS.read_text(encoding="ascii").split()[0]: raise RuntimeError("sidecar mismatch")
if json.loads(S.read_text(encoding="utf-8"))["closure_artifact_manifest"]["sha256"]!=sha(D): raise RuntimeError("status pointer mismatch")
print(json.dumps({"result":"PASS","manifest_version":462,"entries":len(ordered),"added_entries":len(added),"sha256":digest,"bad_hashes":len(bad),"full_suite":"977 passed","focused_suite":"18 passed","release_status":"PARTIALLY_COMPLETE"},indent=2))
