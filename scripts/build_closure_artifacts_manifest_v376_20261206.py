from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
C=ROOT/"data/readiness/project_closure_2026_11"
PARENT=C/"closure_artifacts_manifest_2026_12_06_v375.json"
PARENT_HASH="9212340d9719fdf7e0a26c94430cd2f48eb75559985a263a43c4c13622ab1b47"
DEST=C/"closure_artifacts_manifest_2026_12_06_v376.json"
NEW=['scripts/build_closure_artifacts_manifest_v376_20261206.py', 'README.md.pre_v376_final_suite_sync_20261206.bak', 'docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v376_final_suite_sync_20261206.bak', 'docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v376_final_suite_sync_20261206.bak', 'data/readiness/project_closure_2026_11/closure_status.json.pre_v376_final_suite_sync_20261206.bak']
def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
def main() -> None:
    if DEST.exists() or Path(str(DEST)+".sha256").exists():
        raise FileExistsError(DEST)
    if sha(PARENT) != PARENT_HASH:
        raise ValueError("Parent manifest hash mismatch")
    side=Path(str(PARENT)+".sha256")
    if not side.is_file() or side.read_text().split()[0] != PARENT_HASH:
        raise ValueError("Parent sidecar mismatch")
    parent=json.loads(PARENT.read_text(encoding="utf-8"))
    files={item["path"]:item for item in parent["files"]}
    parent_files=set(files)
    for rel in NEW:
        path=ROOT/rel
        if not path.is_file():
            raise FileNotFoundError(path)
        files[rel]={"path":rel,"size_bytes":path.stat().st_size,"sha256":sha(path)}
    entries=[files[key] for key in sorted(files)]
    if len(entries) != parent["entries"] + len(set(NEW)-parent_files):
        raise ValueError("Unexpected v376 entry count")
    result={"manifest_type":parent["manifest_type"],"created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"version":376,"entries":len(entries),"file_count":len(entries),"files":entries,"note":"v375 plus final verified full-suite result (914 passed, zero failed/errors, 16 warnings, 173.72 seconds), synchronized current document pointers and exclusive pre-update backups. Production data unchanged.","parent_manifest":{"path":PARENT.name,"sha256":PARENT_HASH,"entries":parent["entries"]}}
    DEST.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    digest=sha(DEST)
    Path(str(DEST)+".sha256").write_text(f"{digest}  {DEST.name}\n",encoding="ascii")
    print(json.dumps({"path":str(DEST),"entries":len(entries),"sha256":digest,"new_entries":len(set(NEW)-parent_files)},indent=2))
if __name__ == "__main__":
    main()
