from pathlib import Path
import hashlib
import json
import re
import csv

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

ROOT = Path(r".")
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
COPY_DIR = (
    CLOSURE
    / "phase4do_downstream_consumer_inventory_2026_12_03/monthly_validation_report_current_copies_v6"
)
OUT = CLOSURE


def write_outputs(rows, json_payload, markdown_text):
    """Publish the monthly validation audit CSV/JSON/Markdown set atomically."""

    csv_name = "monthly_validation_status_audit_2026_12_04_v2.csv"
    json_name = "monthly_validation_status_audit_2026_12_04_v2.json"
    md_name = "monthly_validation_status_audit_2026_12_04_v2.md"

    def build(stage: Path) -> None:
        with (stage / csv_name).open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        (stage / json_name).write_text(
            json.dumps(json_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (stage / md_name).write_text(markdown_text, encoding="utf-8")

    return run_staged_output_set(
        OUT,
        "monthly_validation_status_audit_2026_12_04_v2",
        [csv_name, json_name, md_name],
        build,
    )


def prioritize_evidence_paths(paths):
    """Prefer later rechecks/finalized evidence over earlier audit attempts."""

    def key(path):
        value = Path(path).as_posix().lower()
        return (0 if "_recheck" in value else 1, 0 if "_final" in value else 1, value)

    return sorted(paths, key=key)


def numeric_tokens_match_approved_correction(source_text, copy_text, approved=None):
    pattern = r"(?<![A-Za-z])[-+]?\d[\d,]*(?:\.\d+)?%?"
    source = re.findall(pattern, source_text)
    copy = re.findall(pattern, copy_text)
    if source == copy:
        return True
    if not approved or len(source) != len(copy):
        return False
    changes = [(a, b) for a, b in zip(source, copy) if a != b]
    return changes == [(approved.get("before"), approved.get("after"))]


def main():
    for output in [
        OUT / "monthly_validation_status_audit_2026_12_04_v2.csv",
        OUT / "monthly_validation_status_audit_2026_12_04_v2.json",
        OUT / "monthly_validation_status_audit_2026_12_04_v2.md",
    ]:
        if output.exists():
            raise FileExistsError(
                f"Refusing to overwrite existing audit output: {output}"
            )
    manifest = json.loads((COPY_DIR / "manifest.json").read_text(encoding="utf-8-sig"))

    def sha(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    def nums(s):
        return re.findall(r"(?<![A-Za-z])[-+]?\d[\d,]*(?:\.\d+)?%?", s)

    def report_status(s):
        lines = s.splitlines()
        for line in lines[:20] + lines[-15:]:
            if re.search(
                r"Final Status|Final Status:|\*\*Status\*\*|\*\*Status:|ALL VALIDATION CHECKS PASSED|Final Status",
                line,
                re.I,
            ):
                m = re.search(
                    r"(ALL VALIDATION CHECKS PASSED(?: \(100% PASS\))?|ACCEPTED_WITH_WARNINGS|PROCESSED_WITH_WARNINGS|PROCESSED_AND_VALIDATED|ACCEPTED|ACCEPTED_WITH_LIMITATIONS|READY_WITH_WARNINGS)",
                    line,
                    re.I,
                )
                if m:
                    return m.group(1).upper()
        m = re.search(
            r"(ACCEPTED_WITH_WARNINGS|PROCESSED_WITH_WARNINGS|PROCESSED_AND_VALIDATED|ACCEPTED|ALL VALIDATION CHECKS PASSED)",
            s,
            re.I,
        )
        return m.group(1).upper() if m else "NO_EXPLICIT_STATUS_FOUND"

    def collect_statuses(obj, out, path=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                p = f"{path}.{k}".strip(".")
                if re.search(
                    r"^(status|final_status|final_determination|final_classification|final_audit_classification|final_readiness_classification|overall_status|readiness_status|determination)$",
                    str(k),
                    re.I,
                ) and isinstance(v, (str, int, float, bool)):
                    out.append(f"{p}={v}")
                collect_statuses(v, out, p)
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                collect_statuses(v, out, f"{path}[{i}]")

    rows = []
    for rec in manifest["reports"]:
        month = re.search(r"(20\d{2}_\d{2})", rec["source"]).group(1)
        src = ROOT / Path(rec["source"].replace("\\", "/"))
        cp = ROOT / Path(rec["copy"].replace("\\", "/"))
        st = (
            src.read_text(encoding="utf-8-sig", errors="replace")
            if src.exists()
            else ""
        )
        ct = cp.read_text(encoding="utf-8-sig", errors="replace") if cp.exists() else ""
        status = report_status(ct)
        status_fields = []
        warn_evidence = []
        log_hits = []
        for base in [
            ROOT / "data/processed/spatial_pilot" / month,
            ROOT / "data/readiness" / month,
        ]:
            if not base.exists():
                continue
            for f in prioritize_evidence_paths(base.rglob("*.json")):
                try:
                    d = json.loads(f.read_text(encoding="utf-8-sig"))
                except Exception:
                    continue
                if not isinstance(d, dict):
                    continue
                local = []
                collect_statuses(d, local)
                # Keep status evidence from monthly production/audit/readiness summaries, not every metadata sidecar.
                if (
                    "summary" in f.name.lower()
                    or "readiness" in f.name.lower()
                    or "validation" in f.name.lower()
                ):
                    for x in local:
                        if len(status_fields) < 30:
                            status_fields.append(f"{f.relative_to(ROOT)}::{x}")

                    def walk(x, p=""):
                        if isinstance(x, dict):
                            for k, v in x.items():
                                q = f"{p}.{k}".strip(".")
                                if re.search(
                                    r"warning|blocker|limitation|failure|discrepanc",
                                    str(k),
                                    re.I,
                                ) and v not in (None, [], {}, "", 0, False):
                                    z = f"{f.relative_to(ROOT)}::{q}={str(v)[:450]}"
                                    if len(warn_evidence) < 16:
                                        warn_evidence.append(z)
                                walk(v, q)
                        elif isinstance(x, list):
                            for i, v in enumerate(x):
                                walk(v, f"{p}[{i}]")

                    walk(d)
            for f in prioritize_evidence_paths(base.rglob("*.txt")):
                if "log" not in f.name.lower():
                    continue
                try:
                    lines = f.read_text(
                        encoding="utf-8-sig", errors="replace"
                    ).splitlines()
                except Exception:
                    continue
                for line in lines:
                    if re.search(
                        r"\b(WARNING|WARN|FAIL|ERROR|BLOCKED|BLOCKER|INCOMPLETE)\b",
                        line,
                        re.I,
                    ):
                        if len(log_hits) < 10:
                            log_hits.append(
                                f"{f.relative_to(ROOT)}::{line.strip()[:350]}"
                            )
        src_hash = sha(src) if src.exists() else None
        cp_hash = sha(cp) if cp.exists() else None
        approved_numeric_correction = rec.get("approved_numeric_correction")
        numeric_exact = nums(st) == nums(ct)
        numeric_approved = numeric_tokens_match_approved_correction(
            st, ct, approved_numeric_correction
        )
        rows.append(
            {
                "month": month,
                "report_file": cp.name,
                "report_status": status,
                "source_exists": src.exists(),
                "copy_exists": cp.exists(),
                "source_hash_matches_manifest": src_hash == rec["source_sha256"],
                "copy_hash_matches_manifest": cp_hash == rec["copy_sha256"],
                "numeric_tokens_identical": numeric_exact,
                "numeric_tokens_match_approved_corrections": numeric_approved,
                "approved_numeric_correction": approved_numeric_correction,
                "source_bytes": src.stat().st_size if src.exists() else None,
                "copy_bytes": cp.stat().st_size if cp.exists() else None,
                "status_evidence": " || ".join(status_fields[:12]),
                "warning_evidence": " || ".join(warn_evidence[:10]),
                "log_warning_error_evidence": " || ".join(log_hits[:8]),
            }
        )

    csv_path = OUT / "monthly_validation_status_audit_2026_12_04_v2.csv"
    json_path = OUT / "monthly_validation_status_audit_2026_12_04_v2.json"
    md_path = OUT / "monthly_validation_status_audit_2026_12_04_v2.md"

    counts = {}
    for r in rows:
        counts[r["report_status"]] = counts.get(r["report_status"], 0) + 1
    all_hash = all(
        r["source_hash_matches_manifest"]
        and r["copy_hash_matches_manifest"]
        and r["numeric_tokens_match_approved_corrections"]
        for r in rows
    )
    lines = [
        "# Monthly validation report and status-log audit — 3 December 2026",
        "",
        "## Scope and reproducibility",
        "",
        f"- Monthly report pairs reviewed: **{len(rows)}/29** (January 2023–May 2025).",
        f"- Current copy SHA-256 matches manifest: **{sum(r['copy_hash_matches_manifest'] for r in rows)}/{len(rows)}**.",
        f"- Original source SHA-256 matches manifest: **{sum(r['source_hash_matches_manifest'] for r in rows)}/{len(rows)}**.",
        f"- Numeric-token sequences match source or the single documented correction: **{sum(r['numeric_tokens_match_approved_corrections'] for r in rows)}/{len(rows)}**.",
        f"- Overall copy/source integrity gate: **{'PASS' if all_hash else 'FAIL'}**.",
        "- This review reads the source reports, current corrected copies, monthly JSON summaries and execution/readiness logs. It does not rerun monthly production processing.",
        "",
        "## Status labels in current report copies",
        "",
    ]
    for k, v in sorted(counts.items()):
        lines.append(f"- `{k}`: {v} reports")
    lines += [
        "",
        "## Month-by-month report status and evidence",
        "",
        "| Month | Report status | Source/copy integrity |",
        "|---|---|---|",
    ]
    for r in rows:
        integrity = (
            "PASS"
            if r["source_hash_matches_manifest"]
            and r["copy_hash_matches_manifest"]
            and r["numeric_tokens_match_approved_corrections"]
            else "CHECK"
        )
        lines.append(f"| {r['month']} | `{r['report_status']}` | {integrity} |")
    lines += [
        "",
        "## Findings requiring qualification",
        "",
        "1. **Preflight warnings are not consistently propagated into monthly processing reports.** The 2023-06 through 2023-12 readiness evidence includes `READY_WITH_WARNINGS` or warning-bearing preflight records while monthly production reports later use `ACCEPTED`. These are different scopes: the processing/audit may pass while readiness carries operational or methodology warnings. The monthly report must not imply that every readiness gate was warning-free.",
        "2. **Some preflight warnings are non-blocking or expected by product design.** Examples include a legacy January `.part` file unrelated to later months, absence of daily `Mandatory_Quality` / `QF_Cloud_Mask` layers from monthly VNP46A3 (expected product design), and a workspace not initialized as Git. These should be categorized as informational/non-blocking, not treated as production-data failures.",
        "3. **2023-06 warning detail is not a one-to-one warning ledger.** The readiness summary records two counted warnings and four `NOT_AVAILABLE` checks; its two logged WARNING checks are the legacy January `.part` file and non-Git workspace. The third `warnings_detail` entry describes daily-only layers absent by monthly-product design, which the log classifies as `NOT_AVAILABLE`, not as a third warning. This is a difference between explanatory notes and counted check outcomes, not a warning-count mismatch.",
        "4. **April 2025 contains superseded audit outcomes, not a production-data failure.** Phase4DO.3 rejected six prior hardcoded Land/Water class rows marked `PASS` and independently verified the April production LWM counts. The original Phase4DO.4 output recorded two tracking failures, but the later `phase_4do_4_recheck` recalculated from the same raw HDF5/boundary inputs and passed all three tracking pixels with zero national, governorate or QA/Num failures. The old two-failure result is superseded; use the recheck as current evidence. See `monthly_validation_april_2025_phase4do4_recheck_2026_12_04.md`.",
        "5. **April 2025 scope remains limited.** The later Phase4DO.5/6/7 records explicitly state that not every Phase4DO.1 claim was independently revalidated, external Power BI/PDF/image copies were not audited, radiance peaks are not physically attributed, and the result is not ministry approval.",
        "6. **2024-01 through 2024-04 boundary warnings are documented, not silent data corruption.** Reports use warning-bearing statuses for SQLite `gpkg_contents.last_change` timestamp drift after re-export; geometry, topology, attributes and raster footprint were separately verified invariant. The warning should remain visible but not be treated as a failed spatial boundary.",
        "7. **One-byte CMR size discrepancies across later acquisition logs are metadata-rounding differences where later reconciliations confirm exact HTTP Content-Length/on-disk payload agreement.** Keep these as resolved provenance notes, not unresolved file-integrity failures.",
        "8. **Current status words have different meanings.** `ACCEPTED` / `ACCEPTED_WITH_WARNINGS` / `PROCESSED_WITH_WARNINGS` are historical monthly processing/audit determinations; `PROCESSED_AND_VALIDATED` is not independent scientific validation. The current copies qualify this latter phrase, but do not elevate any monthly report to scientific approval.",
        "",
        "## Disposition",
        "",
        "**No monthly production CSV, GeoPackage, or raw HDF5 was modified.** The original reports and prior copy sets were not modified; this audit is additive. The 29 v6 copies match their manifest hashes and preserve numeric tokens except for the one documented June 2023 percentage correction (0.84% to 0.82%). Keep project status `PARTIALLY_COMPLETE` because calibration-LUT provenance, independent dust/snow residual validation and successor-platform comparability remain unresolved.",
        "",
        "Machine-readable month-level evidence: `monthly_validation_status_audit_2026_12_04_v2.csv` and `.json`.",
    ]
    json_payload = {
        "created_utc": "2026-12-04",
        "reports_reviewed": len(rows),
        "rows": rows,
    }
    publication = write_outputs(rows, json_payload, "\n".join(lines) + "\n")
    print(
        json.dumps(
            {
                "reports": len(rows),
                "status_counts": counts,
                "integrity_gate": "PASS" if all_hash else "FAIL",
                "source_hash_pass": sum(
                    r["source_hash_matches_manifest"] for r in rows
                ),
                "copy_hash_pass": sum(r["copy_hash_matches_manifest"] for r in rows),
                "numeric_tokens_exact_pass": sum(
                    r["numeric_tokens_identical"] for r in rows
                ),
                "numeric_tokens_approved_pass": sum(
                    r["numeric_tokens_match_approved_corrections"] for r in rows
                ),
                "outputs": [str(csv_path), str(json_path), str(md_path)],
                "publication": publication,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
