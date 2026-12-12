from __future__ import annotations
import datetime as dt, hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
C=ROOT/"data/readiness/project_closure_2026_11"
PARENT=C/"closure_artifacts_manifest_2026_12_07_v418.json"
DEST=C/"closure_artifacts_manifest_2026_12_07_v419.json"
STATUS=C/"closure_status.json"
DOCS=[ROOT/"README.md",ROOT/"docs/release_candidate_2026_11/PROJECT_ROADMAP.md",ROOT/"docs/release_candidate_2026_11/REPRODUCIBILITY.md",C/"FINAL_CLOSURE_REPORT_2026_12_07.md"]
BACKUPS=[Path(str(p)+".pre_v419_20261207.bak") for p in [*DOCS,STATUS]]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def rel(p): return p.resolve().relative_to(ROOT.resolve()).as_posix()
def main():
 if Path(str(PARENT)+".sha256").read_text(encoding="ascii").split()[0]!=sha(PARENT): raise ValueError("v418 sidecar mismatch")
 if DEST.exists() or Path(str(DEST)+".sha256").exists() or any(p.exists() for p in BACKUPS): raise FileExistsError("v419 output/backup exists")
 for src,bak in zip([*DOCS,STATUS],BACKUPS):
  with bak.open("xb") as f:f.write(src.read_bytes())
 ptr="data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v419.json"
 report=DOCS[-1]
 s=report.read_text(encoding="utf-8")
 marker="The separate NOAA-20 daily SDR crosswalk reconciles 52/52 DNB InputPointer references from eight sampled VJ146A1 granules and 182 source-LUT references; this is sampled upstream provenance, not all 29 months' pixel-level processing history."
 addition=" NASA LDOPE Known Issue 871 was rechecked on 7 December 2026: its live page still shows Status 'Note', last updated 10 October 2024, and says VCST would deliver a new LUT and reprocess the affected SNPP dates; the public issue page does not record closure (https://landweb.modaps.eosdis.nasa.gov/displayissue?id=871)."
 if marker not in s: raise RuntimeError("expected daily-LUT provenance sentence missing; refusing ambiguous edit")
 s=s.replace(marker,marker+addition)
 report.write_text(s,encoding="utf-8",newline="\n")
 for doc in DOCS:
  if doc==report: continue
  lines=[]
  for line in doc.read_text(encoding="utf-8").splitlines():
   if "Current closure artifact manifest:" in line or "Current closure manifest:" in line:
    line=f"- Current closure artifact manifest: {ptr} (COUNT/COUNT entries verified; SHA-256 sidecar valid)."
   lines.append(line)
  doc.write_text("\n".join(lines)+"\n",encoding="utf-8",newline="\n")
 lines=[]
 for line in report.read_text(encoding="utf-8").splitlines():
  if "Current closure artifact manifest:" in line:
   line=f"- Current closure artifact manifest: {ptr} (COUNT/COUNT entries verified; SHA-256 sidecar valid)."
  lines.append(line)
 report.write_text("\n".join(lines)+"\n",encoding="utf-8",newline="\n")
 parent=json.loads(PARENT.read_text(encoding="utf-8"))
 excluded={rel(p).casefold() for p in [*DOCS,STATUS]}
 index={x["path"]:x for x in parent["files"] if x["path"].replace("\\","/").casefold() not in excluded}
 for item in [Path(__file__),*DOCS,*BACKUPS]:
  q=rel(item);index[q]={"path":q,"size_bytes":item.stat().st_size,"sha256":sha(item)}
 count=len(index)
 for doc in DOCS:
  doc.write_text(doc.read_text(encoding="utf-8").replace("COUNT/COUNT",f"{count}/{count}"),encoding="utf-8",newline="\n")
  q=rel(doc);index[q]={"path":q,"size_bytes":doc.stat().st_size,"sha256":sha(doc)}
 entries=[index[k] for k in sorted(index)]
 manifest={"manifest_type":parent["manifest_type"],"created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"version":419,"entries":len(entries),"file_count":len(entries),"files":entries,"note":"v418 plus current live NASA LDOPE issue 871 status recheck (still Note; no public closure record as of 2026-12-07), synchronized active pointers and immutable pre-v419 backups; closure_status.json excluded to avoid self-reference.","parent_manifest":{"path":PARENT.name,"sha256":sha(PARENT),"entries":parent["entries"]}}
 DEST.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
 side=Path(str(DEST)+".sha256");digest=sha(DEST);side.write_text(f"{digest}  {DEST.name}\n",encoding="ascii",newline="\n")
 status=json.loads(STATUS.read_text(encoding="utf-8"))
 p={"path":ptr,"version":419,"entries":len(entries),"file_count":len(entries),"verified_count":len(entries),"bad_hashes":0,"sha256":digest,"sha256_valid":True,"sidecar":side.name,"scope":manifest["note"]}
 status["closure_artifact_manifest"]=p;status["validation"]["closure_artifact_manifest"]=dict(p)
 STATUS.write_text(json.dumps(status,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
 bad=[]
 for x in entries:
  f=ROOT/x["path"]
  if not f.is_file() or f.stat().st_size!=x["size_bytes"] or sha(f)!=x["sha256"]:bad.append(x["path"])
 if bad:raise RuntimeError(str(bad[:20]))
 if side.read_text(encoding="ascii").split()[0]!=sha(DEST):raise RuntimeError("v419 sidecar mismatch")
 print(json.dumps({"version":419,"entries":len(entries),"verified":len(entries)-len(bad),"bad_hashes":len(bad),"sha256":sha(DEST),"sidecar_valid":True},indent=2))
if __name__=="__main__":main()
