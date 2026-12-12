from pathlib import Path
import json, hashlib, shutil, os, datetime, codecs

R = Path("C:/Users/fahad/OneDrive/Desktop/Syrian Nighttime Lights Monitoring")
C = R / "data/readiness/project_closure_2026_11"
REPORT = C / "FINAL_CLOSURE_REPORT_2026_12_07.md"
REGISTER = R / "docs/PROJECT_STUDY_REGISTER_2026_12_09.md"
STATUS = C / "closure_status.json"
PARENT = C / "closure_artifacts_manifest_2026_12_09_v454.json"
PARENT_SHA = "893c2af5664309eb1c0bd4af0d869338e560374ba4afa2c00c5ca97ab0e4fe22"
NEW = C / "closure_integration_update_2026_12_09_v1.md"
SCRIPT = R / "scripts/finalize_closure_integration_v455_20261209.py"
BACKUPS = [
    C / "FINAL_CLOSURE_REPORT_2026_12_07.md.pre_v455_20261209.bak",
    R / "docs/PROJECT_STUDY_REGISTER_2026_12_09.md.pre_v455_20261209.bak",
    C / "closure_status.json.pre_v455_checkpoint_20261209.bak",
]
DEST = C / "closure_artifacts_manifest_2026_12_09_v455.json"

def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()

def read_utf8(p):
    raw = p.read_bytes()
    return raw.startswith(codecs.BOM_UTF8), raw.decode("utf-8-sig")

def write_utf8(p, value, bom):
    p.write_bytes((codecs.BOM_UTF8 if bom else b"") + value.encode("utf-8"))

if DEST.exists() or Path(str(DEST) + ".sha256").exists():
    raise FileExistsError(DEST)
if sha(PARENT) != PARENT_SHA or Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0] != PARENT_SHA:
    raise RuntimeError("v454 parent hash/sidecar mismatch")
for p in [NEW, *BACKUPS]:
    if p.exists():
        raise FileExistsError(p)

for src, backup in zip([REPORT, REGISTER, STATUS], BACKUPS):
    shutil.copy2(src, backup)

update = """# Closure integration update — 9 December 2026

**Release status remains PARTIALLY_COMPLETE.** This update synchronizes the 9 December scientific-gate disposition and the October 2026 upstream A1/L1B diagnostic with the main closure report and study register. It does not replace earlier dated findings.

## Scientific-gate disposition

- **Snow:** association only; causal effect not established. Do not mask snow pixels or adjust radiance.
- **Dust:** not independently validated against Syrian nighttime ground truth; causal effect not established. MCD19A2 and MERRA-2 remain exploratory context only.
- **LUT provenance:** sampled daily NOAA-20 SDR InputPointer provenance is partly established; the exact monthly PGE556 sub-build and monthly LWM build remain unverified.
- **Platform bias:** exact-Syria NOAA-20 minus Suomi-NPP bias is quantified (strict QA0/common-LWM mean **-0.07529 nW/cm²/sr**), but causal attribution is not established. No additive or multiplicative correction is authorized.

Authoritative disposition: data/readiness/project_closure_2026_11/scientific_gate_final_disposition_2026_12_09/SCIENTIFIC_GATE_FINAL_DISPOSITION_2026_12_09.md.

## October 2026 A1/L1B source-grid result (V7)

The corrected HDF-EOS interpretation treats latitude/longitude coordinates as upper/left cell edges; cell centres are offset half a cell south/east. The 17–20 October V7 diagnostic covers 16 A1 granules, 31 A1-to-swath uses, 17/17 selected geolocation swaths and 2,603,262 unique Syria A1 cells. For L1B QA0 nearest-pixel matches, MAE is 0.001973 nW/(cm² sr), RMSE 0.252809 and Pearson r 0.999749; 99.484% are within 0.0001 and 99.983% within 1.0 nW/(cm² sr). The p99.9 absolute error is 0.411 and the maximum is 303.745. The long tail remains material. This is within-platform source-radiance lineage evidence for four days, not cross-platform calibration validation and not proof of the complete L2G selection algorithm.

Reproduction: python scripts/analyze_a1_l1b_to_a1_grid_collocation_oct17_20_v7.py. Evidence: outputs/new_study_2026/A1_L1B_PIXEL_LEVEL_SOURCE_COLLOCATION_OCT17_20_V7.md and .json.

## Independent public CLDMSK case-control screen

The 17–20 October sample contains 452 residual-tail cases and 452 matched controls from 13 verified public MVCM granules. Aggregate clear classification was 406/452 cases versus 384/452 controls (matched OR 1.76, p=0.0183); cloud adjacency was 95/452 versus 130/452 (OR 0.62, p=0.0049). Effects weaken or become inconsistent by platform/day and are not significant in the 309-pair same-surface-only sensitivity. Selected-versus-nearest-centre comparisons within cases were not significant. The public MVCM product is not the A1-declared VNP35_L2/VJ135_L2 input mask; original VCM pointer coverage remains incomplete (39 unique referenced files versus 17 in the earlier acquisition manifest). Therefore this does not establish cloud-screening causality or the L2G source-pixel selection rule.

Evidence: outputs/new_study_2026/A1_PUBLIC_CLDMSK_CASE_CONTROL_INTERPRETATION_OCT17_20_V1.md. No substitute is treated as equivalent to the original VCM inputs.

## Current technical checkpoint

The existing closure_status.json records the 9 December full suite as **963 passed, 0 failed, 0 errors, 16 warnings** (114.54 seconds). This is a recorded completed run; this documentation synchronization did not rerun the historical suite. The authoritative closure manifest is advanced from v454 to v455 in the same project update, with all listed hashes rechecked. The project remains a qualified research/release candidate, not an operationally certified service or ministry-approved product.

## Data and change control

No raw HDF5/NetCDF inputs, production radiance arrays, monthly output tables, masks, or accepted scientific values were changed. No downloads, reprocessing, or correction factors were applied. Existing source-control changes were preserved; no commit, push, cleanup, or deletion was performed as part of this synchronization.
"""
NEW.write_text(update, encoding="utf-8")

