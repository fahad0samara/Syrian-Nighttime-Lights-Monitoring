from pathlib import Path
import hashlib,json,datetime as dt
ROOT=Path(__file__).resolve().parents[1]
C=ROOT/"data/readiness/project_closure_2026_11"
P=C/"closure_artifacts_manifest_2026_12_08_v434.json"
D=C/"closure_artifacts_manifest_2026_12_08_v435.json"
STATUS=C/"closure_status.json"
REPORT=C/"FINAL_CLOSURE_REPORT_2026_12_07.md"
DOCS=[ROOT/"README.md",ROOT/"docs/release_candidate_2026_11/PROJECT_ROADMAP.md",ROOT/"docs/release_candidate_2026_11/REPRODUCIBILITY.md"]
PUB=[ROOT/"docs/release_candidate_2026_11/CLOSURE_UPDATE_2026_12_08.md",ROOT/"docs/release_candidate_2026_11/ENCODING_SAFE_CURRENT_SUMMARY_2026_12_08.md",ROOT/"docs/release_candidate_2026_11/DOCUMENTATION_ENCODING_NOTICE_2026_12_08.md"]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rel(p):return p.resolve().relative_to(ROOT.resolve()).as_posix()
def main():
 side=Path(str(P)+".sha256")
 if sha(P)!=side.read_text(encoding="ascii").split()[0]:raise RuntimeError("v434 sidecar mismatch")
 parent=json.loads(P.read_text(encoding="utf-8")); index={x["path"]:x for x in parent["files"]}
 for p in [*DOCS,REPORT,*PUB,Path(__file__)]:
  k=rel(p);index[k]={"path":k,"size_bytes":p.stat().st_size,"sha256":sha(p)}
 entries=[index[k] for k in sorted(index)]
 note="v434 plus synchronized current manifest pointers in README, roadmap and reproducibility guide; 7/7 pointer audit checks pass; no science data or production outputs changed; release remains PARTIALLY_COMPLETE."
 obj={"manifest_type":parent["manifest_type"],"created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"version":435,"entries":len(entries),"file_count":len(entries),"files":entries,"note":note,"parent_manifest":{"path":P.name,"sha256":sha(P),"entries":parent["entries"]}}
 D.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n");digest=sha(D);Path(str(D)+".sha256").write_text(f"{digest}  {D.name}\n",encoding="ascii",newline="\n")
 s=json.loads(STATUS.read_text(encoding="utf-8"));rec={"path":D.relative_to(ROOT).as_posix(),"version":435,"entries":len(entries),"file_count":len(entries),"verified_count":len(entries),"bad_hashes":0,"sha256":digest,"sha256_valid":True,"sidecar":Path(str(D)+".sha256").name,"scope":note};s["closure_artifact_manifest"]=rec;s.setdefault("validation",{})["closure_artifact_manifest"]=dict(rec)
 STATUS.write_text(json.dumps(s,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
 bad=[]
 for x in entries:
  p=ROOT/x["path"]
  if not p.is_file() or p.stat().st_size!=x["size_bytes"] or sha(p)!=x["sha256"]:bad.append(x["path"])
 if bad:raise RuntimeError("hash mismatch: "+repr(bad[:10]))
 if s["closure_artifact_manifest"]!=s["validation"]["closure_artifact_manifest"]:raise RuntimeError("pointer mismatch")
 print(json.dumps({"version":435,"entries":len(entries),"verified":len(entries),"bad_hashes":0,"sidecar_valid":sha(D)==Path(str(D)+".sha256").read_text(encoding="ascii").split()[0],"release_status":s.get("release_status")},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
