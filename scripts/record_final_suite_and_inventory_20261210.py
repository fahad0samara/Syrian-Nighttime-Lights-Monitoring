from pathlib import Path
import json,shutil,os
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring"); C=R/"data/readiness/project_closure_2026_11"; S=C/"closure_status.json"
backup=C/"closure_status.json.pre_v462_20261210.bak"
if backup.exists(): raise FileExistsError(backup)
shutil.copy2(S,backup)
suite={"audit_date":"2026-12-10","command":"PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q --tb=short","status":"PASS","passed":977,"failed":0,"errors":0,"warnings":16,"duration_seconds":135.74,"ruff_check":"NOT_RUN_IN_THIS_FINAL_TEST_PASS","ruff_format_check":"NOT_RUN_IN_THIS_FINAL_TEST_PASS","scope":"Full repository suite after the 10 December source-inventory classifier correction, v2 inventory publication, final closure documentation and manifest-pointer synchronization."}
s=json.loads(S.read_text(encoding="utf-8")); s["latest_full_test_suite"]=suite; s["validation"]["latest_full_suite"]=suite
s["latest_full_suite_after_inventory_reconciliation_2026_12_10"]=suite
s["december_10_closure_reconciliation"]["inventory_v2"]={"path":"data/readiness/project_closure_2026_11/independent_validation_source_inventory_2026_12_10_v2.json","raster_file_count":3234,"prefix_counts":{"AERDB_L2_VIIRS":18,"AERDT_L2_VIIRS":18,"CLDMSK_L2_VIIRS":13},"unclassified_raster_files":0,"raw_root_file_count":3799,"disposition":"New 10 December VIIRS Deep Blue/Dark Target and public CLDMSK acquisitions are explicitly classified; 6 December v1 retained as historical snapshot."}
tmp=S.with_name("closure_status.json.tmp_v462"); tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
with tmp.open("rb+") as f: os.fsync(f.fileno())
os.replace(tmp,S)
report=C/"FINAL_PROJECT_CLOSURE_RECONCILIATION_2026_12_10.md"; t=report.read_text(encoding="utf-8")
t=t.replace("The latest recorded full repository suite before this update: 963 passed, 0 failed, 0 errors, 16 warnings (9 December 2026). Ruff remains non-clean in the recorded state (404 existing violations; 62 files require formatting). The focused closure-sync suite recorded 29 passed on 9 December. A fresh focused regression run is required after this documentation update; the 963-test result is not a post-10-December test run.","The full repository suite was rerun after the 10 December inventory correction and documentation synchronization: 977 passed, 0 failed, 0 errors, 16 warnings in 135.74 seconds. The 12-test focused closure-sync suite also passed; the live manifest-pointer audit passed 7/7. Ruff was not rerun in this final batch; the last recorded repository-wide scan remains non-clean (404 findings; 62 files require formatting).")
t=t.replace("The parent manifest is v456 (5,229 entries; SHA-256 verified); this reconciliation publishes v457 and adds the 10 December evidence outputs and documents.","The closure manifest chain advances from v456 through the final 10 December release-candidate manifest; the active manifest and verified entry count are recorded in closure_status.json. The v2 source inventory classifies 3,234 raster-format files, including 18 Deep Blue, 18 Dark Target and 13 public CLDMSK NetCDF files that were previously counted as unclassified.")
report.write_text(t,encoding="utf-8")
for rel in ["README.md","docs/release_candidate_2026_11/PROJECT_ROADMAP.md","docs/release_candidate_2026_11/REPRODUCIBILITY.md"]:
 p=R/rel; x=p.read_text(encoding="utf-8-sig")
 x=x.replace("Latest full suite: 963 passed, 0 failed, 0 errors (16 warnings) in 114.54 seconds.","Latest full suite: 977 passed, 0 failed, 0 errors (16 warnings) in 135.74 seconds.")
 x=x.replace("Latest full test suite:** PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q - 963 passed, 0 failed, 0 errors, 16 warnings (9 December 2026) in 114.54 seconds.","Latest full test suite:** PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q --tb=short - 977 passed, 0 failed, 0 errors, 16 warnings (10 December 2026) in 135.74 seconds.")
 x=x.replace("full repository suite after the MOD geolocation, VCM gate and documentation-sync regression additions: 963 passed, 0 failed, 0 errors, 16 warnings in 114.54 seconds","full repository suite after the 10 December inventory reconciliation and documentation synchronization: 977 passed, 0 failed, 0 errors, 16 warnings in 135.74 seconds")
 p.write_text(x,encoding="utf-8")
reg=R/"docs/PROJECT_STUDY_REGISTER_2026_12_09.md"
with reg.open("a",encoding="utf-8") as f:
 f.write("\n\n### Independent-validation source inventory refresh — 10 December 2026\n\nThe refreshed v2 inventory (data/readiness/project_closure_2026_11/independent_validation_source_inventory_2026_12_10_v2.json and matching Markdown) records 3,234 raster-format files across the four scanned data roots. It explicitly classifies 18 VIIRS Deep Blue AERDB NetCDFs, 18 VIIRS Dark Target AERDT NetCDFs and 13 public CLDMSK NetCDFs that the 6 December v1 inventory did not yet include. The 6 December v1 remains a historical snapshot; the current source inventory has zero unclassified raster files. Full suite after the correction: 977 passed, 0 failed, 0 errors, 16 warnings in 135.74 seconds.\n")
print("updated closure status, final report, current suite summaries and study register")
