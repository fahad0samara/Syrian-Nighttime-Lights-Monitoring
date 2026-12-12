from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
P = C / "closure_artifacts_manifest_2026_12_09_v453.json"
D = C / "closure_artifacts_manifest_2026_12_09_v454.json"
PARENT_SHA = "3136d8a7f1e998a7902b419ce53d8e1fe2cd7a26f1b4036e1d327921e5391a5f"


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def main():
    if D.exists() or Path(str(D) + ".sha256").exists():
        raise FileExistsError(D)
    if (
        sha(P) != PARENT_SHA
        or Path(str(P) + ".sha256").read_text(encoding="ascii").split()[0] != PARENT_SHA
    ):
        raise ValueError("v453 parent mismatch")
    parent = json.loads(P.read_text(encoding="utf-8"))
    entries = {x["path"]: dict(x) for x in parent["files"]}
    added = [
        "data/readiness/project_closure_2026_11/closure_status.json.pre_v454_status_snapshot_note.bak",
        "data/readiness/project_closure_2026_11/closure_status.json.pre_v455_20261209.bak",
        "scripts/finalize_authoritative_manifest_v454_20261209.py",
        "scripts/update_closure_checkpoint_v454_20261209.py",
        "scripts/audit_authoritative_manifest_pointer_consistency_2026_12_09_v454.py",
    ]
    changed = 0
    for rel, item in entries.items():
        p = ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(p)
        h = sha(p)
        n = p.stat().st_size
        if h != item["sha256"] or n != item["size_bytes"]:
            item.update(sha256=h, size_bytes=n)
            changed += 1
    for rel in added:
        if rel in entries:
            raise ValueError("already in parent: " + rel)
        p = ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(p)
        entries[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    ordered = [entries[k] for k in sorted(entries)]
    payload = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 454,
        "entries": len(ordered),
        "file_count": len(ordered),
        "files": ordered,
        "note": "v453 plus final synchronized v13 inventory snapshot scope, closure-status snapshot backup and v454 manifest/checkpoint/pointer-audit scripts. A1 upstream coverage remains partial; original VCM and intermediate lineage unresolved; release PARTIALLY_COMPLETE.",
        "parent_manifest": {
            "path": P.name,
            "sha256": PARENT_SHA,
            "entries": parent["entries"],
        },
    }
    D.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    digest = sha(D)
    Path(str(D) + ".sha256").write_text(f"{digest}  {D.name}\n", encoding="ascii")
    print(
        json.dumps(
            {
                "version": 454,
                "entries": len(ordered),
                "added_entries": len(added),
                "changed_existing_entries": changed,
                "sha256": digest,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
