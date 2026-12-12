from pathlib import Path
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
old="closure_artifacts_manifest_2026_12_10_v458.json (5267/5267 entries verified"
new="closure_artifacts_manifest_2026_12_10_v460.json (5267/5267 entries verified"
for rel in ["README.md","docs/release_candidate_2026_11/PROJECT_ROADMAP.md","docs/release_candidate_2026_11/REPRODUCIBILITY.md"]:
 p=R/rel; t=p.read_text(encoding="utf-8-sig")
 if old not in t: raise RuntimeError("expected old pointer missing: "+rel)
 p.write_text(t.replace(old,new),encoding="utf-8")
print("all current pointers now target v460")
