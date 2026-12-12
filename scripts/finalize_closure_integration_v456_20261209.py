from pathlib import Path
import json, hashlib, shutil, os, datetime, codecs, re

R = Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
C = R / "data/readiness/project_closure_2026_11"
PARENT = C / "closure_artifacts_manifest_2026_12_09_v455.json"
PARENT_SHA = "9590d62c83455eca4dc21d67947393b9094b2c06541e720a3d960a2ac44feb22"
DEST = C / "closure_artifacts_manifest_2026_12_09_v456.json"
SCRIPT_REL = "scripts/finalize_closure_integration_v456_20261209.py"
FILES = [
    "README.md",
    "data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_07.md",
    "data/readiness/project_closure_2026_11/closure_status.json",
    "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    "docs/PROJECT_STUDY_REGISTER_2026_12_09.md",
    "outputs/new_study_2026/README.md",
    "data/readiness/project_closure_2026_11/closure_integration_update_2026_12_09_v1.md",
    "tests/test_a1_mod_geolocation_cloudmask_gate_20261209.py",
]
BACKUPS = [x + ".pre_v456_20261209.bak" for x in FILES]
NEW_TEST = '''def test_authoritative_manifest_pointer_and_closure_status_are_consistent():
    closure = ROOT / "data/readiness/project_closure_2026_11"
    status = json.loads((closure / "closure_status.json").read_text(encoding="utf-8"))
    pointer = status["closure_artifact_manifest"]
    validation_pointer = status["validation"]["closure_artifact_manifest"]
    manifest_path = ROOT / pointer["path"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sidecar = Path(str(manifest_path) + ".sha256").read_text(encoding="ascii").split()[0]
    manifest_sha256 = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    assert pointer == validation_pointer
    assert pointer["version"] == manifest["version"]
    assert pointer["entries"] == pointer["verified_count"] == manifest["entries"]
    assert manifest["entries"] == manifest["file_count"] == len(manifest["files"])
    assert pointer["sha256"] == sidecar == manifest_sha256
    paths = [item["path"] for item in manifest["files"]]
    assert len(paths) == len(set(paths))
    assert "data/readiness/project_closure_2026_11/closure_status.json" not in paths
    assert "data/readiness/project_closure_2026_11/closure_integration_update_2026_12_09_v1.md" in paths
    assert "scripts/finalize_closure_integration_v456_20261209.py" in paths
    assert all((ROOT / item["path"]).is_file() for item in manifest["files"])
    assert status["release_status"] == "PARTIALLY_COMPLETE"
'''
def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()
def read_text(p):
    raw = p.read_bytes()
    return raw.startswith(codecs.BOM_UTF8), raw.decode("utf-8-sig")
def write_text(p, value, bom):
    p.write_bytes((codecs.BOM_UTF8 if bom else b"") + value.encode("utf-8"))

if DEST.exists() or Path(str(DEST) + ".sha256").exists():
    raise FileExistsError(DEST)
if sha(PARENT) != PARENT_SHA or Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0] != PARENT_SHA:
    raise RuntimeError("v455 parent hash/sidecar mismatch")
if any((R / x).exists() for x in BACKUPS):
    raise FileExistsError("a pre-v456 backup already exists")
for rel in FILES:
    if not (R / rel).is_file():
        raise FileNotFoundError(R / rel)

# Preserve the exact v455-era state before the next documentation/test correction.
for rel, backup in zip(FILES, BACKUPS):
    shutil.copy2(R / rel, R / backup)

# Make the manifest test follow the authoritative pointer rather than a stale version literal.
test_path = R / "tests/test_a1_mod_geolocation_cloudmask_gate_20261209.py"
bom, test_text = read_text(test_path)
start = test_text.index("def test_authoritative_manifest_v455_and_closure_status_are_consistent():")
test_text = test_text[:start] + NEW_TEST
write_text(test_path, test_text, bom)

# The study README distinguishes the 157 files in the original seven groups from the 13 public MVCM comparison granules.
readme_path = R / "outputs/new_study_2026/README.md"
bom, readme = read_text(readme_path)
if "Those 17 manifest entries remain explicitly LICENSE_REQUIRED" not in readme:
    raise RuntimeError("LICENSE_REQUIRED clarification missing")
if "170 HDF5/NetCDF files" not in readme:
    raise RuntimeError("170-file total missing")
write_text(readme_path, readme, bom)

# Record the focused regression result; this does not replace the separately recorded full-suite checkpoint.
note = C / "closure_integration_update_2026_12_09_v1.md"
bom, text = read_text(note)
text += "\n\n## Focused regression after closure integration\n\nThe targeted A1/L1B, public CLDMSK, geolocation, platform-bias, project-inventory and closure-documentation regression set completed with **46 passed, 0 failed, 1 third-party deprecation warning**. The manifest-pointer regression now follows the authoritative status pointer rather than hard-coding an obsolete historical manifest version. The original VCM status is documented as LICENSE_REQUIRED for the 17 entries in the earlier acquisition manifest; the separate pointer audit still identifies 39 unique referenced files, including 22 outside that manifest.\n"
write_text(note, text, bom)

for rel, heading in [
    ("data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_07.md", "## 9 December 2026 — regression-test correction"),
    ("docs/PROJECT_STUDY_REGISTER_2026_12_09.md", "## 9 December 2026 — regression-test correction"),
]:
    p = R / rel
    bom, text = read_text(p)
    text += f"\n\n{heading}\n\nThe focused regression set passed **46 tests with 0 failures and 1 third-party deprecation warning**. A stale test assertion that pinned the closure pointer to historical manifest v452 was replaced with a pointer-driven check. The October 2026 study README now explicitly distinguishes the 157 files in the seven original acquisition groups from the 170-file total including 13 public MVCM comparison granules, and records the 17 earlier-manifest VCM entries as LICENSE_REQUIRED while retaining the 39-file original pointer inventory limitation.\n"
    write_text(p, text, bom)

