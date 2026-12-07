from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
P = C / "closure_artifacts_manifest_2026_12_07_v386.json"
PH = "7055643505dc3954c40ccd8369d4530c290b170d38354bb61ee2f20a5cac58f9"
D = C / "closure_artifacts_manifest_2026_12_07_v387.json"
UPDATED = [
    "README.md",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
ADDED = [
    "scripts/update_closure_checkpoint_v387_20261207.py",
    "scripts/build_closure_artifacts_manifest_v387_20261207.py",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v387_merra2_scope_clarification_20261207.bak",
    "README.md.pre_v387_merra2_scope_clarification_20261207.bak",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v387_merra2_scope_clarification_20261207.bak",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md.pre_v387_merra2_scope_clarification_20261207.bak",
]


def h(p):
    z = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1048576), b""):
            z.update(b)
    return z.hexdigest()


def main():
    if D.exists() or Path(str(D) + ".sha256").exists():
        raise FileExistsError(D)
    if h(P) != PH or Path(str(P) + ".sha256").read_text().split()[0] != PH:
        raise ValueError("v386 parent mismatch")
    old = json.loads(P.read_text(encoding="utf-8"))
    files = {x["path"]: x for x in old["files"]}
    if not set(UPDATED).issubset(files) or set(ADDED) & set(files):
        raise ValueError("manifest path overlap/missing")
    for rel in UPDATED + ADDED:
        p = ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(p)
        files[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": h(p)}
    entries = [files[k] for k in sorted(files)]
    if len(entries) != 4669:
        raise ValueError(f"Expected 4669 entries, got {len(entries)}")
    obj = {
        "manifest_type": old["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 387,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v386 plus explicit distinction between one event-specific daily MERRA-2 DAP4 subset and the still-unacquired monthly MERRA-2/CAMS series; no production correction.",
        "parent_manifest": {"path": P.name, "sha256": PH, "entries": old["entries"]},
    }
    D.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    digest = h(D)
    Path(str(D) + ".sha256").write_text(f"{digest}  {D.name}\n", encoding="ascii")
    print(
        json.dumps(
            {"version": 387, "entries": len(entries), "sha256": digest}, indent=2
        )
    )


if __name__ == "__main__":
    main()
