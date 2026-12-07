from pathlib import Path
import os
import shutil
import hashlib
import json
import re
from datetime import datetime, timezone

ROOT = Path(r".")
OUT = ROOT / "data/readiness/2025_04/phase_4do_7_corrected_reports"


def _build_into(output_dir: Path) -> None:
    audit_src = (
        ROOT
        / "data/readiness/2025_04/phase_4do_1/phase_4do_1_independent_audit_report.md"
    )
    validation_src = (
        ROOT / "data/processed/viirs/2025_04/phase_4do_validation_report.md"
    )
    findings_src = (
        ROOT / "data/readiness/2025_04/phase_4do_1/phase_4do_1_findings_register.csv"
    )
    errata_src = (
        ROOT / "data/readiness/2025_04/phase_4do_5/phase_4do_5_errata_report.md"
    )
    consumer_src = (
        ROOT
        / "data/readiness/2025_04/phase_4do_6_consumer_audit/phase_4do_6_consumer_audit_report.md"
    )
    sources = [audit_src, validation_src, findings_src, errata_src, consumer_src]
    for p in sources:
        if not p.is_file():
            raise FileNotFoundError(p)

    def sha(p):
        h = hashlib.sha256()
        with p.open("rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                h.update(block)
        return h.hexdigest()

    notice = """# Correction notice — April 2025 Phase4DO

    **Corrected reporting copies.** Historical originals and production datasets remain unchanged.

    - QA class Q0 is named **Good**. It must not be relabelled “High Quality”.
    - Deir ez-Zor and Homs tracking records are geographic monitoring pixels only. Radiance magnitude and a 3×3 local maximum do not establish an industrial site, refinery, flare, power plant, or any other physical source. Neutral identifiers and coordinates are used.
    - PROCESSED_AND_VALIDATED is retained only as the historical processing status recorded at production time. It is not scientific validation of every interpretation, causal attribution, ministry approval, ministry readiness, or authorization for external publication.
    - Phase4DO.1 contains 19 findings: **14 PASS and 5 documented limitations** (FIND-03, FIND-12, FIND-15, FIND-18, FIND-19). Its executive summary's earlier 4 limitations / 15 pass count was inconsistent with its findings register and manifest.
    - The LWM counts in the original Phase4DO.1 reconciliation were incorrect. Use the independently reconciled six-class counts below; Phase4DO.2 XCHK-08 is withdrawn:
      - Class 0: 567,786
      - Class 1: 489,168
      - Class 2: 4,442
      - Class 3: 23
      - Class 5: 8,866 (semantics remain PENDING_REVIEW)
      - Class 255: 19
      - Total: 1,070,304
    - Phase4DO.4 independently reconciled the reported radiance, governorate radiance, QA/Num and tracking-pixel fields within its stated scope. Phase4DO.6 confirmed the 11 paired production deliverables are byte-identical and found the report-label issues described above.

    **Scope boundary:** these copies do not re-audit every downstream workbook, image, PDF export, or external copy. VIIRS monthly radiance is a spatial nighttime-light proxy, not direct proof of GDP, electricity supply, population return, reconstruction, damage, or the cause of a bright pixel. The PIP threshold >1.0 nW cm⁻² sr⁻¹ remains an arbitrary project threshold. LWM Class 5 semantics remain under review.

    ---

    """

    def remove_file_links(s):
        return re.sub(r"\[([^\]]+)\]\(file:///[^)]*\)", r"\1", s)

    audit = remove_file_links(audit_src.read_text(encoding="utf-8")).replace(
        chr(96), ""
    )
    audit = audit.replace("Documented Limitations**: 4", "Documented Limitations**: 5")
    audit = audit.replace(
        "Verified Audit Pass Items**: 15", "Verified Audit Pass Items**: 14"
    )
    audit = audit.replace(
        "Deir ez-Zor Industrial Target (SY09)",
        "Deir ez-Zor geographic tracking pixel (SY09)",
    )
    audit = audit.replace(
        "Homs Refinery Target (SY04)", "Homs geographic tracking pixel (SY04)"
    )
    audit = audit.replace(
        "The April 2025 Phase 4DO production is technically verified, reproducible, mathematically exact, and cryptographically sound.",
        "Within the original Phase4DO.1 audit scope, checked processing outputs were reconciled; subsequent Phase4DO.3–.6 evidence corrected LWM findings and identified report-semantic defects. Read this report with the correction notice and later phase evidence.",
    )
    audit_out = output_dir / "phase_4do_1_independent_audit_report_CORRECTED.md"
    audit_out.write_text(notice + audit, encoding="utf-8")

    validation = remove_file_links(validation_src.read_text(encoding="utf-8"))
    validation = validation.replace("Q0 (High Quality)", "Q0 (Good)")
    validation = validation.replace("Q1 (Poor Quality)", "Q1 (Poor)")
    validation_out = output_dir / "phase_4do_validation_report_CORRECTED.md"
    validation_out.write_text(notice + validation, encoding="utf-8")
    (output_dir / "CORRECTION_NOTICE.md").write_text(notice, encoding="utf-8")

    summary = {
        "phase": "Phase4DO.7",
        "period": "2025-04",
        "determination": "CORRECTED_REPORT_COPIES_CREATED_WITH_SCOPE_LIMITATIONS",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "originals_modified": False,
        "production_data_modified": False,
        "external_publication": False,
        "finding_counts": {"total": 19, "pass": 14, "documented_limitations": 5},
        "scope_limitations": [
            "No audit of all downstream Power BI workbooks, images, PDF exports, or external copies",
            "No physical source attribution for radiance peaks",
            "LWM Class 5 semantics remain PENDING_REVIEW",
            "Not ministry approval or ministry-ready reporting",
        ],
    }
    (output_dir / "phase_4do_7_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    manifest = {
        "phase": "Phase4DO.7",
        "created_utc": summary["created_utc"],
        "source_files": [
            {
                "path": str(p.relative_to(ROOT)),
                "bytes": p.stat().st_size,
                "sha256": sha(p),
            }
            for p in sources
        ],
        "output_files": [],
        "originals_modified": False,
        "production_data_modified": False,
    }
    for p in sorted(output_dir.iterdir()):
        if p.is_file() and p.name != "manifest.json":
            manifest["output_files"].append(
                {"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p)}
            )
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    checks = []
    for item in manifest["output_files"]:
        q = output_dir / item["path"]
        checks.append(
            q.is_file()
            and q.stat().st_size == item["bytes"]
            and sha(q) == item["sha256"]
        )
    assert all(checks), "Output manifest verification failed"
    assert "Q0 (Good)" in validation_out.read_text(encoding="utf-8")
    assert "Industrial Target" not in audit_out.read_text(encoding="utf-8")
    assert "Refinery Target" not in audit_out.read_text(encoding="utf-8")
    assert "Documented Limitations**: 5" in audit_out.read_text(encoding="utf-8")
    assert "Verified Audit Pass Items**: 14" in audit_out.read_text(encoding="utf-8")
    assert all(
        sha(p) == item["sha256"] for p, item in zip(sources, manifest["source_files"])
    ), "Source changed during build"
    with (output_dir / "sha256_manifest.txt").open("w", encoding="utf-8") as f:
        for item in manifest["output_files"]:
            f.write(f"{item['sha256']}  {item['path']}\n")
        f.write(f"{sha(output_dir / 'manifest.json')}  manifest.json\n")
    print(
        json.dumps(
            {
                "status": "PASS",
                "output_dir": str(output_dir),
                "verified_output_files": len(checks),
                "source_hashes_verified": len(sources),
                "summary": summary,
            },
            indent=2,
        )
    )


def main() -> None:
    if OUT.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing corrected-report directory: {OUT}"
        )
    staging = OUT.with_name(OUT.name + ".building")
    if staging.exists():
        raise FileExistsError(
            f"Refusing to reuse existing corrected-report staging directory: {staging}"
        )
    staging.mkdir(parents=False, exist_ok=False)
    try:
        _build_into(staging)
        if OUT.exists():
            raise FileExistsError(
                f"Refusing to overwrite existing corrected-report directory: {OUT}"
            )
        os.rename(staging, OUT)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


if __name__ == "__main__":
    main()
