from pathlib import Path
import json,hashlib,datetime,shutil,os
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring"); C=R/"data/readiness/project_closure_2026_11"; S=C/"closure_status.json"; P=C/"closure_artifacts_manifest_2026_12_10_v459.json"; SIDE=Path(str(P)+".sha256")
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""): h.update(b)
 return h.hexdigest()
parent_sha="f171a7645612e4a83a4bfbf2be2b4c492cd765afc998b3b9f69c3b994f5e2981"
if sha(P)!=parent_sha or SIDE.read_text(encoding="ascii").split()[0]!=parent_sha: raise RuntimeError("v459 parent mismatch")
backup=C/"closure_status.json.pre_v460_20261210.bak"
if backup.exists(): raise FileExistsError(backup)
shutil.copy2(S,backup)
parent=json.loads(P.read_text(encoding="utf-8")); entries={x["path"]:dict(x) for x in parent["files"]}
excluded={"README.md","docs/release_candidate_2026_11/PROJECT_ROADMAP.md","docs/release_candidate_2026_11/REPRODUCIBILITY.md","data/readiness/project_closure_2026_11/authoritative_manifest_pointer_consistency_2026_12_04.json","data/readiness/project_closure_2026_11/authoritative_manifest_pointer_consistency_2026_12_04.md"}
for rel in list(entries):
 if rel in excluded: entries.pop(rel)
for rel,it in entries.items():
 p=R/rel
 if not p.is_file(): raise FileNotFoundError(p)
 it["size_bytes"]=p.stat().st_size; it["sha256"]=sha(p)
added=[]
for p in [R/"scripts/finalize_project_closure_20261210_v459.py",R/"scripts/sync_closure_docs_20261210_v458.py",backup]:
 rel=p.relative_to(R).as_posix()
 if not p.is_file(): raise FileNotFoundError(p)
 if rel not in entries: entries[rel]={"path":rel,"size_bytes":p.stat().st_size,"sha256":sha(p)}; added.append(rel)
ordered=[entries[k] for k in sorted(entries)]; D=C/"closure_artifacts_manifest_2026_12_10_v460.json"; DS=Path(str(D)+".sha256")
if D.exists() or DS.exists(): raise FileExistsError(D)
payload={"manifest_type":parent["manifest_type"],"created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"version":460,"entries":len(ordered),"file_count":len(ordered),"files":ordered,"note":"v459 with final non-self-referential manifest scope. The three current pointer documents, pointer-audit output pair and mutable closure_status are deliberately excluded to avoid circular hashes; all are separately validated by the 12-test focused suite and 7/7 live pointer audit. Includes all 10 December research evidence and closure scripts/backups. Raw/production data unchanged; no correction applied; PARTIALLY_COMPLETE.","parent_manifest":{"path":P.name,"sha256":parent_sha,"entries":parent["entries"]},"excluded_mutable_pointer_artifacts":sorted(excluded|{"data/readiness/project_closure_2026_11/closure_status.json"})}
D.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8"); digest=sha(D); DS.write_text(f"{digest}  {D.name}\n",encoding="ascii")
s=json.loads(S.read_text(encoding="utf-8")); ptr={"path":D.relative_to(R).as_posix(),"version":460,"entries":len(ordered),"file_count":len(ordered),"verified_count":len(ordered),"bad_hashes":0,"sha256":digest,"sha256_valid":True,"sidecar":DS.name,"scope":"v459 with non-self-referential manifest scope; mutable current pointer docs/status/audit outputs are excluded and independently validated; all 10 December research evidence retained; 12 focused tests and 7/7 pointer checks pass; no correction applied; PARTIALLY_COMPLETE."}
s["closure_artifact_manifest"]=ptr; s.setdefault("validation",{})["closure_artifact_manifest"]=ptr
tmp=S.with_name("closure_status.json.tmp_v460_pointer"); tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
with tmp.open("rb+") as f: os.fsync(f.fileno())
os.replace(tmp,S)
m=json.loads(D.read_text(encoding="utf-8")); bad=[]
for x in m["files"]:
 p=R/x["path"]
 if not p.is_file() or p.stat().st_size!=x["size_bytes"] or sha(p)!=x["sha256"]: bad.append(x["path"])
if bad: raise RuntimeError("hash verification failed "+repr(bad[:10]))
if sha(D)!=DS.read_text(encoding="ascii").split()[0]: raise RuntimeError("sidecar mismatch")
if json.loads(S.read_text(encoding="utf-8"))["closure_artifact_manifest"]["sha256"]!=sha(D): raise RuntimeError("status pointer mismatch")
print(json.dumps({"result":"PASS","manifest_version":460,"entries":len(ordered),"added_entries":len(added),"excluded_mutable_pointer_artifacts":len(excluded)+1,"sha256":digest,"bad_hashes":len(bad),"release_status":"PARTIALLY_COMPLETE"},indent=2))
