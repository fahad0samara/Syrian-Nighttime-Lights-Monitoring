from __future__ import annotations
import datetime as dt, hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
PARENT = C / "closure_artifacts_manifest_2026_12_07_v417.json"
DEST = C / "closure_artifacts_manifest_2026_12_07_v418.json"
STATUS = C / "closure_status.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    C / "FINAL_CLOSURE_REPORT_2026_12_07.md",
    C / "scientific_release_gate_reconciliation_addendum_2026_12_07.md",
]
BACKUPS = [Path(str(p) + ".pre_v418_20261207.bak") for p in [*DOCS, STATUS]]

def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def rel(p: Path) -> str:
    return p.resolve().relative_to(ROOT.resolve()).as_posix()

def main() -> None:
    if Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0] != sha(PARENT):
        raise ValueError("v417 parent sidecar mismatch")
    if DEST.exists() or Path(str(DEST) + ".sha256").exists() or any(p.exists() for p in BACKUPS):
        raise FileExistsError("v418 output or immutable backup already exists")
    for src, backup in zip([*DOCS, STATUS], BACKUPS):
        with backup.open("xb") as f:
            f.write(src.read_bytes())

    pointer = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v418.json"
    for doc in DOCS:
        text = doc.read_text(encoding="utf-8")
        lines = []
        for line in text.splitlines():
            if "Current closure artifact manifest:" in line or "Current closure manifest:" in line:
                line = f"- Current closure artifact manifest: {pointer} (COUNT/COUNT entries verified; SHA-256 sidecar valid)."
            line = line.replace("Manifest v409 verified", "Manifest v418 verified")
            line = line.replace("Manifest v409", "Manifest v418")
            line = line.replace("manifest v409", "manifest v418")
            line = line.replace("MAE **0.16959**", "MAE **0.1695945**")
            line = line.replace("0.1?10 nW/cm^2/sr", "0.1–10 nW/cm^2/sr")
            line = line.replace("0.1?10", "0.1–10")
            if doc.name == "FINAL_CLOSURE_REPORT_2026_12_07.md" and "The metadata does not expose the 2.0.5-0 versus 2.0.5-1 suffix." in line:
                line += " NASA's PCR 25-001 explicitly distinguishes 2.0.5-0 (solar-zenith change) from 2.0.5-1 (solar-zenith change plus LWM fix); LAADS documents PGE_Name/PGEVersion as the published global provenance fields. See https://modaps.modaps.eosdis.nasa.gov/cgi-bin/PCR_detail.cgi?file=/VNP/VNP_PCR25-001.dat and https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VNP46A3/."
            lines.append(line)
        doc.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    excluded = {rel(p).casefold() for p in [*DOCS, STATUS]}
    index = {x["path"]: x for x in parent["files"] if x["path"].replace("\\", "/").casefold() not in excluded}
    for item in [Path(__file__), *DOCS, *BACKUPS]:
        q = rel(item)
        index[q] = {"path": q, "size_bytes": item.stat().st_size, "sha256": sha(item)}
    count = len(index)
    for doc in DOCS:
        doc.write_text(doc.read_text(encoding="utf-8").replace("COUNT/COUNT", f"{count}/{count}"), encoding="utf-8", newline="\n")
        q = rel(doc)
        index[q] = {"path": q, "size_bytes": doc.stat().st_size, "sha256": sha(doc)}
    entries = [index[k] for k in sorted(index)]
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 418,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v417 plus synchronized current manifest pointers and correction of stale artifact-version and rounded exact-Syria MAE references; NASA PCR 25-001 and LAADS provenance documentation cited in the final report; immutable pre-v418 backups. closure_status.json excluded to avoid self-reference.",
        "parent_manifest": {"path": PARENT.name, "sha256": sha(PARENT), "entries": parent["entries"]},
    }
    DEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    side = Path(str(DEST) + ".sha256")
    digest = sha(DEST)
    side.write_text(f"{digest}  {DEST.name}\n", encoding="ascii", newline="\n")
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    ptr = {
        "path": pointer, "version": 418, "entries": len(entries), "file_count": len(entries),
        "verified_count": len(entries), "bad_hashes": 0, "sha256": digest,
        "sha256_valid": True, "sidecar": side.name, "scope": manifest["note"],
    }
    status["closure_artifact_manifest"] = ptr
    status["validation"]["closure_artifact_manifest"] = dict(ptr)
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    bad = []
    for x in entries:
        f = ROOT / x["path"]
        if not f.is_file() or f.stat().st_size != x["size_bytes"] or sha(f) != x["sha256"]:
            bad.append(x["path"])
    if bad:
        raise RuntimeError(f"v418 verification failed: {bad[:20]}")
    if side.read_text(encoding="ascii").split()[0] != sha(DEST):
        raise RuntimeError("v418 sidecar mismatch")
    print(json.dumps({"version": 418, "entries": len(entries), "verified": len(entries)-len(bad), "bad_hashes": len(bad), "sha256": sha(DEST), "sidecar_valid": True}, indent=2))

if __name__ == "__main__":
    main()
