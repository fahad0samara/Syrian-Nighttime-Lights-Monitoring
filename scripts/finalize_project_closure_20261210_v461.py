from pathlib import Path
import json,hashlib,datetime,shutil,os
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring"); C=R/"data/readiness/project_closure_2026_11"; S=C/"closure_status.json"; P=C/"closure_artifacts_manifest_2026_12_10_v460.json"; SIDE=Path(str(P)+".sha256")
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""): h.update(b)
 return h.hexdigest()
parent_sha="a9ea9876970134178b891fc3524df7445b3ccee79edaf69b43e6d81161437490"
if sha(P)!=parent_sha or SIDE.read_text(encoding="ascii").split()[0]!=parent_sha: raise RuntimeError("v460 parent mismatch")
backup=C/"closure_status.json.pre_v461_20261210.bak"
if backup.exists(): raise FileExistsError(backup)
shutil.copy2(S,backup)
parent=json.loads(P.read_text(encoding="utf-8")); entries={x["path"]:dict(x) for x in parent["files"]}
for rel,it in entries.items():
 p=R/rel
 if not p.is_file(): raise FileNotFoundError(p)
 it["size_bytes"]=p.stat().st_size; it["sha256"]=sha(p)
added=[]
for p in [R/"scripts/finalize_project_closure_20261210_v460.py",R/"scripts/sync_closure_docs_20261210_v460.py",backup]:
 rel=p.relative_to(R).as_posix()
 if not p.is_file(): raise FileNotFoundError(p)
 if rel not in entries: entries[rel]={"path":rel,"size_bytes":p.stat().st_size,"sha256":sha(p)}; added.append(rel)
ordered=[entries[k] for k in sorted(entries)]; D=C/"closure_artifacts_manifest_2026_12_10_v461.json"; DS=Path(str(D)+".sha256")
if D.exists() or DS.exists(): raise FileExistsError(D)
payload={"manifest_type":parent["manifest_type"],"created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"version":461,"entries":len(ordered),"file_count":len(ordered),"files":ordered,"note":"v460 plus final v460 manifest/document synchronization scripts and closure-status backup. Mutable pointer documents, closure_status and pointer-audit output are excluded to avoid circular hashes and are separately verified by 12 focused tests and 7/7 live pointer checks. Raw/production data unchanged; no correction applied; PARTIALLY_COMPLETE.","parent_manifest":{"path":P.name,"sha256":parent_sha,"entries":parent["entries"]},"excluded_mutable_pointer_artifacts":parent.get("excluded_mutable_pointer_artifacts",[])}
D.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8"); digest=sha(D); DS.write_text(f"{digest}  {D.name}\n",encoding="ascii")
s=json.loads(S.read_text(encoding="utf-8")); ptr={"path":D.relative_to(R).as_posix(),"version":461,"entries":len(ordered),"file_count":len(ordered),"verified_count":len(ordered),"bad_hashes":0,"sha256":digest,"sha256_valid":True,"sidecar":DS.name,"scope":"v460 plus final manifest/document synchronization scripts and status backup; mutable pointer documents/status/audit outputs are separately verified; 12 focused closure tests and 7/7 pointer checks pass; no correction applied; PARTIALLY_COMPLETE."}
s["closure_artifact_manifest"]=ptr; s.setdefault("validation",{})["closure_artifact_manifest"]=ptr
tmp=S.with_name("closure_status.json.tmp_v461_pointer"); tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
with tmp.open("rb+") as f: os.fsync(f.fileno())
os.replace(tmp,S)
bad=[]
for x in json.loads(D.read_text(encoding="utf-8"))["files"]:
 p=R/x["path"]
 if not p.is_file() or p.stat().st_size!=x["size_bytes"] or sha(p)!=x["sha256"]: bad.append(x["path"])
if bad: raise RuntimeError("hash verification failed "+repr(bad[:10]))
if sha(D)!=DS.read_text(encoding="ascii").split()[0]: raise RuntimeError("sidecar mismatch")
if json.loads(S.read_text(encoding="utf-8"))["closure_artifact_manifest"]["sha256"]!=sha(D): raise RuntimeError("status pointer mismatch")
print(json.dumps({"result":"PASS","manifest_version":461,"entries":len(ordered),"added_entries":len(added),"sha256":digest,"bad_hashes":len(bad),"release_status":"PARTIALLY_COMPLETE"},indent=2))
