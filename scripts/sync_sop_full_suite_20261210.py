from pathlib import Path
p=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring/docs/release_candidate_2026_11/REPRODUCIBILITY.md")
t=p.read_text(encoding="utf-8-sig")
t=t.replace("Runtime is recorded in closure_status.json under validation.latest_full_suite.duration_seconds.","Runtime in seconds is recorded in closure_status.json under validation.latest_full_suite.duration_seconds.")
p.write_text(t,encoding="utf-8")