# Advance active human-readable manifest pointers.
for rel in ["README.md", "docs/release_candidate_2026_11/PROJECT_ROADMAP.md", "docs/release_candidate_2026_11/REPRODUCIBILITY.md"]:
    p = R / rel
    bom, text = read_text(p)
    pattern = r"closure_artifacts_manifest_2026_12_09_v455\.json \(5219/5219 entries verified; SHA-256 sidecar valid; pointer audit recorded in closure_status\.json\)\."
    updated, count = re.subn(pattern, "closure_artifacts_manifest_2026_12_09_v456.json (5229/5229 entries verified; SHA-256 sidecar valid; pointer audit recorded in closure_status.json).", text)
    if count != 1:
        raise RuntimeError(f"expected one v455 pointer in {rel}, found {count}")
    write_text(p, updated, bom)

# Build v456 as a child of v455, refresh every inherited file hash, and include exact pre-update snapshots.
parent = json.loads(PARENT.read_text(encoding="utf-8"))
entries = {x["path"]: dict(x) for x in parent["files"]}
for rel, item in entries.items():
    p = R / rel
    if not p.is_file():
        raise FileNotFoundError(p)
    item.update(size_bytes=p.stat().st_size, sha256=sha(p))
added = BACKUPS + [SCRIPT_REL]
for rel in added:
    p = R / rel
    if not p.is_file():
        raise FileNotFoundError(p)
    if rel in entries:
        raise RuntimeError("duplicate manifest path: " + rel)
    entries[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
ordered = [entries[k] for k in sorted(entries)]
if len(ordered) != 5229:
    raise RuntimeError(f"unexpected v456 entry count: {len(ordered)}")
payload = {
    "manifest_type": parent["manifest_type"],
    "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "version": 456,
    "entries": len(ordered),
    "file_count": len(ordered),
    "files": ordered,
    "note": "v455 plus pointer-driven manifest regression correction, explicit 157/170 acquisition accounting and LICENSE_REQUIRED VCM documentation, 46-pass focused regression record, and pre-v456 snapshots. No raw or production data changed; no correction applied; release remains PARTIALLY_COMPLETE.",
    "parent_manifest": {"path": PARENT.name, "sha256": PARENT_SHA, "entries": parent["entries"]},
}
DEST.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
manifest_sha = sha(DEST)
Path(str(DEST) + ".sha256").write_text(f"{manifest_sha}  {DEST.name}\n", encoding="ascii")

status_path = C / "closure_status.json"
status = json.loads(status_path.read_text(encoding="utf-8-sig"))
pointer = {
    "path": str(DEST.relative_to(R)).replace("\\", "/"),
    "version": 456,
    "entries": len(ordered),
    "file_count": len(ordered),
    "verified_count": len(ordered),
    "bad_hashes": 0,
    "sha256": manifest_sha,
    "sha256_valid": True,
    "sidecar": DEST.name + ".sha256",
    "scope": "v455 plus pointer-driven regression correction, VCM LICENSE_REQUIRED clarification, 157/170 acquisition accounting and focused 46-pass regression record; raw and production data unchanged; no correction applied.",
}
status["closure_artifact_manifest"] = pointer
status.setdefault("validation", {})["closure_artifact_manifest"] = pointer
status["release_status"] = "PARTIALLY_COMPLETE"
tmp = status_path.with_name("closure_status.json.tmp_v456")
if tmp.exists():
    raise FileExistsError(tmp)
tmp.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
with tmp.open("rb+") as f:
    os.fsync(f.fileno())
os.replace(tmp, status_path)

# Verify every artifact and every active pointer.
missing, bad = [], []
for item in ordered:
    p = R / item["path"]
    if not p.is_file():
        missing.append(item["path"])
    elif p.stat().st_size != item["size_bytes"] or sha(p) != item["sha256"]:
        bad.append(item["path"])
if Path(str(DEST) + ".sha256").read_text(encoding="ascii").split()[0] != sha(DEST):
    raise RuntimeError("v456 sidecar mismatch")
for rel in ["README.md", "docs/release_candidate_2026_11/PROJECT_ROADMAP.md", "docs/release_candidate_2026_11/REPRODUCIBILITY.md"]:
    _, text = read_text(R / rel)
    if "v456.json (5229/5229" not in text or "v455.json (5219/5219" in text:
        raise RuntimeError("active pointer mismatch: " + rel)
status2 = json.loads(status_path.read_text(encoding="utf-8-sig"))
if status2["closure_artifact_manifest"]["sha256"] != manifest_sha or status2["closure_artifact_manifest"]["entries"] != 5229:
    raise RuntimeError("closure_status pointer mismatch")
if missing or bad:
    raise RuntimeError(f"v456 verification failed: missing={len(missing)}, bad={len(bad)}")
print(json.dumps({
    "status": "PASS",
    "manifest": "v456",
    "entries": len(ordered),
    "verified": len(ordered),
    "missing": len(missing),
    "bad_hashes": len(bad),
    "manifest_sha256": manifest_sha,
    "sidecar_valid": True,
    "parent": "v455",
    "backup_snapshots": len(BACKUPS),
    "release_status": status2["release_status"],
}, ensure_ascii=False, indent=2))
