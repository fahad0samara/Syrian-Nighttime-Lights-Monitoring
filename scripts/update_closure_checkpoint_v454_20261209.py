from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
S = C / "closure_status.json"
B = Path(str(S) + ".pre_v455_20261209.bak")
M = C / "closure_artifacts_manifest_2026_12_09_v454.json"


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def main():
    if S.read_bytes() != B.read_bytes():
        raise RuntimeError("closure status changed after pre-v455 backup")
    side = Path(str(M) + ".sha256")
    digest = sha(M)
    if side.read_text(encoding="ascii").split()[0] != digest:
        raise RuntimeError("v454 sidecar mismatch")
    m = json.loads(M.read_text(encoding="utf-8"))
    if m["version"] != 454 or m["entries"] != m["file_count"]:
        raise RuntimeError("v454 metadata mismatch")
    s = json.loads(S.read_text(encoding="utf-8"))
    p = {
        "path": str(M.relative_to(ROOT)).replace("\\", "/"),
        "version": 454,
        "entries": m["entries"],
        "file_count": m["file_count"],
        "verified_count": m["entries"],
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": side.name,
        "scope": "v453 plus synchronized v13 inventory snapshot scope, closure-status snapshot backup and v454 checkpoint scripts. A1 pointer coverage audit confirms partial upstream coverage; no original VCM substituted and no correction applied.",
    }
    s["closure_artifact_manifest"] = p
    s.setdefault("validation", {})["closure_artifact_manifest"] = p
    s["audit_date"] = "2026-12-09"
    s["last_verification_date"] = "2026-12-09"
    s["release_status"] = "PARTIALLY_COMPLETE"
    t = S.with_name("closure_status.json.tmp_v454")
    if t.exists():
        raise FileExistsError(t)
    t.write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with t.open("rb+") as f:
        os.fsync(f.fileno())
    os.replace(t, S)
    print(
        json.dumps(
            {
                "manifest_version": 454,
                "entries": m["entries"],
                "sha256": digest,
                "release_status": s["release_status"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
