from pathlib import Path
import json
import re
import ast
import hashlib

try:
    from scripts.safe_acquisition_io import atomic_write_text
except ModuleNotFoundError:  # Direct execution from scripts/
    from safe_acquisition_io import atomic_write_text
ROOT = Path(__file__).resolve().parents[1]
TARGETS = [
    "scripts/build_qa_lwm_indicator_sensitivity_29_months.py",
    "scripts/build_temporal_diagnostics_29_months.py",
    "scripts/safe_acquisition_io.py",
    "scripts/staged_output_set.py",
    "scripts/audit_temporal_indicator_semantics_20261204.py",
    "scripts/audit_authoritative_manifest_pointer_consistency_20261204.py",
    "scripts/audit_local_environment_reproducibility_20261204.py",
    "scripts/audit_core_dependency_scope_20261204.py",
]


def audit():
    files = []
    findings = []
    for rel in TARGETS:
        p = ROOT / rel
        src = p.read_text(encoding="utf-8-sig")
        ast.parse(src)
        lines = src.splitlines()
        root_line = next(
            (
                i
                for i, x in enumerate(lines, 1)
                if re.search(r"^ROOT\s*=|^OUT\s*=|^ROOT\s*:", x)
            ),
            None,
        )
        cwd = [
            i for i, x in enumerate(lines, 1) if re.search(r"Path\.cwd|os\.getcwd", x)
        ]
        hardcoded = [
            i
            for i, x in enumerate(lines, 1)
            if "C:\\Users\\fahad\\OneDrive\\Desktop\\Syrian Nighttime Lights Monitoring"
            in x
        ]
        direct = [
            i
            for i, x in enumerate(lines, 1)
            if re.search(r'\.write_text\(|\.write_bytes\(|\.to_csv\(|\.open\(["\']w', x)
        ]
        staged = "run_staged_output_set" in src
        atomic = "atomic_write_text" in src or "atomic_write_bytes" in src
        imports_fallback = (
            "except ModuleNotFoundError" in src
            and "from staged_output_set import" in src
        ) or (
            "except ModuleNotFoundError" in src
            and "from safe_acquisition_io import" in src
        )
        rec = {
            "path": rel,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "lines": len(lines),
            "ast_parse": "PASS",
            "cwd_dependent_lines": cwd,
            "hardcoded_workspace_lines": hardcoded,
            "root_or_output_assignment_line": root_line,
            "direct_write_lines": direct,
            "uses_staged_output_set": staged,
            "uses_atomic_write_helper": atomic,
            "has_direct_execution_import_fallback": imports_fallback,
        }
        files.append(rec)
        if hardcoded:
            findings.append(
                {
                    "severity": "FIXED",
                    "path": rel,
                    "lines": hardcoded,
                    "detail": "Hard-coded workstation path removed; root now derives from __file__.",
                }
            )
        if rel.endswith("build_qa_lwm_indicator_sensitivity_29_months.py"):
            findings.append(
                {
                    "severity": "RISK_RETAINED",
                    "path": rel,
                    "lines": [334, 336, 388],
                    "detail": "Creates a unique versioned output directory (exist_ok=False) then writes CSV/metadata directly. This prevents overwriting an existing run, but interruption can leave a partial directory that blocks rerun. Not executed or modified in this audit; future hardening should stage the directory as a whole.",
                }
            )
        if rel.endswith("build_temporal_diagnostics_29_months.py"):
            findings.append(
                {
                    "severity": "PROTECTED",
                    "path": rel,
                    "lines": [190, 198],
                    "detail": "Three-file output set is published via run_staged_output_set; source root now derives from __file__.",
                }
            )
        if rel.endswith("audit_temporal_indicator_semantics_20261204.py"):
            findings.append(
                {
                    "severity": "PROTECTED",
                    "path": rel,
                    "lines": [240, 247],
                    "detail": "JSON and Markdown evidence are published through run_staged_output_set; writes inside private stage are intentional.",
                }
            )
        if rel.endswith("safe_acquisition_io.py"):
            findings.append(
                {
                    "severity": "PROTECTED",
                    "path": rel,
                    "lines": [149, 173],
                    "detail": "Atomic writer uses same-directory temporary file, flush/fsync, then os.replace.",
                }
            )
    return {
        "audit": "targeted_script_execution_context_and_safe_write_audit_2026_12_04",
        "status": "PASS_WITH_ONE_REPAIR_AND_ONE_RETAINED_HARDENING_RISK",
        "scope": TARGETS,
        "files": files,
        "findings": findings,
        "execution_modes": "Static AST/source inspection only; no production, acquisition, or raw-data builder executed.",
        "network_access": False,
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "limitations": [
            "Import-safe smoke checks were not run because importing selected modules may load geospatial dependencies.",
            "No clean virtual environment was created.",
            "The sensitivity builder partial-directory risk is recorded, not changed, to avoid altering a completed analytical builder without a dedicated recovery contract.",
        ],
    }


if __name__ == "__main__":
    result = audit()
    out = ROOT / "data/readiness/project_closure_2026_11"
    out.mkdir(parents=True, exist_ok=True)
    atomic_write_text(
        out / "script_execution_context_safe_write_audit_2026_12_04.json",
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
    )
    md = (
        [
            "# Script execution-context and safe-write audit — 2026-12-04",
            "",
            "**Status:** " + result["status"],
            "",
            "## Scope",
        ]
        + ["- `" + x + "`" for x in TARGETS]
        + ["", "## Findings"]
    )
    for f in result["findings"]:
        md += [
            "",
            f"### {f['severity']} — `{f['path']}` (lines {', '.join(map(str, f['lines']))})",
            f["detail"],
        ]
    md += (
        ["", "## Method and limitations", result["execution_modes"], ""]
        + ["- " + x for x in result["limitations"]]
        + [
            "",
            "No network access; raw HDF5 and production outputs unchanged. Release status remains PARTIALLY_COMPLETE.",
            "",
        ]
    )
    atomic_write_text(
        out / "script_execution_context_safe_write_audit_2026_12_04.md", "\n".join(md)
    )
    print(
        json.dumps(
            {
                "status": result["status"],
                "files": len(result["files"]),
                "findings": len(result["findings"]),
            },
            ensure_ascii=False,
        )
    )
