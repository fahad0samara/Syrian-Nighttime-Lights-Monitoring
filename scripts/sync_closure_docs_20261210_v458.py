from pathlib import Path
import re
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
old="closure_artifacts_manifest_2026_12_10_v457.json (5264/5264 entries verified"
new="closure_artifacts_manifest_2026_12_10_v458.json (5267/5267 entries verified"
for rel in ["README.md","docs/release_candidate_2026_11/PROJECT_ROADMAP.md","docs/release_candidate_2026_11/REPRODUCIBILITY.md"]:
 p=R/rel; t=p.read_text(encoding="utf-8-sig")
 if old not in t: raise RuntimeError("expected old pointer missing in "+rel)
 t=t.replace(old,new)
 p.write_text(t,encoding="utf-8")
print("updated all three current document pointers to v458")