append_report = """

## 9 December 2026 — current closure synchronization

The current scientific decisions, October 2026 V7 source-grid result, independent public CLDMSK comparison, and project study register are consolidated in data/readiness/project_closure_2026_11/closure_integration_update_2026_12_09_v1.md. The four scientific gates are explicitly disposed as: snow association only (causality unproven); dust not independently validated (causality unproven); sampled daily SDR LUT provenance partly established but monthly PGE556/LWM build unverified; and exact-Syria platform bias quantified but causally unexplained. No correction is authorized.

The V7 A1/L1B result uses the corrected HDF-EOS upper/left cell-edge registration and supports within-platform source-radiance lineage for 17–20 October only. Its extreme-error tail remains visible. The separate public MVCM case-control comparison is not the original A1-declared VCM mask and does not establish cloud-screening causality. Full details, limitations, and reproduction references are in the integration update and docs/PROJECT_STUDY_REGISTER_2026_12_09.md.

**Current 9 December technical checkpoint:** the recorded full test suite is 963 passed, 0 failed, 0 errors, 16 warnings. The current closure artifact manifest is v455 (5,219 entries; SHA-256 sidecar verified). Earlier manifest and test counts elsewhere in this historical report remain dated checkpoints, not current pointers. Release status remains PARTIALLY_COMPLETE.

No raw inputs, production radiance values, masks, or accepted outputs were changed; no new data were downloaded and no correction factor was applied.
"""
bom, text = read_utf8(REPORT)
write_utf8(REPORT, text + append_report, bom)

append_register = """

## 7. Closure synchronization — 9 December 2026

The authoritative scientific-gate decisions and final closure linkage are consolidated in data/readiness/project_closure_2026_11/closure_integration_update_2026_12_09_v1.md and data/readiness/project_closure_2026_11/scientific_gate_final_disposition_2026_12_09/SCIENTIFIC_GATE_FINAL_DISPOSITION_2026_12_09.md. Snow remains association-only; dust is not independently validated; sampled NOAA-20 daily SDR LUT provenance is partial while monthly PGE556/LWM build lineage is unverified; and the exact-Syria platform bias is quantified but not causally attributed. No radiance correction is supported.

The October 17–20 A1/L1B V7 diagnostic is registered above as within-platform source-radiance lineage evidence using HDF-EOS upper/left cell-edge registration. Its 2,603,262 unique Syria cells, 99.484% near-exact share (absolute error <=0.0001 nW/(cm² sr)), and 303.745 maximum-error tail are specific to this four-day sample. The independent public MVCM case-control analysis is a distinct product from the original A1 VCM inputs and does not establish source-pixel selection causality. See outputs/new_study_2026/A1_PUBLIC_CLDMSK_CASE_CONTROL_INTERPRETATION_OCT17_20_V1.md.

The current recorded technical checkpoint is 963 passed tests, 0 failed, 0 errors and 16 warnings; authoritative artifact manifest v455 contains 5,219 verified entries. Project status remains PARTIALLY_COMPLETE; this does not imply operational certification or ministry approval.
"""
bom, text = read_utf8(REGISTER)
write_utf8(REGISTER, text + append_register, bom)

old = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_09_v454.json (5214/5214 entries verified; SHA-256 sidecar valid; pointer audit recorded in closure_status.json)."
new = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_09_v455.json (5219/5219 entries verified; SHA-256 sidecar valid; pointer audit recorded in closure_status.json)."
for rel in ["README.md", "docs/release_candidate_2026_11/PROJECT_ROADMAP.md", "docs/release_candidate_2026_11/REPRODUCIBILITY.md"]:
    p = R / rel
    bom, text = read_utf8(p)
    if text.count(old) != 1:
        raise RuntimeError(f"expected exactly one active v454 pointer in {rel}; got {text.count(old)}")
    write_utf8(p, text.replace(old, new), bom)

