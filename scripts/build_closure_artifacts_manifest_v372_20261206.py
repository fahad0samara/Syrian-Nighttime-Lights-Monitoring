from __future__ import annotations
import datetime as dt, hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
C=ROOT/"data/readiness/project_closure_2026_11"
PARENT=C/"closure_artifacts_manifest_2026_12_06_v371.json"
PARENT_HASH="76f0d1cfdcd9c980ea9cf0da817da13329a21b71597255f7cbd4175800229007"
DEST=C/"closure_artifacts_manifest_2026_12_06_v372.json"
NEW=[
"scripts/audit_earthcare_viirs_profile_collocation_20240811_20261206.py",
"tests/test_earthcare_viirs_profile_collocation_20240811_20261206.py",
"scripts/build_closure_artifacts_manifest_v372_20261206.py",
"data/readiness/project_closure_2026_11/earthcare_viirs_profile_collocation_20240811_20261206/earthcare_atlid_profiles_inside_syria_20240811.csv",
"data/readiness/project_closure_2026_11/earthcare_viirs_profile_collocation_20240811_20261206/earthcare_viirs_profile_collocation_20240811_20261206.json",
"data/readiness/project_closure_2026_11/earthcare_viirs_profile_collocation_20240811_20261206/README.md",
"README.md", "docs/release_candidate_2026_11/PROJECT_ROADMAP.md", "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
"README.md.pre_earthcare_viirs_profile_v372_20261206.bak",
"docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_earthcare_viirs_profile_v372_20261206.bak",
"docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_earthcare_viirs_profile_v372_20261206.bak",
"data/readiness/project_closure_2026_11/closure_status.json.pre_earthcare_viirs_profile_v372_20261206.bak",
]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    if DEST.exists() or Path(str(DEST)+".sha256").exists(): raise FileExistsError(DEST)
    if sha(PARENT)!=PARENT_HASH: raise ValueError("Parent manifest hash mismatch")
    side=Path(str(PARENT)+".sha256")
    if not side.is_file() or side.read_text().split()[0]!=PARENT_HASH: raise ValueError("Parent sidecar mismatch")
    d=json.loads(PARENT.read_text(encoding="utf-8")); files={x["path"]:x for x in d["files"]}
    for rel in NEW:
        p=ROOT/rel
        if not p.is_file(): raise FileNotFoundError(p)
        files[rel]={"path":rel,"size_bytes":p.stat().st_size,"sha256":sha(p)}
    items=[files[k] for k in sorted(files)]
    out={"manifest_type":d["manifest_type"],"created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"version":372,"entries":len(items),"file_count":len(items),"files":items,"note":"v371 plus authenticated EarthCARE ATL_AER / VIIRS 2024-08-11 profile-level Syria revalidation, focused tests, evidence CSV/JSON/README, synchronized project documentation and pre-update backups. VIIRS profile-level joined rows were not retained; aggregate matchup statistics are explicitly marked as prior read-only analysis. No production data changed.","parent_manifest":{"path":PARENT.name,"sha256":PARENT_HASH,"entries":d["entries"]}}
    DEST.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    digest=sha(DEST); Path(str(DEST)+".sha256").write_text(f"{digest}  {DEST.name}\n",encoding="ascii")
    print(json.dumps({"path":str(DEST),"entries":len(items),"sha256":digest,"new_entries":len(NEW)},indent=2))
if __name__=="__main__": main()
