from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
PARENT = CLOSURE / "closure_artifacts_manifest_2026_12_07_v427.json"
DEST = CLOSURE / "closure_artifacts_manifest_2026_12_07_v428.json"
STATUS = CLOSURE / "closure_status.json"
STAGE = ROOT / "data/staging/platform_triple_sample_2025_02"
STAGE_MANIFEST = STAGE / "staging_manifest.json"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    CLOSURE / "FINAL_CLOSURE_REPORT_2026_12_07.md",
]
BACKUPS = [Path(str(p) + ".pre_v428_20261207.bak") for p in [*DOCS, STATUS]]
POINTER = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v428.json"

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def relative(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()

def main() -> None:
    parent_sidecar = Path(str(PARENT) + ".sha256")
    if sha(PARENT) != parent_sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v427 parent manifest sidecar mismatch")
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError("v428 manifest already exists")
    if any(p.exists() for p in BACKUPS):
        raise FileExistsError("A pre-v428 backup already exists")
    if not STAGE.is_dir():
        raise FileNotFoundError(STAGE)

    package = json.loads((STAGE / "three_platform_daily_a2_summary.json").read_text(encoding="utf-8"))
    validation = json.loads((STAGE / "validation.json").read_text(encoding="utf-8"))
    if package.get("status") != "PASS_DESCRIPTIVE_THREE_PLATFORM_DAILY_A2_SAMPLE":
        raise RuntimeError("Daily A2 sample status is not PASS")
    if validation.get("status") != "PASS" or validation.get("input_files") != 12:
        raise RuntimeError("Daily A2 source validation is not PASS")
    if package["scope_counts"]["tile_days"] != 4:
        raise RuntimeError("Expected four tile-day sample units")
    if package["integrity"]["files"] != 12 or not package["integrity"]["all_hdf5_opened"]:
        raise RuntimeError("Daily A2 source integrity gate failed")

    stage_manifest = json.loads(STAGE_MANIFEST.read_text(encoding="utf-8"))
    for item in stage_manifest["files"]:
        path = STAGE / item["file"]
        if not path.is_file() or path.stat().st_size != item["size_bytes"] or sha(path) != item["sha256"]:
            raise RuntimeError(f"Staging package hash mismatch: {item['file']}")

    # Synchronize package-level status and hashes before adding it to the authoritative manifest.
    readme = STAGE / "README.md"
    readme_text = readme.read_text(encoding="utf-8")
    readme_text = readme_text.replace(
        "It has not yet been incorporated into the project closure manifest or final closure report.",
        "This evidence is incorporated into authoritative closure artifact manifest v428; the release remains PARTIALLY_COMPLETE."
    )
    readme.write_text(readme_text, encoding="utf-8", newline="\n")
    stage_manifest["status"] = "INCLUDED_IN_AUTHORITATIVE_CLOSURE_MANIFEST_V428"
    for item in stage_manifest["files"]:
        path = STAGE / item["file"]
        if path.name == "README.md":
            item["size_bytes"] = path.stat().st_size
            item["sha256"] = sha(path)
    STAGE_MANIFEST.write_text(json.dumps(stage_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    validation["root_manifest_modified"] = True
    validation["root_manifest_version"] = 428
    (STAGE / "validation.json").write_text(json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    # Refresh the package hash for validation.json after recording its closure-manifest inclusion.
    for item in stage_manifest["files"]:
        if item["file"] == "validation.json":
            p = STAGE / item["file"]
            item["size_bytes"] = p.stat().st_size
            item["sha256"] = sha(p)
    STAGE_MANIFEST.write_text(json.dumps(stage_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # Recheck the complete package inventory after the package-level status refresh.
    for item in stage_manifest["files"]:
        path = STAGE / item["file"]
        if not path.is_file() or path.stat().st_size != item["size_bytes"] or sha(path) != item["sha256"]:
            raise RuntimeError(f"Final staging package hash mismatch: {item['file']}")

    # Immutable pre-change snapshots.
    for source, backup in zip([*DOCS, STATUS], BACKUPS):
        with backup.open("xb") as handle:
            handle.write(source.read_bytes())

    pilot_bullet = (
        "- **Daily A2 three-platform pilot (7â€“8 Feb 2025):** 12/12 HDF5 granules verified "
        "(8 NOAA-20/NOAA-21 downloads plus 4 local Suomi-NPP files); 756,627 strict "
        "QA0/common-LWM/night pixels. Pooled NOAA-20âˆ’SNPP bias âˆ’0.028768, NOAA-21âˆ’SNPP "
        "+0.122923 and NOAA-20âˆ’NOAA-21 âˆ’0.151692 nW/cmÂ²/sr. A high-cloud-clear sensitivity "
        "subset (245,916 pixels) gives âˆ’0.049349, +0.161894 and âˆ’0.211243 respectively. "
        "Two-day A2 pilot only; not a 29-month estimate or causal calibration proof."
    )
    for doc in DOCS[:3]:
        text = doc.read_text(encoding="utf-8")
        if "Daily A2 three-platform pilot (7â€“8 Feb 2025)" not in text:
            anchor = "- **Platform comparison:**"
            if anchor not in text:
                raise RuntimeError(f"Platform comparison anchor missing in {doc}")
            pos = text.index("\n", text.index(anchor))
            text = text[:pos+1] + pilot_bullet + "\n" + text[pos+1:]
        lines = text.splitlines()
        if lines and lines[0].startswith("# "):
            if len(lines) < 2 or "Current closure artifact manifest:" not in lines[1]:
                lines.insert(1, f"- Current closure artifact manifest: {POINTER} (COUNT/COUNT entries verified; SHA-256 sidecar valid).")
            else:
                lines[1] = f"- Current closure artifact manifest: {POINTER} (COUNT/COUNT entries verified; SHA-256 sidecar valid)."
        doc.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    report = DOCS[3]
    text = report.read_text(encoding="utf-8")
    text = text.replace(
        "- Last verified closure artifact manifest: v427 (4989/4989 entries); SHA-256 sidecar valid.",
        f"- Last verified closure artifact manifest: v428 (COUNT/COUNT entries); SHA-256 sidecar valid."
    )
    gate = "| Platform bias cause | Open | Report exact Syria statistic; no correction |"
    gate_new = gate + "\n| Daily A2 three-platform pilot | 12/12 source HDF5 files verified; 756,627 strict common pixels; 245,916 high-cloud-clear sensitivity pixels | Descriptive two-day A2 evidence only; causal attribution remains open |"
    if gate in text:
        text = text.replace(gate, gate_new)
    section = """
### Daily three-platform A2 pilot â€” 7â€“8 February 2025

A matched daily-product pilot was executed using VNP46A2 (Suomi-NPP), VJ146A2 (NOAA-20) and VJ246A2 (NOAA-21) for 7â€“8 February 2025 over tiles h21v05 and h22v05. Eight NOAA granules were downloaded into a separate staging directory; four matching Suomi-NPP granules were reused from local raw data. All 12 inputs passed size/SHA-256 checks, HDF5 opening, required dataset/shape checks (2400Ã—2400), and radiance scale/offset checks (1/0).

On 756,627 strict common pixels (Mandatory_Quality_Flag 0 on all platforms, matching valid land/water class, and night flag), pooled mean differences were:
- NOAA-20 minus Suomi-NPP: âˆ’0.028768 nW/cmÂ²/sr (MAE 0.160986)
- NOAA-21 minus Suomi-NPP: +0.122923 nW/cmÂ²/sr (MAE 0.227137)
- NOAA-20 minus NOAA-21: âˆ’0.151692 nW/cmÂ²/sr (MAE 0.260619)

A further high-cloud-clear subset of 245,916 pixels (high cloud-mask quality, clear/probably-clear detection, no shadow/cirrus on all platforms) yielded respective biases âˆ’0.049349, +0.161894 and âˆ’0.211243 nW/cmÂ²/sr. The three pairwise differences were derived from the same three radiance arrays; the algebraic identity was verified with maximum absolute discrepancy zero.

Coverage is unbalanced: the strict 7 February h22v05 contribution is only 49 pixels. This is a two-date daily A2 pilot, not a 29-month characterization and not the monthly A3 product used for the principal long-term comparison. It does not identify a causal calibration mechanism, does not justify a correction factor, and does not change any production values or masks. Full inputs, per-tile/date metrics, land/water breakdowns, hashes, validation, and reproduction script are retained under data/staging/platform_triple_sample_2025_02/.
"""
    if "Daily three-platform A2 pilot â€” 7â€“8 February 2025" not in text:
        text = text.rstrip() + "\n\n" + section.strip() + "\n"
    report.write_text(text, encoding="utf-8", newline="\n")

    status = json.loads(STATUS.read_text(encoding="utf-8"))
    pilot_record = {
        "date": "2026-12-07",
        "status": package["status"],
        "sample_dates": package["dates"],
        "tiles": package["tiles"],
        "products": package["products"],
        "scope": {
            "tile_days": package["scope_counts"]["tile_days"],
            "syria_pixel_centres_per_tile_month": package["scope_counts"]["syria_pixel_centres_per_month"],
            "strict_common_qa0_lwm_night_pixels": 756627,
            "high_cloud_clear_sensitivity_pixels": 245916,
            "source_files": 12,
            "new_noaa_downloads": 8,
            "local_snpp_reused": 4,
        },
        "pooled_metrics": package["pooled_metrics"],
        "integrity": {
            "input_files_verified": 12,
            "hdf5_opened": True,
            "size_sha256_verified": True,
            "radiance_scale_factor": 1.0,
            "radiance_offset": 0.0,
            "algebraic_pairwise_identity": "PASS; max absolute discrepancy 0",
        },
        "evidence_directory": "data/staging/platform_triple_sample_2025_02",
        "limitations": [
            "Two dates only; not a long-term platform estimate.",
            "Daily A2 is not monthly A3; do not merge the metrics.",
            "7 February h22v05 strict sample is only 49 pixels; sample is spatially/date unbalanced.",
            "Descriptive comparison only; no causal attribution or calibration correction is justified.",
        ],
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
        "radiance_correction_applied": False,
        "release_status": "PARTIALLY_COMPLETE",
    }
    status["three_platform_daily_a2_pilot_2026_12_07"] = pilot_record
    status.setdefault("validation", {})["three_platform_daily_a2_pilot"] = {
        "source_files": 12,
        "passed": 12,
        "failed": 0,
        "strict_common_pixels": 756627,
        "high_cloud_clear_pixels": 245916,
        "status": "PASS_DESCRIPTIVE_ONLY",
    }

    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    excluded = {relative(p).casefold() for p in [*DOCS, STATUS]}
    index = {
        item["path"]: item
        for item in parent["files"]
        if item["path"].replace("\\", "/").casefold() not in excluded
    }
    extras = [
        ROOT / "scripts/finalize_authoritative_manifest_v428_20261207.py",
        *[p for p in STAGE.iterdir() if p.is_file()],
        *DOCS,
        *BACKUPS,
    ]
    for path in extras:
        if not path.is_file():
            raise FileNotFoundError(path)
        key = relative(path)
        index[key] = {"path": key, "size_bytes": path.stat().st_size, "sha256": sha(path)}

    count = len(index)
    for doc in DOCS:
        content = doc.read_text(encoding="utf-8").replace("COUNT/COUNT", f"{count}/{count}")
        doc.write_text(content, encoding="utf-8", newline="\n")
        key = relative(doc)
        index[key] = {"path": key, "size_bytes": doc.stat().st_size, "sha256": sha(doc)}

    entries = [index[k] for k in sorted(index)]
    note = (
        "v427 plus the authenticated two-date three-platform daily A2 pilot, "
        "12 HDF5 source-file integrity validation, reproducible per-date/tile and LWM metrics, "
        "updated closure disposition, synchronized docs, and immutable pre-v428 backups. "
        "closure_status.json excluded to avoid self-reference; release remains PARTIALLY_COMPLETE."
    )
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 428,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": note,
        "parent_manifest": {"path": PARENT.name, "sha256": sha(PARENT), "entries": parent["entries"]},
    }
    DEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    sidecar = Path(str(DEST) + ".sha256")
    digest = sha(DEST)
    sidecar.write_text(f"{digest}  {DEST.name}\n", encoding="ascii", newline="\n")
    record = {
        "path": POINTER,
        "version": 428,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": sidecar.name,
        "scope": note,
    }
    status["closure_artifact_manifest"] = record
    status["validation"]["closure_artifact_manifest"] = dict(record)
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    bad = []
    for item in entries:
        path = ROOT / item["path"]
        if not path.is_file() or path.stat().st_size != item["size_bytes"] or sha(path) != item["sha256"]:
            bad.append(item["path"])
    if bad:
        raise RuntimeError(f"Manifest verification failures: {bad[:20]}")
    if sha(DEST) != sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v428 sidecar mismatch")
    checked = json.loads(STATUS.read_text(encoding="utf-8"))
    if checked["closure_artifact_manifest"] != checked["validation"]["closure_artifact_manifest"]:
        raise RuntimeError("Root/nested manifest pointers differ")
    if checked["release_status"] != "PARTIALLY_COMPLETE":
        raise RuntimeError("Unexpected release status transition")
    print(json.dumps({
        "version": 428, "entries": len(entries), "verified": len(entries)-len(bad),
        "bad_hashes": len(bad), "sidecar_valid": True,
        "root_nested_pointers_equal": True, "release_status": checked["release_status"],
        "backup_files": len(BACKUPS), "pilot_source_files": 12,
    }, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()



