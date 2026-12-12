from __future__ import annotations
import datetime as dt,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; C=ROOT/"data/readiness/project_closure_2026_11"
PARENT=C/"closure_artifacts_manifest_2026_12_07_v412.json"; DEST=C/"closure_artifacts_manifest_2026_12_07_v413.json"; STATUS=C/"closure_status.json"
DOCS=[ROOT/"README.md",ROOT/"docs/release_candidate_2026_11/PROJECT_ROADMAP.md",ROOT/"docs/release_candidate_2026_11/REPRODUCIBILITY.md",C/"final_closure_report_2026_12_07.md"]
BACKUPS=[Path(str(p)+".pre_v413_20261207.bak") for p in [*DOCS,STATUS]]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rel(p):return p.resolve().relative_to(ROOT.resolve()).as_posix()
def main():
 if Path(str(PARENT)+".sha256").read_text(encoding="ascii").split()[0]!=sha(PARENT):raise ValueError("v412 sidecar mismatch")
 if DEST.exists() or Path(str(DEST)+".sha256").exists() or any(p.exists() for p in BACKUPS):raise FileExistsError("v413 output/backup exists")
 for a,b in zip([*DOCS,STATUS],BACKUPS):
  with b.open("xb") as f:f.write(a.read_bytes())
 ptr="data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v413.json"
 parent=json.loads(PARENT.read_text(encoding="utf-8")); excluded={rel(x).casefold() for x in [*DOCS,STATUS]}
 index={x["path"]:x for x in parent["files"] if x["path"].replace("\\","/").casefold() not in excluded}
 for doc in DOCS:
  lines=doc.read_text(encoding="utf-8").splitlines(); out=[]; inserted=False
  for line in lines:
   out.append(line)
   if line.startswith("## Authoritative closure status") and doc.name in {"README.md","PROJECT_ROADMAP.md"}:
    out.append(f"- Current closure artifact manifest: {ptr} (COUNT entries verified; SHA-256 sidecar valid)."); inserted=True
  if doc.name in {"README.md","PROJECT_ROADMAP.md"} and not inserted:raise RuntimeError(f"authoritative closure section missing: {doc}")
  doc.write_text("\n".join(out)+"\n",encoding="utf-8",newline="\n")
 for x in [Path(__file__),*DOCS,*BACKUPS]:
  q=rel(x);index[q]={"path":q,"size_bytes":x.stat().st_size,"sha256":sha(x)}
 count=len(index)
 for doc in DOCS[:2]:
  s=doc.read_text(encoding="utf-8").replace("COUNT entries verified",f"{count}/{count} entries verified")
  doc.write_text(s,encoding="utf-8",newline="\n");q=rel(doc);index[q]={"path":q,"size_bytes":doc.stat().st_size,"sha256":sha(doc)}
 entries=[index[k] for k in sorted(index)]
 manifest={"manifest_type":parent["manifest_type"],"created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"version":413,"entries":len(entries),"file_count":len(entries),"files":entries,"note":"v412 plus explicit active manifest pointer inside README and roadmap authoritative-status sections; immutable pre-v413 backups. closure_status.json excluded to avoid self-reference.","parent_manifest":{"path":PARENT.name,"sha256":sha(PARENT),"entries":parent["entries"]}}
 DEST.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
 side=Path(str(DEST)+".sha256");digest=sha(DEST);side.write_text(f"{digest}  {DEST.name}\n",encoding="ascii",newline="\n")
 status=json.loads(STATUS.read_text(encoding="utf-8"));p={"path":ptr,"version":413,"entries":len(entries),"file_count":len(entries),"verified_count":len(entries),"bad_hashes":0,"sha256":digest,"sha256_valid":True,"sidecar":side.name,"scope":manifest["note"]}
 status["closure_artifact_manifest"]=p;status["validation"]["closure_artifact_manifest"]=dict(p)
 STATUS.write_text(json.dumps(status,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
 bad=[]
 for x in entries:
  f=ROOT/x["path"]
  if not f.is_file() or f.stat().st_size!=x["size_bytes"] or sha(f)!=x["sha256"]:bad.append(x["path"])
 if bad:raise RuntimeError(str(bad[:20]))
 if side.read_text(encoding="ascii").split()[0]!=sha(DEST):raise RuntimeError("v413 sidecar invalid")
 print(json.dumps({"version":413,"entries":len(entries),"verified":len(entries)-len(bad),"bad_hashes":len(bad),"sha256":sha(DEST),"sidecar_valid":True},indent=2))
if __name__=="__main__":main()
