from pathlib import Path
import hashlib
import json
import datetime as dt
import os

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
P = C / "closure_artifacts_manifest_2026_12_08_v437.json"
D = C / "closure_artifacts_manifest_2026_12_08_v438.json"
STATUS = C / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
]
ADDED = [
    ROOT / "docs/release_candidate_2026_11/CLOSURE_UPDATE_2026_12_08.md",
    ROOT / "docs/release_candidate_2026_11/ENCODING_SAFE_CURRENT_SUMMARY_2026_12_08.md",
    ROOT / "docs/release_candidate_2026_11/DOCUMENTATION_ENCODING_NOTICE_2026_12_08.md",
    ROOT / "docs/release_candidate_2026_11/SCIENTIFIC_GATE_DECISION_2026_12_08.md",
]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def atomic(path, data):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def main():
    side = Path(str(P) + ".sha256")
    if sha(P) != side.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v437 sidecar mismatch")
    parent = json.loads(P.read_text(encoding="utf-8-sig"))
    index = {x["path"]: x for x in parent["files"]}
    for p in [*DOCS, *ADDED, Path(__file__)]:
        if not p.is_file():
            raise RuntimeError("missing required artifact " + str(p))
        rel = p.resolve().relative_to(ROOT.resolve()).as_posix()
        index[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    entries = [index[k] for k in sorted(index)]
    note = "v437 plus synchronized 8 December PR closure/scientific decision documents, UTF-8 notice/summary, v438 pointers and finalizer; release remains PARTIALLY_COMPLETE."
    obj = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 438,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": note,
        "parent_manifest": {
            "path": P.name,
            "sha256": sha(P),
            "entries": parent["entries"],
        },
    }
    # Publish v438 manifest and sidecar, then synchronized status pointers.
    raw = (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    atomic(D, raw)
    digest = sha(D)
    atomic(Path(str(D) + ".sha256"), f"{digest}  {D.name}\n".encode("ascii"))
    rec = {
        "path": D.relative_to(ROOT).as_posix(),
        "version": 438,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": Path(str(D) + ".sha256").name,
        "scope": note,
    }
    s = json.loads(STATUS.read_text(encoding="utf-8-sig"))
    s["closure_artifact_manifest"] = rec
    s.setdefault("validation", {})["closure_artifact_manifest"] = dict(rec)
    atomic(STATUS, (json.dumps(s, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    # Verify every entry, manifest sidecar, and pointer equality after publication.
    bad = []
    for x in entries:
        q = ROOT / x["path"]
        if (
            not q.is_file()
            or q.stat().st_size != x["size_bytes"]
            or sha(q) != x["sha256"]
        ):
            bad.append(x["path"])
    if bad:
        raise RuntimeError("manifest verification failures: " + repr(bad[:20]))
    if sha(D) != Path(str(D) + ".sha256").read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v438 sidecar mismatch")
    s2 = json.loads(STATUS.read_text(encoding="utf-8-sig"))
    if s2["closure_artifact_manifest"] != s2["validation"]["closure_artifact_manifest"]:
        raise RuntimeError("status pointers mismatch")
    print(
        json.dumps(
            {
                "version": 438,
                "entries": len(entries),
                "verified": len(entries),
                "bad_hashes": len(bad),
                "sha256": digest,
                "sidecar_valid": True,
                "status_pointers_equal": True,
                "release_status": s2.get("release_status"),
                "added_or_refreshed": [
                    x["path"]
                    for x in entries
                    if x["path"].endswith(
                        (
                            "CLOSURE_UPDATE_2026_12_08.md",
                            "ENCODING_SAFE_CURRENT_SUMMARY_2026_12_08.md",
                            "DOCUMENTATION_ENCODING_NOTICE_2026_12_08.md",
                            "SCIENTIFIC_GATE_DECISION_2026_12_08.md",
                            "finalize_authoritative_manifest_v438_20261208.py",
                        )
                    )
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
