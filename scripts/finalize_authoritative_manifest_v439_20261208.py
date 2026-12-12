"""Rebuild local closure manifest v439 with project-relative paths only."""

from pathlib import Path
import hashlib
import json
import os
import datetime as dt

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
P = C / "closure_artifacts_manifest_2026_12_08_v438.json"
D = C / "closure_artifacts_manifest_2026_12_08_v439.json"
STATUS = C / "closure_status.json"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def atomic(p, b):
    t = p.with_name(p.name + ".v439.tmp")
    t.write_bytes(b)
    os.replace(t, p)


def main():
    side = Path(str(P) + ".sha256")
    if sha(P) != side.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v438 sidecar mismatch")
    parent = json.loads(P.read_text(encoding="utf-8-sig"))
    index = {}
    for item in parent["files"]:
        x = dict(item)
        q = Path(x["path"])
        if q.is_absolute():
            try:
                x["path"] = q.resolve().relative_to(ROOT.resolve()).as_posix()
            except ValueError:
                raise RuntimeError("path outside project root: " + str(q))
        if x["path"] in index:
            raise RuntimeError("duplicate normalized path: " + x["path"])
        index[x["path"]] = x
    rels = [
        "README.md",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
        "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
        "data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_07.md",
        "scripts/finalize_authoritative_manifest_v439_20261208.py",
    ]
    for rel in rels:
        p = ROOT / rel
        if not p.is_file():
            raise RuntimeError("missing artifact: " + rel)
        index[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    files = [index[k] for k in sorted(index)]
    if any(Path(x["path"]).is_absolute() for x in files):
        raise RuntimeError("absolute path remains")
    for x in files:
        p = ROOT / x["path"]
        if (
            not p.is_file()
            or p.stat().st_size != x["size_bytes"]
            or sha(p) != x["sha256"]
        ):
            raise RuntimeError("artifact verification failed: " + x["path"])
    obj = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 439,
        "entries": len(files),
        "file_count": len(files),
        "files": files,
        "note": "v438 plus project-relative normalization of five legacy absolute Windows backup paths, synchronized current docs/report and v439 finalizer; mutable closure_status pointer registry and manifest self/sidecar excluded to avoid circular hashing; release remains PARTIALLY_COMPLETE.",
        "parent_manifest": {
            "path": P.name,
            "sha256": sha(P),
            "entries": parent["entries"],
        },
    }
    raw = (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    atomic(D, raw)
    digest = sha(D)
    sideout = Path(str(D) + ".sha256")
    atomic(sideout, f"{digest}  {D.name}\n".encode("ascii"))
    s = json.loads(STATUS.read_text(encoding="utf-8-sig"))
    rec = {
        "path": D.relative_to(ROOT).as_posix(),
        "version": 439,
        "entries": len(files),
        "file_count": len(files),
        "verified_count": len(files),
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": sideout.name,
        "scope": obj["note"],
    }
    s["closure_artifact_manifest"] = rec
    s.setdefault("validation", {})["closure_artifact_manifest"] = dict(rec)
    atomic(STATUS, (json.dumps(s, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    if sha(D) != sideout.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v439 sidecar mismatch")
    s2 = json.loads(STATUS.read_text(encoding="utf-8-sig"))
    if s2["closure_artifact_manifest"] != s2["validation"]["closure_artifact_manifest"]:
        raise RuntimeError("status pointers differ")
    for x in files:
        p = ROOT / x["path"]
        if (
            not p.is_file()
            or p.stat().st_size != x["size_bytes"]
            or sha(p) != x["sha256"]
        ):
            raise RuntimeError("post-publication mismatch: " + x["path"])
    print(
        json.dumps(
            {
                "version": 439,
                "entries": len(files),
                "absolute_paths": sum(Path(x["path"]).is_absolute() for x in files),
                "bad_hashes": 0,
                "sha256": digest,
                "sidecar_valid": True,
                "status_pointers_equal": True,
                "release_status": s2.get("release_status"),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