parent = json.loads(PARENT.read_text(encoding="utf-8"))
entries = {x["path"]: dict(x) for x in parent["files"]}
added = [
    "data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_07.md.pre_v455_20261209.bak",
    "docs/PROJECT_STUDY_REGISTER_2026_12_09.md.pre_v455_20261209.bak",
    "data/readiness/project_closure_2026_11/closure_status.json.pre_v455_checkpoint_20261209.bak",
    "data/readiness/project_closure_2026_11/closure_integration_update_2026_12_09_v1.md",
    "scripts/finalize_closure_integration_v455_20261209.py",
]
changed = 0
for rel, item in entries.items():
    p = R / rel
    if not p.is_file():
        raise FileNotFoundError(p)
    digest = sha(p)
    size = p.stat().st_size
    if digest != item["sha256"] or size != item["size_bytes"]:
        item.update(sha256=digest, size_bytes=size)
        changed += 1
for rel in added:
    if rel in entries:
        raise RuntimeError("already in v454: " + rel)
    p = R / rel
    if not p.is_file():
        raise FileNotFoundError(p)
    entries[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
ordered = [entries[k] for k in sorted(entries)]
if len(ordered) != 5219:
    raise RuntimeError(f"unexpected v455 count {len(ordered)}")
payload = {
    "manifest_type": parent["manifest_type"],
    "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "version": 455,
    "entries": len(ordered),
    "file_count": len(ordered),
    "files": ordered,
    "note": "v454 plus 9 December scientific-gate/A1-L1B/CLDMSK closure integration update and pre-update report, study-register and closure-status snapshots. Release remains PARTIALLY_COMPLETE; no raw or production data changed; no correction applied.",
    "parent_manifest": {"path": PARENT.name, "sha256": PARENT_SHA, "entries": parent["entries"]},
}
DEST.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
manifest_sha = sha(DEST)
Path(str(DEST) + ".sha256").write_text(f"{manifest_sha}  {DEST.name}\n", encoding="ascii")

status = json.loads(STATUS.read_text(encoding="utf-8-sig"))
pointer = {
    "path": str(DEST.relative_to(R)).replace("\\", "/"),
    "version": 455,
    "entries": len(ordered),
    "file_count": len(ordered),
    "verified_count": len(ordered),
    "bad_hashes": 0,
    "sha256": manifest_sha,
    "sha256_valid": True,
    "sidecar": DEST.name + ".sha256",
    "scope": "v454 plus 9 December scientific-gate and October A1/L1B/CLDMSK closure integration; raw and production data unchanged; no correction applied.",
}
status["closure_artifact_manifest"] = pointer
status.setdefault("validation", {})["closure_artifact_manifest"] = pointer
status["audit_date"] = "2026-12-09"
status["last_verification_date"] = "2026-12-09"
status["release_status"] = "PARTIALLY_COMPLETE"
tmp = STATUS.with_name("closure_status.json.tmp_v455")
if tmp.exists():
    raise FileExistsError(tmp)
tmp.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
with tmp.open("rb+") as f:
    os.fsync(f.fileno())
os.replace(tmp, STATUS)

check = json.loads(DEST.read_text(encoding="utf-8"))
missing, bad = [], []
for item in check["files"]:
    p = R / item["path"]
    if not p.is_file():
        missing.append(item["path"])
    elif p.stat().st_size != item["size_bytes"] or sha(p) != item["sha256"]:
        bad.append(item["path"])
if Path(str(DEST) + ".sha256").read_text(encoding="ascii").split()[0] != sha(DEST):
    raise RuntimeError("v455 sidecar failed")
for rel in ["README.md", "docs/release_candidate_2026_11/PROJECT_ROADMAP.md", "docs/release_candidate_2026_11/REPRODUCIBILITY.md"]:
    _, text = read_utf8(R / rel)
    if new not in text or "v454.json (5214/5214" in text:
        raise RuntimeError("active pointer mismatch " + rel)
status2 = json.loads(STATUS.read_text(encoding="utf-8-sig"))
if status2["closure_artifact_manifest"]["sha256"] != manifest_sha or status2["closure_artifact_manifest"]["entries"] != 5219:
    raise RuntimeError("closure_status pointer mismatch")
if missing or bad:
    raise RuntimeError(f"manifest verification failure missing={len(missing)} bad={len(bad)}")
print(json.dumps({
    "status": "PASS",
    "manifest": "v455",
    "entries": len(ordered),
    "verified": len(ordered),
    "missing": len(missing),
    "bad_hashes": len(bad),
    "changed_inherited_entries": changed,
    "added_entries": added,
    "manifest_sha256": manifest_sha,
    "sidecar_valid": True,
    "active_doc_pointers": "3/3",
    "closure_status_pointer": "PASS",
    "release_status": status2["release_status"],
    "full_pytest": status2.get("validation", {}).get("full_pytest"),
}, ensure_ascii=False, indent=2))
