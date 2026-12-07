from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = BASE / "closure_artifacts_manifest_2026_12_07_v395.json"
PARENT_HASH = "5783b6de03bbe92ca8823a1422d50bc4f480ea6757b4b427fb6da971df1b9ccd"
DEST = BASE / "closure_artifacts_manifest_2026_12_07_v396.json"
REPORT = BASE / "FINAL_CLOSURE_REPORT_2026_12_07.md"
STATUS = BASE / "closure_status.json"
DOCS = [ROOT / "README.md", ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md"]
SCRIPT = Path(__file__).resolve()


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    if sha(PARENT) != PARENT_HASH:
        raise ValueError("v395 parent hash mismatch")
    if (
        Path(str(PARENT) + ".sha256").read_text(encoding="ascii").split()[0]
        != PARENT_HASH
    ):
        raise ValueError("v395 sidecar mismatch")
    if any(p.exists() for p in [DEST, Path(str(DEST) + ".sha256"), REPORT]):
        raise FileExistsError("v396 output already exists")
    stamp = "20261207_v396"
    backups = [
        ROOT / f"README.md.pre_{stamp}.bak",
        ROOT / f"docs/release_candidate_2026_11/PROJECT_ROADMAP.md.pre_{stamp}.bak",
        BASE / f"closure_status.json.pre_{stamp}.bak",
    ]
    sources = [*DOCS, STATUS]
    if any(p.exists() for p in backups):
        raise FileExistsError("backup already exists")
    for src, bak in zip(sources, backups):
        bak.write_bytes(src.read_bytes())
    report = """# Final Closure Report — Syrian Nighttime Lights Monitoring

**Audit checkpoint:** 7 December 2026  
**Release status:** `PARTIALLY_COMPLETE`  
**Scope:** closure of the existing release candidate; no new feature development.

## Executive disposition

The project has passed the recorded software, artifact-integrity, and reproducibility checks within the audited scope. It is suitable for a technically controlled, explicitly qualified release candidate. It is **not scientifically complete**: cross-platform calibration provenance, snow residual validation, and systematic dust attribution remain unresolved. No correction factor, snow mask, or dust correction has been applied to production data.

## Verified technical state

- Latest recorded full repository test run before this report: **942 passed, 0 failed, 0 errors, 16 warnings** in 143.64 seconds; Ruff and Ruff format checks passed. This report is documentation-only; the full suite is not claimed to have been rerun after it.
- Latest focused closure-sync suite: **13 passed, 0 failed, 0 errors**.
- Active parent artifact manifest: v395, **4,708/4,708** entries SHA-256 verified, zero bad hashes; its sidecar and closure-status pointers were verified before this report.
- Production/raw scientific outputs were not modified by the closure checkpoint; no scientific correction was applied.

## Scientific findings and release decisions

### Cross-platform comparison

The 29-month matched comparison contains **66.79 million valid paired pixels**. NOAA-20 minus Suomi-NPP mean difference is **−0.1368 nW/cm²/sr**, MAE **0.2424 nW/cm²/sr**, and Pearson correlation **0.8946**. This establishes a measured difference, not its cause or a validated harmonization function. Do not apply a multiplicative or additive correction from these summary statistics.

### Calibration/LUT provenance

All 58 local Suomi-NPP VNP46A3 monthly granules expose PGE556 version `2.0.5`; metadata does not distinguish `2.0.5-0` from `2.0.5-1`. The exact corrected land-water-mask build therefore remains unconfirmed. PGE version and production date alone are insufficient evidence of LUT/build identity.

### Snow

The daily event residual analysis shows that unadjusted snow-minus-clear contrasts change after stratification by baseline brightness; A2 and governorate patterns are not consistent. Other snow products are exploratory or multisensor consistency checks, not independent ground truth. Decision: `DO_NOT_APPLY_SNOW_CORRECTION`. Keep the independent snow-residual validation gate open.

### Dust/aerosol

The MCD19A2 screen covers 116 sampled 8-day periods and 232 granules; strict clear-land best-quality dust-model labels are sparse and concentrated in the 7 April 2025 event. One event-specific MERRA-2 daily subset (three variables, 59 Syria grid-cell centres) and nearby AERONET context support a candidate regional dust episode, but do not establish nighttime VIIRS radiance causality or explain the platform bias. Monthly MERRA-2 and CAMS EAC4 series remain unacquired. Decision: no dust correction; systematic dust-residual validation remains open.

### Other resolved semantics and bounded coverage

- Land/Water class 5 is Coastal and remains separate from land and water.
- QA and Num remain separate product fields.
- Raw audit coverage and standardized national table coverage are not interchangeable. The national indicator tables cover 17 months; national quality and Land/Water tables cover 12 months. Do not describe these tables as complete 29-month series.
- VIIRS radiance is a proxy and does not by itself prove GDP, electricity consumption, population return, reconstruction, or damage.

## Release gates

| Gate | Disposition | Release treatment |
|---|---|---|
| Software tests, lint, formatting | Passed at recorded checkpoint | Accept within recorded scope |
| Artifact hashes and manifest v395 | Passed before this report | Superseded by v396 manifest after publication |
| Platform bias attribution/calibration | Open | Report measured difference; no correction |
| PGE556 exact build suffix/LUT | Unconfirmed | Explicit provenance caveat |
| Snow residual validation | Open | No snow mask/correction |
| Dust residual validation | Open | No dust correction |
| Monthly national table completeness | Limited | Publish month coverage beside each table |
| PIP threshold selection | Decision required | Document chosen threshold and sensitivity rationale before substantive claims |

## Storage and acquisition constraint

At the last measured checkpoint, free space on the system drive was approximately **1.32 GB**, below the project's 1.5 GB acquisition safety floor. Do not initiate bulk downloads until storage is restored and rechecked. This report does not delete backups or historical evidence.

## Final release recommendation

Retain the formal state `PARTIALLY_COMPLETE`. Permit only a qualified technical/research release that carries the limitations above, preserves the no-correction decisions, and does not imply ministry approval or scientific validation that has not been obtained. The unresolved scientific gates are accepted limitations for this bounded closure checkpoint, not evidence that the underlying questions have been solved. Reopen them only when genuinely new, independent evidence or authoritative LUT provenance becomes available.

## Authoritative evidence locations

- `data/readiness/project_closure_2026_11/viirs_daily_snow_event_pixel_residual_2024_2025_20261206_v4/`
- `data/readiness/project_closure_2026_11/pge556_build_suffix_local_evidence_2026_12_07/`
- `data/readiness/project_closure_2026_11/merra2_20250407_syria_dust_event_subset_20261207/`
- `data/readiness/project_closure_2026_11/noaa20_snpp_spatial_dust_snow_residual_2026_12_06_adm1_complete/`

**Report control:** documentation and release-disposition artifact only. It does not alter scientific input/output rasters or apply a correction.
"""
    REPORT.write_text(report, encoding="utf-8")
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    status["final_closure_report_2026_12_07"] = {
        "path": str(REPORT.relative_to(ROOT)).replace("\\", "/"),
        "status": "PUBLISHED_DOCUMENTATION_ONLY",
        "release_status": "PARTIALLY_COMPLETE",
        "full_suite_rerun_after_report": False,
        "latest_full_suite_before_report": {
            "passed": 942,
            "failed": 0,
            "errors": 0,
            "warnings": 16,
            "duration_seconds": 143.64,
        },
        "latest_focused_closure_sync_suite": {"passed": 13, "failed": 0, "errors": 0},
        "decisions": {
            "platform_correction": "NOT_APPLIED",
            "snow_correction": "NOT_APPLIED",
            "dust_correction": "NOT_APPLIED",
            "pge556_build_suffix": "UNRESOLVED",
            "systematic_snow_validation": "OPEN",
            "systematic_dust_validation": "OPEN",
        },
        "production_data_modified": False,
        "created_from_authoritative_checkpoint": "2026-12-07",
    }
    status["release_status"] = "PARTIALLY_COMPLETE"
    for doc in DOCS:
        content = doc.read_text(encoding="utf-8")
        marker = "## Authoritative closure status"
        if marker not in content:
            raise ValueError(f"missing status section in {doc}")
        before, tail = content.split(marker, 1)
        section, after = tail.split("\n---", 1)
        section = section.replace(
            "closure_artifacts_manifest_2026_12_07_v395.json - 4708/4708 entries verified",
            "closure_artifacts_manifest_2026_12_07_v396.json - 4713/4713 entries verified",
        )
        if "FINAL_CLOSURE_REPORT_2026_12_07.md" not in section:
            section += "\n\n- Final closure report: `data/readiness/project_closure_2026_11/FINAL_CLOSURE_REPORT_2026_12_07.md` (documentation-only disposition; status remains PARTIALLY_COMPLETE)."
        doc.write_text(before + marker + section + "\n---" + after, encoding="utf-8")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    files = {x["path"]: x for x in parent["files"]}
    additions = [
        str(REPORT.relative_to(ROOT)).replace("\\", "/"),
        str(SCRIPT.relative_to(ROOT)).replace("\\", "/"),
        *[str(p.relative_to(ROOT)).replace("\\", "/") for p in backups],
    ]
    for rel in [
        "README.md",
        "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
        *additions,
    ]:
        p = ROOT / rel
        files[rel] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    entries = [files[k] for k in sorted(files)]
    if len(entries) != 4713:
        raise ValueError(f"expected 4713 entries, got {len(entries)}")
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 396,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": "v395 plus final closure report, v396 builder, pre-change backups, and synchronized current documentation pointers.",
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": PARENT_HASH,
            "entries": parent["entries"],
        },
    }
    DEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    mh = sha(DEST)
    side = Path(str(DEST) + ".sha256")
    side.write_text(f"{mh}  {DEST.name}\n", encoding="ascii")
    pointer = {
        "path": str(DEST.relative_to(ROOT)).replace("\\", "/"),
        "version": 396,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": mh,
        "sha256_valid": True,
        "sidecar": side.name,
        "scope": "v395 plus final closure report, builder, backups, and synchronized current documentation pointers.",
    }
    status["closure_artifact_manifest"] = pointer
    status["validation"]["closure_artifact_manifest"] = dict(pointer)
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    # Verify every manifest entry after publication.
    bad = []
    for item in entries:
        p = ROOT / item["path"]
        if (
            not p.is_file()
            or p.stat().st_size != item["size_bytes"]
            or sha(p) != item["sha256"]
        ):
            bad.append(item["path"])
    if bad:
        raise RuntimeError(f"manifest entry verification failed: {bad[:5]}")
    if sha(DEST) != side.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("sidecar verification failed")
    print(
        json.dumps(
            {
                "report": str(REPORT),
                "status": status["release_status"],
                "manifest": DEST.name,
                "entries": len(entries),
                "manifest_sha256": mh,
                "bad_hashes": len(bad),
                "sidecar_valid": True,
                "backups": [str(p) for p in backups],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
