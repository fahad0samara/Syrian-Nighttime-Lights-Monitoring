from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
C=ROOT/"data/readiness/project_closure_2026_11"
PARENT=C/"closure_artifacts_manifest_2026_12_06_v373.json"
PARENT_HASH="ed5e8ad3d1c34b642257e62797f99aeda9384d621b3d4ee20693d466ee35bd96"
DEST=C/"closure_artifacts_manifest_2026_12_06_v374.json"
NEW=['scripts/build_closure_artifacts_manifest_v374_20261206.py', 'README.md.pre_v374_authority_sync_20261206.bak', 'docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v374_authority_sync_20261206.bak', 'docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v374_authority_sync_20261206.bak']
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
        raise ValueError("Unexpected v374 entry count")
    result={"manifest_type":parent["manifest_type"],"created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"version":374,"entries":len(entries),"file_count":len(entries),"files":entries,"note":"v373 plus exact reproducibility-checkpoint wording repair, synchronized current manifest pointers and preserved pre-update documentation backups. Scientific conclusions and production data are unchanged.","parent_manifest":{"path":PARENT.name,"sha256":PARENT_HASH,"entries":parent["entries"]}}
    DEST.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    digest=sha(DEST)
    Path(str(DEST)+".sha256").write_text(f"{digest}  {DEST.name}\n",encoding="ascii")
    print(json.dumps({"path":str(DEST),"entries":len(entries),"sha256":digest,"new_entries":len(set(NEW)-parent_files)},indent=2))
if __name__ == "__main__":
    main()
