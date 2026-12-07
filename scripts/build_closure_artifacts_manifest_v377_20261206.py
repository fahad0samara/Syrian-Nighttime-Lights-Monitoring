from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
C=ROOT/"data/readiness/project_closure_2026_11"
PARENT=C/"closure_artifacts_manifest_2026_12_06_v376.json"
PARENT_HASH="01ac33d753cd13bab96be7233c15d2904f57abc9a47ed1a8bf6c119878f93a13"
DEST=C/"closure_artifacts_manifest_2026_12_06_v377.json"
NEW=['scripts/build_closure_artifacts_manifest_v377_20261206.py', 'README.md', 'docs/release_candidate_2026_11/PROJECT_ROADMAP.md', 'docs/release_candidate_2026_11/REPRODUCIBILITY.md', 'data/readiness/project_closure_2026_11/authoritative_manifest_pointer_consistency_2026_12_04.json', 'data/readiness/project_closure_2026_11/authoritative_manifest_pointer_consistency_2026_12_04.md', 'README.md.pre_v377_pointer_manifest_sync_20261206.bak', 'docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v377_pointer_manifest_sync_20261206.bak', 'docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v377_pointer_manifest_sync_20261206.bak', 'data/readiness/project_closure_2026_11/closure_status.json.pre_v377_pointer_manifest_sync_20261206.bak']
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
        raise ValueError("Unexpected v377 entry count")
    result={"manifest_type":parent["manifest_type"],"created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"version":377,"entries":len(entries),"file_count":len(entries),"files":entries,"note":"v376 plus synchronized README, roadmap, reproducibility checkpoint, seven-check manifest pointer audit outputs and pre-update backups. Final full suite: 914 passed, zero failed/errors, 16 warnings, 173.72 seconds. Production data unchanged.","parent_manifest":{"path":PARENT.name,"sha256":PARENT_HASH,"entries":parent["entries"]}}
    DEST.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    digest=sha(DEST)
    Path(str(DEST)+".sha256").write_text(f"{digest}  {DEST.name}\n",encoding="ascii")
    print(json.dumps({"path":str(DEST),"entries":len(entries),"sha256":digest,"new_entries":len(set(NEW)-parent_files)},indent=2))
if __name__ == "__main__":
    main()
