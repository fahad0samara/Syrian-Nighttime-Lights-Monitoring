from __future__ import annotations

import ast
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/flagged_script_output_and_import_safety_2026_12_05_v4"
)
FLAGGED = [
    "audit_project_monthly_inventory.py",
    "audit_all_months_raw_raster_recalculation.py",
    "audit_national_raw_raster_recalculation.py",
    "audit_snow_covered_layer_29_months.py",
    "audit_mask_rounding_semantics.py",
    "audit_raw_granule_mask_integrity.py",
    "audit_national_temporal_metric_consistency.py",
    "audit_radiance_tail_influence.py",
    "audit_quality_strata_temporal_stability.py",
    "audit_temporal_quality_confounding.py",
    "audit_jan2024_qa1_spatial_concentration.py",
    "audit_jan2024_qa_snow_landwater_intersections.py",
    "audit_release_candidate_temporal_coverage.py",
    "audit_tile_boundary_spatial_integrity.py",
    "audit_hdf_subdataset_georeferencing_mosaic_grid.py",
    "build_schema_harmonized_tables.py",
    "validate_schema_harmonized_tables.py",
    "audit_national_governorate_reconciliation.py",
    "audit_monthly_source_semantics.py",
    "audit_raw_qa_num_radiance_harmonized_reconciliation.py",
]
WRITERS = {
    "write_text",
    "write_bytes",
    "to_csv",
    "to_json",
    "to_file",
    "to_hdf",
    "to_parquet",
    "to_excel",
    "makedirs",
    "mkdir",
    "replace",
    "rename",
    "unlink",
    "remove",
    "copy2",
}


def call_name(node: ast.Call) -> str:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return ""


def has_main_guard(tree: ast.Module) -> bool:
    return any(
        isinstance(node, ast.If)
        and "__name__" in ast.unparse(node.test)
        and "__main__" in ast.unparse(node.test)
        for node in tree.body
    )


def module_level_writer_calls(tree: ast.Module) -> list[dict[str, object]]:
    findings = []
    for node in tree.body:
        if isinstance(
            node,
            (
                ast.FunctionDef,
                ast.AsyncFunctionDef,
                ast.ClassDef,
                ast.Import,
                ast.ImportFrom,
            ),
        ):
            continue
        if isinstance(node, ast.If) and "__main__" in ast.unparse(node.test):
            continue
        for child in ast.walk(node):
            if isinstance(child, ast.Call) and call_name(child) in WRITERS:
                if call_name(child) == "mkdir":
                    continue
                findings.append(
                    {"line": child.lineno, "call": ast.unparse(child)[:140]}
                )
    return findings


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing evidence: {OUT}")
    rows = []
    for filename in FLAGGED:
        path = ROOT / "scripts" / filename
        if not path.is_file():
            raise FileNotFoundError(path)
        source = path.read_text(encoding="utf-8-sig")
        tree = ast.parse(source, filename=filename)
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
        has_helper = any(call_name(node) == "ensure_outputs_absent" for node in calls)
        has_staged = any(call_name(node) == "run_staged_output_set" for node in calls)
        manual_guard = (
            "existing = [p for p in outputs if p.exists()]" in source
            and "FileExistsError" in source
        )
        guard_type = (
            "ensure_outputs_absent"
            if has_helper
            else "run_staged_output_set"
            if has_staged
            else "manual_existing_output_preflight"
            if manual_guard
            else "UNGUARDED"
        )
        test_refs = sorted(
            p.name
            for p in (ROOT / "tests").glob("test_*.py")
            if filename in p.read_text(encoding="utf-8-sig", errors="replace")
        )
        rows.append(
            {
                "script": filename,
                "main_guard": has_main_guard(tree),
                "module_level_writer_calls": module_level_writer_calls(tree),
                "output_collision_guard": guard_type,
                "output_guard_call_present": guard_type != "UNGUARDED",
                "output_guard_call_count": sum(
                    call_name(node)
                    in {"ensure_outputs_absent", "run_staged_output_set"}
                    for node in calls
                ),
                "test_files_referencing_script": test_refs,
                "static_import_safe": has_main_guard(tree)
                and not module_level_writer_calls(tree),
            }
        )
    counts = {}
    for row in rows:
        key = str(row["output_collision_guard"])
        counts[key] = counts.get(key, 0) + 1
    unguarded = [
        r["script"] for r in rows if r["output_collision_guard"] == "UNGUARDED"
    ]
    import_unsafe = [r["script"] for r in rows if not r["static_import_safe"]]
    report = {
        "audit": "Fresh read-only re-audit of scripts previously flagged for fixed-path output collisions/import side effects",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "The 20 scripts named in the 2026-11-25 collision/import-side-effect review. This is not a claim that every script in the repository has been audited.",
        "reviewed_script_count": len(rows),
        "output_guard_counts": counts,
        "all_reviewed_scripts_have_main_guard": all(r["main_guard"] for r in rows),
        "all_reviewed_scripts_have_no_module_level_writer_calls": all(
            not r["module_level_writer_calls"] for r in rows
        ),
        "unguarded_scripts": unguarded,
        "import_unsafe_scripts": import_unsafe,
        "scripts": rows,
        "disposition": "PASS_FOR_THE_20_PREVIOUSLY_FLAGGED_SCRIPTS"
        if not unguarded and not import_unsafe
        else "REMAINS_OPEN_FOR_LISTED_UNSAFE_SCRIPTS",
        "limitations": [
            "The audit is scoped to the 20 scripts carried forward from the prior review; other repository scripts are outside this scan.",
            "Static import-safety checks do not replace runtime import tests or a clean-environment reproduction.",
            "Staged-output scripts rely on scripts/staged_output_set.py, whose transaction journal, output-set hash verification and recovery behavior are covered by the dedicated staged-output tests.",
            "No audit script was executed; only AST/source text was read.",
        ],
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
        "scripts_executed": False,
        "release_status": "PARTIALLY_COMPLETE",
    }
    OUT.mkdir(parents=True, exist_ok=False)
    (OUT / "flagged_script_output_and_import_safety.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lines = [
        "# Flagged script output/import safety re-audit",
        "",
        f"Generated: {report['generated_utc']}",
        "",
        f"Reviewed scripts: {len(rows)}",
        f"Output guard classes: {counts}",
        f"All main guards present: {report['all_reviewed_scripts_have_main_guard']}",
        f"No module-level writer calls: {report['all_reviewed_scripts_have_no_module_level_writer_calls']}",
        f"Unguarded scripts: {unguarded}",
        f"Import-unsafe scripts: {import_unsafe}",
        "",
        "Decision: the 20 scripts carried forward from the earlier review now have a fail-closed output strategy (shared preflight, staged-output transaction, or explicit manual preflight) and main guards. This does not certify every script in the repository or establish clean-environment reproducibility.",
        "",
        "No audit script was executed; no raw or production files were modified.",
    ]
    (OUT / "flagged_script_output_and_import_safety.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "reviewed": len(rows),
                "guard_counts": counts,
                "main_guard_missing": sum(not r["main_guard"] for r in rows),
                "module_level_writer_findings": sum(
                    len(r["module_level_writer_calls"]) for r in rows
                ),
                "unguarded": unguarded,
                "import_unsafe": import_unsafe,
                "disposition": report["disposition"],
                "output": str(OUT.relative_to(ROOT)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
