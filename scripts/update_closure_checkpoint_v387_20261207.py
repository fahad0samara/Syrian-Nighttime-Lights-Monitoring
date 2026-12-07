from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
STATUS = C / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
BACKUPS = [
    C / "closure_status.json.pre_v387_merra2_scope_clarification_20261207.bak",
    ROOT / "README.md.pre_v387_merra2_scope_clarification_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v387_merra2_scope_clarification_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v387_merra2_scope_clarification_20261207.bak",
]
NOTE = "- MERRA-2 acquisition scope clarification (7 December 2026): one event-specific daily M2T1NXAER.5.12.4 granule for 2025-04-07 was queried through authenticated Earthdata Cloud DAP4 for three Syria-bounded variables only. This does not mean the monthly aerosol series or CAMS EAC4 archive was acquired; the systematic multi-event dust-validation gate remains open. See data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/."


def main():
    if any(p.exists() for p in BACKUPS):
        raise FileExistsError("v387 backup already exists")
    for src, bak in zip([STATUS, *DOCS], BACKUPS, strict=True):
        with bak.open("xb") as f:
            f.write(src.read_bytes())
    s = json.loads(STATUS.read_text(encoding="utf-8"))
    old = s["remaining_limitations"][24]
    if "CAMS EAC4 and MERRA-2 were not acquired" not in old:
        raise ValueError("Unexpected limitation #25")
    s["remaining_limitations"][24] = (
        "CAMS EAC4 remains unacquired because no Copernicus ADS API credentials or saved ADS sign-in are available. The MERRA-2 monthly aerosol series and a multi-event dust reference series remain unacquired; however, one event-specific daily M2T1NXAER.5.12.4 subset for 7 April 2025 was acquired through authenticated Earthdata Cloud DAP4 (three variables, 59 Syria grid-cell centres). This single event is model-reanalysis context, not ground truth or systematic dust validation. No independent dust station/reference series was found in the current raster inventory."
    )
    s["merra2_acquisition_scope_clarification_20261207"] = {
        "status": "ONE_EVENT_DAILY_SUBSET_ACQUIRED; MONTHLY_SERIES_AND_CAMS_NOT_ACQUIRED",
        "collection": "M2T1NXAER.5.12.4",
        "granule_date": "2025-04-07",
        "variables": ["DUEXTTAU", "DUCMASS", "DUSMASS"],
        "syria_grid_cell_centres": 59,
        "systematic_dust_validation": "OPEN",
        "evidence": "data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/",
        "note": "This clarifies the prior inventory statement; it does not supersede the separate MERRA-2 monthly aerosol EULA limitation.",
    }
    STATUS.write_text(
        json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    for p in DOCS:
        t = p.read_text(encoding="utf-8")
        if NOTE not in t:
            marker = (
                "### 7 December 2026 closure checkpoint\n"
                if p.name == "REPRODUCIBILITY.md"
                else "## Authoritative closure status - 7 December 2026\n"
            )
            if marker not in t:
                raise ValueError(f"Missing checkpoint marker in {p}")
            t = t.replace(marker, marker + "\n" + NOTE + "\n", 1)
        p.write_text(t, encoding="utf-8")
    print(
        json.dumps(
            {
                "updated": True,
                "clarification": s["merra2_acquisition_scope_clarification_20261207"],
                "backups": [str(x.relative_to(ROOT)) for x in BACKUPS],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
