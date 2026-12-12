from pathlib import Path
import json
import hashlib
import datetime as dt

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
P = C / "closure_artifacts_manifest_2026_12_07_v425.json"
D = C / "closure_artifacts_manifest_2026_12_07_v426.json"
S = C / "closure_status.json"
PK = C / "laads_v2_a2_archive_gap_confirmation_2026_12_07"
DOCS = [
    ROOT / "README.md",
    ROOT / "docs/release_candidate_2026_11/PROJECT_ROADMAP.md",
    ROOT / "docs/release_candidate_2026_11/REPRODUCIBILITY.md",
    C / "FINAL_CLOSURE_REPORT_2026_12_07.md",
]
BACK = [Path(str(p) + ".pre_v426_20261207.bak") for p in [*DOCS, S]]


def h(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rel(p):
    return p.resolve().relative_to(ROOT.resolve()).as_posix()


def main():
    if h(P) != Path(str(P) + ".sha256").read_text(encoding="ascii").split()[0]:
        raise RuntimeError("parent manifest checksum mismatch")
    if D.exists() or Path(str(D) + ".sha256").exists() or any(p.exists() for p in BACK):
        raise FileExistsError("v426 or backup already exists")
    inv = json.loads((PK / "artifact_hashes.json").read_text(encoding="utf-8"))
    for x in inv["artifacts"]:
        p = PK / x["path"]
        if (
            not p.is_file()
            or p.stat().st_size != x["size_bytes"]
            or h(p) != x["sha256"]
        ):
            raise RuntimeError("evidence hash mismatch " + x["path"])
    for p, b in zip([*DOCS, S], BACK):
        with b.open("xb") as f:
            f.write(p.read_bytes())
    report = DOCS[3]
    section = """

### NOAA-20 / NOAA-21 A2 LAADS archive-gap confirmation (7 December 2026)

A fresh read-only LAADS API-V2 content/details audit retrieved the complete directory JSON for NOAA-20 VJ146A2 and NOAA-21 VJ246A2 on 17?19 September 2025 (six responses). Each request returned HTTP 200. NOAA-20 contains both Syrian tiles (H21V05 and H22V05) on all three dates. NOAA-21 VJ246A2 contains both tiles on 17 and 19 September, but its 18 September directory contains 121 entries and neither Syrian tile. The adjacent-day presence and same-day NOAA-20 presence confirm a one-day, two-tile directory-availability gap specific to NOAA-21 VJ246A2 in the queried archive.

Both URL spellings?with and without a trailing slash?were separately rechecked for 18 September for both products. All four requests returned HTTP 200 without redirects and produced identical filename sequences per product. This supersedes the earlier cross-check note that stated the trailing-slash form returned HTTP 404.

**Disposition:** the LAADS directory-presence question for these two tile/date records is closed. The cause (production, publication, or archive ingestion), possible availability through another delivery path, and any radiometric impact remain unproven. This finding does not explain the 29-month NOAA-20/Suomi-NPP bias and does not justify a correction or exclusion. No HDF5 payloads were downloaded; no science data or production outputs were modified.

Evidence and all six raw JSON responses: data/readiness/project_closure_2026_11/laads_v2_a2_archive_gap_confirmation_2026_12_07/.
"""
    if (
        "NOAA-20 / NOAA-21 A2 LAADS archive-gap confirmation (7 December 2026)"
        in report.read_text(encoding="utf-8")
    ):
        raise RuntimeError("report section exists")
    report.write_text(
        report.read_text(encoding="utf-8").rstrip() + "\n" + section,
        encoding="utf-8",
        newline="\n",
    )
    additions = {
        DOCS[
            0
        ]: "\n\n## NOAA-21 A2 archive gap ? 18 September 2025 (7 December 2026)\n\nLAADS API-V2 directory listings confirm both Syrian tiles in NOAA-20 VJ146A2 on 17?19 September, but not in NOAA-21 VJ246A2 on 18 September (121 directory entries, zero H21V05/H22V05); NOAA-21 has both tiles on the adjacent dates. Both trailing-slash and no-trailing-slash endpoint forms return HTTP 200 with identical filename sequences. This closes archive directory presence only; cause and radiometric impact remain unknown. No HDF5 payloads or corrections. Evidence: data/readiness/project_closure_2026_11/laads_v2_a2_archive_gap_confirmation_2026_12_07/. Release remains PARTIALLY_COMPLETE.\n",
        DOCS[
            1
        ]: "\n\n## LAADS NOAA-21 VJ246A2 one-day archive gap ? 7 December 2026\n\n- Six complete directory JSON responses cover NOAA-20 VJ146A2 and NOAA-21 VJ246A2 for 17?19 September 2025. NOAA-20 has H21V05/H22V05 on all three days; NOAA-21 VJ246A2 has both on 17/19 September but neither on 18 September (121 entries).\n- Trailing-slash and no-trailing-slash forms both return HTTP 200 and identical filename sequences for the critical date; the earlier 404 statement is superseded.\n- This closes archive presence only. Cause and radiometric effect remain unproven; no HDF5 payloads or corrections. Evidence is retained under data/readiness/project_closure_2026_11/laads_v2_a2_archive_gap_confirmation_2026_12_07/.\n",
        DOCS[
            2
        ]: "\n\n## LAADS VJ246A2 archive-gap verification ? 7 December 2026\n\nEvidence package: data/readiness/project_closure_2026_11/laads_v2_a2_archive_gap_confirmation_2026_12_07/. It retains six raw content/details JSON responses for NOAA-20 VJ146A2 and NOAA-21 VJ246A2, DOY 260?262, 2025; request metadata; per-file SHA-256; and a cross-check of both URL spellings for DOY261. Reproduce the metadata check with scripts/audit_laads_vj246a2_archive_gap_20261207.py (read-only GET; no token or HDF5 payload). Expected: NOAA-20 540 entries and both tiles each day; NOAA-21 540 entries with both tiles on DOY260/262, and 121 entries with neither target tile on DOY261. Both trailing-slash variants return HTTP 200. This is archive metadata evidence, not proof of cause or radiometric impact.\n",
    }
    for p, suffix in additions.items():
        p.write_text(
            p.read_text(encoding="utf-8").rstrip() + suffix,
            encoding="utf-8",
            newline="\n",
        )
    t = report.read_text(encoding="utf-8")
    old = "| Artifact integrity | Manifest v425 verified; 4967/4967 entries and SHA-256 sidecar valid | Accept |"
    new = "| Artifact integrity | Manifest v426 verified; COUNT/COUNT entries and SHA-256 sidecar valid | Accept |"
    if old not in t:
        raise RuntimeError("v425 report row missing")
    report.write_text(t.replace(old, new), encoding="utf-8", newline="\n")
    pointer = "data/readiness/project_closure_2026_11/closure_artifacts_manifest_2026_12_07_v426.json"
    for doc in DOCS:
        lines = []
        for line in doc.read_text(encoding="utf-8").splitlines():
            if "Last verified closure artifact manifest:" in line:
                line = " - Last verified closure artifact manifest: v426 (COUNT/COUNT entries); SHA-256 sidecar valid."
            if (
                "Current closure artifact manifest:" in line
                or "Current closure manifest:" in line
            ):
                line = f"- Current closure artifact manifest: {pointer} (COUNT/COUNT entries verified; SHA-256 sidecar valid)."
            lines.append(line)
        doc.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    parent = json.loads(P.read_text(encoding="utf-8"))
    excluded = {rel(x).casefold() for x in [*DOCS, S]}
    idx = {
        x["path"]: x
        for x in parent["files"]
        if x["path"].replace("\\", "/").casefold() not in excluded
    }
    extras = [
        ROOT / "scripts/audit_laads_vj246a2_archive_gap_20261207.py",
        ROOT / "scripts/finalize_authoritative_manifest_v426_20261207.py",
        *[x for x in PK.iterdir() if x.is_file()],
        *DOCS,
        *BACK,
    ]
    for p in extras:
        if not p.is_file():
            raise FileNotFoundError(p)
        k = rel(p)
        idx[k] = {"path": k, "size_bytes": p.stat().st_size, "sha256": h(p)}
    count = len(idx)
    for doc in DOCS:
        doc.write_text(
            doc.read_text(encoding="utf-8").replace("COUNT/COUNT", f"{count}/{count}"),
            encoding="utf-8",
            newline="\n",
        )
        k = rel(doc)
        idx[k] = {"path": k, "size_bytes": doc.stat().st_size, "sha256": h(doc)}
    entries = [idx[k] for k in sorted(idx)]
    note = "v425 plus the six-response NOAA-20/NOAA-21 VJ146A2/VJ246A2 LAADS content/details archive-gap confirmation for 2025-09-17 to 2025-09-19, complete raw JSON evidence and integrity inventory, trailing-slash endpoint recheck, synchronized closure docs/status, and immutable pre-v426 backups; closure_status.json excluded to avoid self-reference."
    m = {
        "manifest_type": parent["manifest_type"],
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "version": 426,
        "entries": len(entries),
        "file_count": len(entries),
        "files": entries,
        "note": note,
        "parent_manifest": {
            "path": P.name,
            "sha256": h(P),
            "entries": parent["entries"],
        },
    }
    D.write_text(
        json.dumps(m, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    side = Path(str(D) + ".sha256")
    digest = h(D)
    side.write_text(f"{digest}  {D.name}\n", encoding="ascii", newline="\n")
    status = json.loads(S.read_text(encoding="utf-8"))
    status["laads_vj246a2_archive_gap_confirmation_2026_12_07"] = {
        "date": "2026-12-07",
        "status": "PASS_CONFIRMED_NOAA21_VJ246A2_TWO_TILE_ONE_DAY_LAADS_DIRECTORY_GAP",
        "NOAA20_VJ146A2": {
            "DOY260": {"entries": 540, "H21V05": 1, "H22V05": 1},
            "DOY261": {"entries": 540, "H21V05": 1, "H22V05": 1},
            "DOY262": {"entries": 540, "H21V05": 1, "H22V05": 1},
        },
        "NOAA21_VJ246A2": {
            "DOY260": {"entries": 540, "H21V05": 1, "H22V05": 1},
            "DOY261": {"entries": 121, "H21V05": 0, "H22V05": 0},
            "DOY262": {"entries": 540, "H21V05": 1, "H22V05": 1},
        },
        "endpoint_variants": {
            "trailing_slash": "HTTP_200",
            "no_trailing_slash": "HTTP_200",
            "filename_sequences_identical": True,
        },
        "cause": "UNKNOWN_PRODUCTION_PUBLICATION_OR_ARCHIVE_INGESTION",
        "radiometric_impact": "NOT_ESTABLISHED",
        "payload_downloads": 0,
        "raw_science_or_production_modified": False,
        "radiance_correction_applied": False,
        "evidence_dir": "data/readiness/project_closure_2026_11/laads_v2_a2_archive_gap_confirmation_2026_12_07/",
        "evidence_json": "data/readiness/project_closure_2026_11/laads_v2_a2_archive_gap_confirmation_2026_12_07/summary.json",
        "evidence_markdown": "data/readiness/project_closure_2026_11/laads_v2_a2_archive_gap_confirmation_2026_12_07/README.md",
    }
    ptr = {
        "path": pointer,
        "version": 426,
        "entries": len(entries),
        "file_count": len(entries),
        "verified_count": len(entries),
        "bad_hashes": 0,
        "sha256": digest,
        "sha256_valid": True,
        "sidecar": side.name,
        "scope": note,
    }
    status["closure_artifact_manifest"] = ptr
    status["validation"]["closure_artifact_manifest"] = dict(ptr)
    S.write_text(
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
            or h(p) != x["sha256"]
        ):
            bad.append(x["path"])
    if bad:
        raise RuntimeError("Manifest hash failures: " + str(bad[:10]))
    if h(D) != side.read_text(encoding="ascii").split()[0]:
        raise RuntimeError("sidecar mismatch")
    st = json.loads(S.read_text(encoding="utf-8"))
    if st["closure_artifact_manifest"] != st["validation"]["closure_artifact_manifest"]:
        raise RuntimeError("root/nested pointers mismatch")
    print(
        json.dumps(
            {
                "version": 426,
                "entries": len(entries),
                "verified": len(entries) - len(bad),
                "bad_hashes": len(bad),
                "sha256": digest,
                "sidecar_valid": True,
                "root_nested_pointers_equal": True,
                "release_status": st["release_status"],
                "backups": len(BACK),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
