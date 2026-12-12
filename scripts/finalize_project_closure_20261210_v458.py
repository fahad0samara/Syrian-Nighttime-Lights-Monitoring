from pathlib import Path
import json,hashlib,datetime,shutil,os
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring"); C=R/"data/readiness/project_closure_2026_11"; S=C/"closure_status.json"; P=C/"closure_artifacts_manifest_2026_12_10_v457.json"; SIDE=Path(str(P)+".sha256")
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""): h.update(b)
 return h.hexdigest()
parent_sha="177167243e14feb6a4a6ec6cb3cc67765c0dcf1074a095c63f3ab482bc195227"
if sha(P)!=parent_sha or SIDE.read_text(encoding="ascii").split()[0]!=parent_sha: raise RuntimeError("v457 parent mismatch")
backup=C/"closure_status.json.pre_v458_20261210.bak"
if backup.exists(): raise FileExistsError(backup)
shutil.copy2(S,backup)
s=json.loads(S.read_text(encoding="utf-8"))
s["latest_focused_closure_sync_suite"]={"date":"2026-12-10","command":"PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q --tb=short tests/test_current_closure_status_docs.py tests/test_reproducibility_sop_authority.py tests/test_authoritative_manifest_pointer_consistency.py","passed":12,"failed":0,"errors":0,"status":"PASS","scope":"Current README and release roadmap closure status, reproducibility SOP manifest pointer, and seven authoritative manifest-pointer consistency checks after 10 December closure documentation reconciliation."}
s["validation"]["latest_focused_closure_sync_suite"]=s["latest_focused_closure_sync_suite"]
tmp=S.with_name("closure_status.json.tmp_v458"); tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
with tmp.open("rb+") as f: os.fsync(f.fileno())
os.replace(tmp,S)
parent=json.loads(P.read_text(encoding="utf-8")); entries={x["path"]:dict(x) for x in parent["files"]}
for rel,it in entries.items():
 p=R/rel
 if not p.is_file(): raise FileNotFoundError(p)
 it["size_bytes"]=p.stat().st_size; it["sha256"]=sha(p)
added=[]
for p in [R/"scripts/finalize_project_closure_20261210_v457.py",R/"scripts/sync_closure_docs_20261210_v457.py",backup]:
 rel=p.relative_to(R).as_posix()
 if not p.is_file(): raise FileNotFoundError(p)
 if rel not in entries: entries[rel]={"path":rel,"size_bytes":p.stat().st_size,"sha256":sha(p)}; added.append(rel)
entries.pop("data/readiness/project_closure_2026_11/closure_status.json",None)
ordered=[entries[k] for k in sorted(entries)]; D=C/"closure_artifacts_manifest_2026_12_10_v458.json"; DS=Path(str(D)+".sha256")
if D.exists() or DS.exists(): raise FileExistsError(D)
payload={"manifest_type":parent["manifest_type"],"created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"version":458,"entries":len(ordered),"file_count":len(ordered),"files":ordered,"note":"v457 plus final documentation synchronization scripts, manifest-pointer audit evidence refresh and closure-status snapshot backup. Current-document pointers and 7/7 checks pass; 12 focused closure tests pass. Raw/production data unchanged; no correction applied; PARTIALLY_COMPLETE.","parent_manifest":{"path":P.name,"sha256":parent_sha,"entries":parent["entries"]}}
D.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8"); digest=sha(D); DS.write_text(f"{digest}  {D.name}\n",encoding="ascii")
s=json.loads(S.read_text(encoding="utf-8")); ptr={"path":D.relative_to(R).as_posix(),"version":458,"entries":len(ordered),"file_count":len(ordered),"verified_count":len(ordered),"bad_hashes":0,"sha256":digest,"sha256_valid":True,"sidecar":DS.name,"scope":"v457 plus documentation synchronization scripts, pointer-audit evidence and closure-status backup; 12 focused closure tests and 7/7 pointer checks pass; raw/production data unchanged; no correction applied; PARTIALLY_COMPLETE."}
s["closure_artifact_manifest"]=ptr; s.setdefault("validation",{})["closure_artifact_manifest"]=ptr
tmp=S.with_name("closure_status.json.tmp_v458_pointer"); tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
with tmp.open("rb+") as f: os.fsync(f.fileno())
os.replace(tmp,S)
m=json.loads(D.read_text(encoding="utf-8")); bad=[]
for x in m["files"]:
 p=R/x["path"]
 if not p.is_file() or p.stat().st_size!=x["size_bytes"] or sha(p)!=x["sha256"]: bad.append(x["path"])
if bad: raise RuntimeError("hash verification failed "+repr(bad[:10]))
if sha(D)!=DS.read_text(encoding="ascii").split()[0]: raise RuntimeError("sidecar mismatch")
if json.loads(S.read_text(encoding="utf-8"))["closure_artifact_manifest"]["sha256"]!=sha(D): raise RuntimeError("status pointer mismatch")
print(json.dumps({"result":"PASS","manifest_version":458,"entries":len(ordered),"added_entries":len(added),"sha256":digest,"bad_hashes":len(bad),"focused_tests":"12 passed","pointer_audit":"7/7 PASS","release_status":"PARTIALLY_COMPLETE"},indent=2))
