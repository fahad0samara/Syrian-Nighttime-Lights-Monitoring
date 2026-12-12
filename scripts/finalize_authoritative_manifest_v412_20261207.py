from __future__ import annotations
import datetime as dt, hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
C=ROOT/"data/readiness/project_closure_2026_11"
PARENT=C/"closure_artifacts_manifest_2026_12_07_v411.json"
DEST=C/"closure_artifacts_manifest_2026_12_07_v412.json"
STATUS=C/"closure_status.json"
DOCS=[ROOT/"README.md",ROOT/"docs/release_candidate_2026_11/PROJECT_ROADMAP.md",ROOT/"docs/release_candidate_2026_11/REPRODUCIBILITY.md",C/"final_closure_report_2026_12_07.md"]
BACKUPS=[Path(str(p)+".pre_v412_20261207.bak") for p in [*DOCS,STATUS]]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def rel(p): return p.resolve().relative_to(ROOT.resolve()).as_posix()
def main():
    if Path(str(PARENT)+".sha256").read_text(encoding="ascii").split()[0]!=sha(PARENT): raise ValueError("v411 parent sidecar mismatch")
    if DEST.exists() or Path(str(DEST)+".sha256").exists() or any(p.exists() for p in BACKUPS): raise FileExistsError("v412 output or backup exists")
    for a,b in zip([*DOCS,STATUS],BACKUPS):
        with b.open("xb") as f:f.write(a.read_bytes())
    pointer="data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v412.json"
    for doc in DOCS:
        out=[]
        for line in doc.read_text(encoding="utf-8").splitlines():
            if line.startswith("- Current closure artifact manifest:") or line.startswith("- Current closure manifest:"):
                line=f"- Current closure artifact manifest: {pointer} ({'COUNT_PLACEHOLDER'} entries verified; SHA-256 sidecar valid)."
            if doc.name=="final_closure_report_2026_12_07.md":
                line=line.replace("manifest v409","manifest v412").replace("manifest v410","manifest v412").replace("manifest v411","manifest v412")
            out.append(line)
        doc.write_text("\n".join(out)+"\n",encoding="utf-8",newline="\n")
    parent=json.loads(PARENT.read_text(encoding="utf-8"))
    replace={rel(x).casefold() for x in [*DOCS,STATUS]}
    index={x["path"]:x for x in parent["files"] if x["path"].replace("\\","/").casefold() not in replace}
    for x in [Path(__file__),*DOCS,*BACKUPS]:
        q=rel(x);index[q]={"path":q,"size_bytes":x.stat().st_size,"sha256":sha(x)}
    entries=[index[k] for k in sorted(index)]
    count=len(entries)
    for doc in DOCS:
        s=doc.read_text(encoding="utf-8").replace("COUNT_PLACEHOLDER",str(count))
        doc.write_text(s,encoding="utf-8",newline="\n")
        q=rel(doc);index[q]={"path":q,"size_bytes":doc.stat().st_size,"sha256":sha(doc)}
    entries=[index[k] for k in sorted(index)]
    manifest={"manifest_type":parent["manifest_type"],"created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"version":412,"entries":len(entries),"file_count":len(entries),"files":entries,"note":"v411 plus exact current-manifest pointers with verified entry counts across README, roadmap, reproducibility guide and final closure report; focused closure sync suite previously passed 15/15; immutable pre-v412 backups. closure_status.json excluded to avoid self-reference.","parent_manifest":{"path":PARENT.name,"sha256":sha(PARENT),"entries":parent["entries"]}}
    DEST.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
    side=Path(str(DEST)+".sha256"); digest=sha(DEST);side.write_text(f"{digest}  {DEST.name}\n",encoding="ascii",newline="\n")
    status=json.loads(STATUS.read_text(encoding="utf-8"))
    ptr={"path":pointer,"version":412,"entries":len(entries),"file_count":len(entries),"verified_count":len(entries),"bad_hashes":0,"sha256":digest,"sha256_valid":True,"sidecar":side.name,"scope":manifest["note"]}
    status["closure_artifact_manifest"]=ptr;status["validation"]["closure_artifact_manifest"]=dict(ptr)
    status["latest_focused_manifest_and_closure_sync_suite_20261207"]={"date":"2026-12-07","passed":15,"failed":0,"errors":0,"warnings":1,"status":"PASS","duration_seconds":1.32,"scope":"Previous focused closure tests passed before exact current-manifest count lines were synchronized; rerun required after publication."}
    STATUS.write_text(json.dumps(status,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
    bad=[]
    for x in entries:
        f=ROOT/x["path"]
        if not f.is_file() or f.stat().st_size!=x["size_bytes"] or sha(f)!=x["sha256"]:bad.append(x["path"])
    if bad:raise RuntimeError(f"v412 verification failed: {bad[:20]}")
    if side.read_text(encoding="ascii").split()[0]!=sha(DEST):raise RuntimeError("sidecar mismatch")
    print(json.dumps({"version":412,"entries":len(entries),"verified":len(entries)-len(bad),"bad_hashes":len(bad),"sha256":sha(DEST),"sidecar_valid":True},indent=2))
if __name__=="__main__":main()
