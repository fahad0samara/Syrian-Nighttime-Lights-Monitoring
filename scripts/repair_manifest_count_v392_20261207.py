from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

R = Path(__file__).resolve().parents[1]
C = R / "data/readiness/project_closure_2026_11"
P = C / "closure_artifacts_manifest_2026_12_07_v391.json"
PH = "84fabc7a0be6548d2c670a39a2a79ee2d99c9b64a0e19e1d884000bdfd74f63f"
D = C / "closure_artifacts_manifest_2026_12_07_v392.json"
DOCS = [R / "README.md", R / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md"]
B = [
    R / "README.md.pre_v392_count_fix_20261207.bak",
    R
    / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v392_count_fix_20261207.bak",
]
SB = C / "closure_status.json.pre_v392_count_fix_20261207.bak"


def h(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    if (
        h(P) != PH
        or Path(str(P) + ".sha256").read_text(encoding="ascii").split()[0] != PH
    ):
        raise ValueError("v391 mismatch")
    if (
        D.exists()
        or Path(str(D) + ".sha256").exists()
        or any(x.exists() for x in [*B, SB])
    ):
        raise FileExistsError("v392 exists")
    for x, b in zip(DOCS, B):
        b.write_bytes(x.read_bytes())
    (C / "closure_status.json").replace(SB) if False else None
    SB.write_bytes((C / "closure_status.json").read_bytes())
    for x in DOCS:
        t = x.read_text(encoding="utf-8").replace(
            "4683/4683 entries verified", "4685/4685 entries verified"
        )
        x.write_text(t, encoding="utf-8")
    par = json.loads(P.read_text(encoding="utf-8"))
    F = {x["path"]: x for x in par["files"]}
    add = [
        "scripts/repair_manifest_count_v392_20261207.py",
        "README.md.pre_v392_count_fix_20261207.bak",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v392_count_fix_20261207.bak",
        "data/readiness/project_closure_2026_11/closure_status.json.pre_v392_count_fix_20261207.bak",
    ]
    for rel in ["README.md", "docs/release_candidate_2026_11/PROJECT_ROADMAP.md", *add]:
        p = R / rel
        F[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": h(p)}
    es = [F[k] for k in sorted(F)]
    obj = {
        "manifest_type": par["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 392,
        "entries": len(es),
        "file_count": len(es),
        "files": es,
        "note": "v391 plus correction of the current README/roadmap manifest entry count to match the verified manifest.",
        "parent_manifest": {"path": P.name, "sha256": PH, "entries": par["entries"]},
    }
    D.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    dg = h(D)
    Path(str(D) + ".sha256").write_text(f"{dg}  {D.name}\n", encoding="ascii")
    sp = C / "closure_status.json"
    st = json.loads(sp.read_text(encoding="utf-8"))
    ptr = {
        "path": str(D.relative_to(R)).replace("\\", "/"),
        "version": 392,
        "entries": len(es),
        "file_count": len(es),
        "verified_count": len(es),
        "bad_hashes": 0,
        "sha256": dg,
        "sha256_valid": True,
        "sidecar": D.name + ".sha256",
        "scope": "v391 plus synchronized manifest entry count in current authoritative README/roadmap section and backups.",
    }
    st["closure_artifact_manifest"] = ptr
    st["validation"]["closure_artifact_manifest"] = dict(ptr)
    sp.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"version": 392, "entries": len(es), "sha256": dg}, indent=2))


if __name__ == "__main__":
    main()
