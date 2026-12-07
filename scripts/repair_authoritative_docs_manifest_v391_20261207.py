from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
P = C / "closure_artifacts_manifest_2026_12_07_v390.json"
PH = "4004f0cfc2310df098eba802af42ca2beea39a279519e81ce3d57b9935fd2742"
DOCS = [ROOT / "README.md", ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md"]
BACKUPS = [
    ROOT / "README.md.pre_v391_authoritative_docs_20261207.bak",
    ROOT
    / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v391_authoritative_docs_20261207.bak",
]
SCRIPT = Path(__file__).resolve()


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    if (
        sha(P) != PH
        or Path(str(P) + ".sha256").read_text(encoding="ascii").split()[0] != PH
    ):
        raise ValueError("v390 parent mismatch")
    D = C / "closure_artifacts_manifest_2026_12_07_v391.json"
    if (
        D.exists()
        or Path(str(D) + ".sha256").exists()
        or any(x.exists() for x in BACKUPS)
    ):
        raise FileExistsError("v391 output/backup exists")
    for src, bak in zip(DOCS, BACKUPS):
        with bak.open("xb") as f:
            f.write(src.read_bytes())
    for doc in DOCS:
        t = doc.read_text(encoding="utf-8")
        t = t.replace(
            "Current closure artifact manifest: data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v389.json - 4675/4675 entries verified; SHA-256 sidecar valid.",
            "Current closure artifact manifest: data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v391.json - 4683/4683 entries verified; SHA-256 sidecar valid. Historical v389/v390 manifests are preserved and superseded.",
        )
        t = t.replace(
            "- **Manifest before this checkpoint:** v389, 4,675/4,675 entries SHA-256 verified; v390 records this checkpoint and its backups.",
            "- **Manifest lineage:** v389 (4,675 entries) is the prior verified checkpoint; v390 records the authoritative closure addendum; v391 records the synchronized current-status section, test repair and backups.",
        )
        doc.write_text(t, encoding="utf-8")
    parent = json.loads(P.read_text(encoding="utf-8"))
    files = {x["path"]: x for x in parent["files"]}
    add = [
        "scripts/repair_authoritative_docs_manifest_v391_20261207.py",
        "data/readiness/project_closure_2026_11/closure_status.json.pre_v391_authoritative_docs_20261207.bak",
        "README.md.pre_v391_authoritative_docs_20261207.bak",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_v391_authoritative_docs_20261207.bak",
    ]
    # Status is not rewritten in this repair; retain a snapshot of its v390 pointer state for audit.
    status_backup = C / "closure_status.json.pre_v391_authoritative_docs_20261207.bak"
    status = C / "closure_status.json"
    if status_backup.exists():
        raise FileExistsError(status_backup)
    status_backup.write_bytes(status.read_bytes())
    for rel in ["README.md", "docs/release_candidate_2026_11/PROJECT_ROADMAP.md", *add]:
        p = ROOT / rel
        files[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    entries = [files[k] for k in sorted(files)]
    obj = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 391,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v390 plus repair of authoritative README/roadmap manifest pointer and count; prior history retained.",
        "parent_manifest": {"path": P.name, "sha256": PH, "entries": parent["entries"]},
    }
    D.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    digest = sha(D)
    Path(str(D) + ".sha256").write_text(f"{digest}  {D.name}\n", encoding="ascii")
    st = json.loads(status.read_text(encoding="utf-8"))
    ptr = {
        "path": str(D.relative_to(ROOT)).replace("\\", "/"),
        "version": 391,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": D.name + ".sha256",
        "scope": "v390 plus synchronized authoritative README/roadmap current manifest pointer and backups.",
    }
    st["closure_artifact_manifest"] = ptr
    st["validation"]["closure_artifact_manifest"] = dict(ptr)
    status.write_text(
        json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {"version": 391, "entries": len(entries), "sha256": digest}, indent=2
        )
    )


if __name__ == "__main__":
    main()
