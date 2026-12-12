from __future__ import annotations
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
PARENT = C / "closure_artifacts_manifest_2026_12_07_v430.json"
DEST = C / "closure_artifacts_manifest_2026_12_08_v431.json"
STATUS = C / "closure_status.json"
REPORT = C / "FINAL_CLOSURE_REPORT_2026_12_07.md"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    REPORT,
]
BACKUPS = [Path(str(p) + ".pre_v431_20261208.bak") for p in [*DOCS, STATUS]]
POINTER = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_08_v431.json"
PILOT = (
    ROOT
    / "data/readiness/project_closure_2026_11/daily_a2_spatial_block_bootstrap_2025_02_07_08"
)
SCRIPT = (
    ROOT / "scripts/audit_three_platform_a2_spatial_block_bootstrap_2025_02_07_08.py"
)


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def rel(p: Path) -> str:
    return p.resolve().relative_to(ROOT.resolve()).as_posix()


def main() -> None:
    side = Path(str(PARENT) + ".sha256")
    if sha(PARENT) != side.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v430 sidecar mismatch")
    parent = json.loads(PARENT.read_text(encoding="utf-8"))
    for x in parent["files"]:
        p = ROOT / x["path"]
        if (
            not p.is_file()
            or p.stat().st_size != x["size_bytes"]
            or sha(p) != x["sha256"]
        ):
            raise RuntimeError("v430 parent hash mismatch: " + x["path"])
    if DEST.exists() or Path(str(DEST) + ".sha256").exists():
        raise FileExistsError("v431 already exists")
    if any(p.exists() for p in BACKUPS):
        raise FileExistsError("v431 backup already exists")
    for src, bak in zip([*DOCS, STATUS], BACKUPS):
        with bak.open("xb") as f:
            f.write(src.read_bytes())
    summary = json.loads((PILOT / "summary.json").read_text(encoding="utf-8"))
    rows = summary["results"]
    # Ensure all nine paired/filter rows were reproduced against the original pilot.
    if len(rows) != 9 or not all(r["reference_metrics_reproduced"] for r in rows):
        raise RuntimeError(
            "Spatial bootstrap evidence is incomplete or failed reconciliation"
        )
    if summary["scope"]["all_platform_coordinates_identical"] is not True:
        raise RuntimeError("Platform grid alignment is not verified")
    if (
        summary["scope"][
            "all_12_source_sha256_and_sizes_match_existing_integrity_register"
        ]
        is not True
    ):
        raise RuntimeError("Input integrity reconciliation failed")
    # Add an auditable scientific addendum; keep the two-day pilot explicitly bounded.
    addendum = [
        "",
        "### Three-platform daily A2 pilot — spatial block uncertainty (8 December 2026)",
        "",
        "The existing 7–8 February 2025 NOAA-20/NOAA-21/Suomi-NPP daily A2 pilot was independently reproduced from its 12 registered HDF5 granules. All file sizes and SHA-256 hashes match the prior integrity register; platform latitude/longitude axes match exactly. All nine pooled pair/filter metric rows reproduce the accepted pilot values within 1e-6. No raw or production file was modified.",
        "",
        "A 3,000-replicate geographic block bootstrap was added, resampling 20×20 native-grid pixel blocks and aggregating both dates within each block. This avoids treating hundreds of thousands of spatially dependent pixels as independent observations. Results (nW/cm²/sr):",
        "",
    ]
    for r in rows:
        addendum.append(
            f"- {r['stratum']} / {r['pair']}: n={r['n']:,}; bias={r['bias']:+.6f}; MAE={r['mae']:.6f}; RMSE={r['rmse']:.6f}; spatial-block 95% CI [{r['ci95_low']:+.6f}, {r['ci95_high']:+.6f}] ({r['spatial_blocks']:,} blocks)."
        )
    addendum += [
        "",
        "The base QA0/QF-valid stratum contains 802,154 pixels: NOAA-20 minus Suomi-NPP bias −0.026980 (95% block CI −0.034053 to −0.019808); NOAA-21 minus Suomi-NPP +0.122122 (CI +0.116932 to +0.127755); NOAA-20 minus NOAA-21 −0.149102 (CI −0.156922 to −0.142010). The stricter common-LWM/night subset contains 756,627 pixels and preserves the same direction. The high-cloud-clear sensitivity subset contains 245,916 pixels and also preserves the direction, with larger absolute differences.",
        "",
        "Interpretation remains bounded: only two dates and two tiles; daily A2 is not monthly A3; the block intervals do not establish seasonal or 29-month generalization. This evidence supports a platform-dependent difference in this small daily sample, but it does not identify a causal calibration mechanism, explain the long-term A3 bias, or justify any correction factor.",
        "",
        "Reproduction: `scripts/audit_three_platform_a2_spatial_block_bootstrap_2025_02_07_08.py`; detailed outputs: `data/readiness/project_closure_2026_11/daily_a2_spatial_block_bootstrap_2025_02_07_08/`.",
    ]
    t = REPORT.read_text(encoding="utf-8")
    if (
        "### Three-platform daily A2 pilot — spatial block uncertainty (8 December 2026)"
        in t
    ):
        raise RuntimeError("Report addendum already exists")
    REPORT.write_text(
        t.rstrip() + "\n" + "\n".join(addendum) + "\n", encoding="utf-8", newline="\n"
    )
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    status["daily_a2_spatial_block_bootstrap_2026_12_08"] = {
        "status": summary["status"],
        "dates": summary["dates"],
        "tiles": summary["tiles"],
        "verified_granules": summary["integrity"]["verified_granules"],
        "all_nine_reference_metric_rows_reproduced": True,
        "bootstrap_replicates": 3000,
        "block_width_pixels": 20,
        "results": rows,
        "limitations": summary["limitations"],
        "no_radiance_correction": True,
        "production_outputs_modified": False,
    }
    # Update manifest pointers in the three top-level release documents.
    for doc in DOCS[:3]:
        lines = doc.read_text(encoding="utf-8").splitlines()
        found = 0
        for i, line in enumerate(lines):
            if (
                "Current closure artifact manifest:" in line
                or "Current closure manifest:" in line
            ):
                lines[i] = (
                    line.split(":", 1)[0]
                    + ": "
                    + POINTER
                    + " (COUNT/COUNT entries verified; SHA-256 sidecar valid)."
                )
                found += 1
        if not found:
            raise RuntimeError("No manifest pointer in " + str(doc))
        doc.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    # Update root/nested manifest records after the new manifest has been constructed.
    excluded = {rel(p).casefold() for p in [*DOCS, STATUS]}
    index = {
        x["path"]: x
        for x in parent["files"]
        if x["path"].replace("\\", "/").casefold() not in excluded
    }
    extras = [
        SCRIPT,
        Path(__file__),
        *DOCS,
        *BACKUPS,
        PILOT / "summary.json",
        PILOT / "spatial_block_bootstrap.csv",
        PILOT / "tile_day_sample_counts.csv",
        PILOT / "verified_input_granules.csv",
        PILOT / "README.md",
    ]
    for p in extras:
        if not p.is_file():
            raise FileNotFoundError(p)
        k = rel(p)
        index[k] = {"path": k, "size_bytes": p.stat().st_size, "sha256": sha(p)}
    count = len(index)
    for doc in DOCS:
        doc.write_text(
            doc.read_text(encoding="utf-8").replace("COUNT/COUNT", f"{count}/{count}"),
            encoding="utf-8",
            newline="\n",
        )
        k = rel(doc)
        index[k] = {"path": k, "size_bytes": doc.stat().st_size, "sha256": sha(doc)}
    entries = [index[k] for k in sorted(index)]
    note = "v430 plus verified NOAA-20/NOAA-21/Suomi-NPP daily A2 two-date spatial-block-bootstrap addendum; all 9 pooled pilot metrics reproduced within 1e-6; 12 source granules SHA-256/size verified; 3,000 geographic block-bootstrap replicates; no production data or radiance corrections; release remains PARTIALLY_COMPLETE."
    manifest = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 431,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": note,
        "parent_manifest": {
            "path": PARENT.name,
            "sha256": sha(PARENT),
            "entries": parent["entries"],
        },
    }
    DEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    digest = sha(DEST)
    sidecar = Path(str(DEST) + ".sha256")
    sidecar.write_text(f"{digest}  {DEST.name}\n", encoding="ascii", newline="\n")
    record = {
        "path": POINTER,
        "version": 431,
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
    status.setdefault("validation", {})["closure_artifact_manifest"] = dict(record)
    STATUS.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    bad = []
    for x in entries:
        p = ROOT / x["path"]
        if (
            not p.is_file()
            or p.stat().st_size != x["size_bytes"]
            or sha(p) != x["sha256"]
        ):
            bad.append(x["path"])
    if bad:
        raise RuntimeError("v431 hash verification failed: " + repr(bad[:20]))
    if sha(DEST) != sidecar.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("v431 sidecar mismatch")
    check = json.loads(STATUS.read_text(encoding="utf-8"))
    if (
        check["closure_artifact_manifest"]
        != check["validation"]["closure_artifact_manifest"]
    ):
        raise RuntimeError("Root/nested manifest pointers differ")
    print(
        json.dumps(
            {
                "version": 431,
                "entries": len(entries),
                "verified": len(entries),
                "bad_hashes": 0,
                "sidecar_valid": True,
                "release_status": check.get("release_status"),
                "all_nine_pilot_rows_reproduced": True,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
