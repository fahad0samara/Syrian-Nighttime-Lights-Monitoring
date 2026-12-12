from pathlib import Path
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring-release-v456")
files=[
"README.md",
"docs/PUBLIC_CLONE_TESTING.md",
"docs/release_candidate_2026_11/PUBLIC_REPOSITORY_SCOPE.md",
"docs/release_candidate_2026_11/FINAL_CLOSURE_REPORT_2026_12_09.md",
]
for rel in files:
 p=R/rel; s=p.read_text(encoding="utf-8-sig")
 s=s.replace("398 passed, 567 skipped, 0 failed, 16 warnings","414 passed, 551 skipped, 0 failed, 16 warnings")
 s=s.replace("398 passed, 567 skipped, 0 failed and 16 warnings","414 passed, 551 skipped, 0 failed and 16 warnings")
 s=s.replace("in 52.64 seconds","in 47.91 seconds")
 p.write_text(s,encoding="utf-8")
print("Updated all public-clone records to the final 414 passed / 551 skipped run (47.91 s).")
