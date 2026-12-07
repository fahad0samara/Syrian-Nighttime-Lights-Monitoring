from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
C=ROOT/"data/readiness/project_closure_2026_11"
PARENT=C/"closure_artifacts_manifest_2026_12_06_v372.json"
PARENT_HASH="a97d662a052560e9f4bba5e1a85a341914ab21cc6fe5950341ea73152d952a88"
DEST=C/"closure_artifacts_manifest_2026_12_06_v373.json"
NEW=['scripts/audit_earthcare_viirs_profile_pixel_collocation_20240811_20261206.py', 'tests/test_earthcare_viirs_profile_pixel_collocation_20240811_20261206.py', 'scripts/build_closure_artifacts_manifest_v373_20261206.py', 'data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_20261206/earthcare_viirs_profile_level_pixel_matches_20240811.csv', 'data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_20261206/earthcare_viirs_profile_level_pixel_matches_20240811_20261206.json', 'data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_20261206/README.md', 'data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_v2_20261206/earthcare_viirs_profile_level_pixel_matches_20240811.csv', 'data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_v2_20261206/earthcare_viirs_profile_level_pixel_matches_20240811_20261206.json', 'data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_v2_20261206/README.md', 'data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_v3_20261206/earthcare_viirs_profile_level_pixel_matches_20240811.csv', 'data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_v3_20261206/earthcare_viirs_profile_level_pixel_matches_20240811_20261206.json', 'data/readiness/project_closure_2026_11/earthcare_viirs_profile_pixel_collocation_20240811_v3_20261206/README.md', 'README.md', 'docs/release_candidate_2026_11/PROJECT_ROADMAP.md', 'docs/release_candidate_2026_11/REPRODUCIBILITY.md', 'README.md.pre_earthcare_viirs_pixel_v373_20261206.bak', 'docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_earthcare_viirs_pixel_v373_20261206.bak', 'docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_earthcare_viirs_pixel_v373_20261206.bak', 'data/readiness/project_closure_2026_11/closure_status.json.pre_earthcare_viirs_pixel_v373_20261206.bak', 'data/readiness/project_closure_2026_11/authoritative_manifest_pointer_consistency_2026_12_04.json', 'data/readiness/project_closure_2026_11/authoritative_manifest_pointer_consistency_2026_12_04.md']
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
    if len(entries) != parent["entries"] + len(set(NEW) - parent_files) :
        raise ValueError("Unexpected v373 entry count")
    result={"manifest_type":parent["manifest_type"],"created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"version":373,"entries":len(entries),"file_count":len(entries),"files":entries,"note":"v372 plus the EarthCARE?VIIRS 2024-08-11 per-profile nearest-pixel A1/A2 join, direct per-pixel UTC_Time reconciliation, QA decoding, tests, three preserved versioned evidence outputs, synchronized documentation and pre-update backups. The earlier 10-minute SNPP threshold count is superseded by direct UTC_Time matching. No production data changed.","parent_manifest":{"path":PARENT.name,"sha256":PARENT_HASH,"entries":parent["entries"]}}
    DEST.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    digest=sha(DEST)
    Path(str(DEST)+".sha256").write_text(f"{digest}  {DEST.name}\n",encoding="ascii")
    print(json.dumps({"path":str(DEST),"entries":len(entries),"sha256":digest,"new_entries":len(set(NEW) - set(parent_files))},indent=2))
if __name__ == "__main__":
    main()
