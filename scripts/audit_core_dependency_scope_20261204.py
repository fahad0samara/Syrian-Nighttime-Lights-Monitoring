from __future__ import annotations

import ast
import importlib.metadata
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/readiness/project_closure_2026_11"
TARGETS = {
    "core_analysis": [
        "scripts/build_qa_lwm_indicator_sensitivity_29_months.py",
        "scripts/build_temporal_diagnostics_29_months.py",
        "scripts/audit_temporal_indicator_semantics_20261204.py",
        "scripts/safe_acquisition_io.py",
    ],
    "tests": [
        "tests/test_qa_lwm_indicator_sensitivity.py",
        "tests/test_temporal_indicator_semantics.py",
        "tests/test_closure_status_atomic_writer.py",
    ],
    "closure_audits": [
        "scripts/audit_authoritative_manifest_pointer_consistency_20261204.py",
        "scripts/audit_local_environment_reproducibility_20261204.py",
    ],
}
IMPORT_TO_DISTRIBUTION = {
    "geopandas": "geopandas",
    "h5py": "h5py",
    "numpy": "numpy",
    "pandas": "pandas",
    "pyhdf": "pyhdf",
    "pyproj": "pyproj",
    "pytest": "pytest",
    "rasterio": "rasterio",
    "requests": "requests",
    "scipy": "scipy",
    "shapely": "shapely",
    "ruff": "ruff",
}
CONFLICT_PACKAGES = {
    "autopep8",
    "django-redis",
    "grpcio-status",
    "langchain",
    "langchain-community",
    "langchain-google-genai",
    "parlant",
    "parlant-client",
    "pyopenssl",
}


def collect() -> dict:
    scope_imports = {}
    file_results = []
    for scope, paths in TARGETS.items():
        found = set()
        for rel in paths:
            path = ROOT / rel
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=rel)
            imports = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.update(a.name.split(".")[0] for a in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports.add(node.module.split(".")[0])
            found.update(imports)
            file_results.append(
                {"path": rel, "scope": scope, "import_roots": sorted(imports)}
            )
        scope_imports[scope] = sorted(found)
    required = sorted(
        {
            m
            for scope in ("core_analysis", "tests")
            for m in scope_imports[scope]
            if m in IMPORT_TO_DISTRIBUTION
        }
    )
    packages = []
    for module in required:
        dist = IMPORT_TO_DISTRIBUTION[module]
        try:
            version = importlib.metadata.version(dist)
        except importlib.metadata.PackageNotFoundError:
            version = None
        try:
            importable = importlib.util.find_spec(module) is not None
        except Exception:
            importable = False
        packages.append(
            {
                "import_root": module,
                "distribution": dist,
                "version_observed": version,
                "importable": importable,
                "scope": [
                    s
                    for s in ("core_analysis", "tests", "closure_audits")
                    if module in scope_imports[s]
                ],
            }
        )
    proc = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    lines = [x.strip() for x in (proc.stdout + proc.stderr).splitlines() if x.strip()]
    conflicts = []
    for line in lines:
        if " has requirement " in line and ", but you have " in line:
            package = (
                line.split(" has requirement ", 1)[0]
                .strip()
                .split()[0]
                .lower()
                .replace("_", "-")
            )
            conflicts.append(
                {
                    "line": line,
                    "package_with_requirement": package,
                    "classification": "SHARED_ENVIRONMENT_OTHER_APPLICATION"
                    if package in CONFLICT_PACKAGES
                    else "UNATTRIBUTED_ENVIRONMENT_CONFLICT",
                }
            )
    invalid = sorted({x for x in lines if "Ignoring invalid distribution" in x})
    core_missing = [
        p["import_root"]
        for p in packages
        if "core_analysis" in p["scope"] and not p["importable"]
    ]
    return {
        "date": "2026-12-04",
        "audit": "core_dependency_scope_and_environment_conflict_attribution",
        "scope_import_roots": scope_imports,
        "target_files": file_results,
        "core_and_test_packages": packages,
        "pip_check": {
            "exit_code": proc.returncode,
            "conflict_count": len(conflicts),
            "conflicts": conflicts,
            "invalid_distribution_warnings": invalid,
        },
        "findings": {
            "core_import_roots_missing": core_missing,
            "all_core_import_roots_available": not core_missing,
            "all_11_reported_conflicts_attributed_to_core": False,
            "clean_environment_tested": False,
            "requirements_lock_created": False,
        },
        "limitations": [
            "This is a targeted static import inventory, not a complete dependency resolver.",
            "The selected core files are a representative closure-analysis path, not every historical acquisition or exploratory script.",
            "Observed versions describe the shared workstation only; they are not pinned installation constraints.",
            "pip check reports conflicts in the whole shared environment; package ownership is not inferred solely from conflict output.",
            "No packages were installed, removed, upgraded, or repaired.",
        ],
        "preservation": {
            "raw_hdf5_modified": False,
            "production_outputs_modified": False,
            "packages_changed": False,
            "network_used": False,
        },
    }


def main() -> None:
    result = collect()
    jp = OUT / "core_dependency_scope_audit_2026_12_04.json"
    mp = OUT / "core_dependency_scope_audit_2026_12_04.md"
    if jp.exists() or mp.exists():
        raise FileExistsError("Refusing to overwrite dependency-scope evidence")
    lines = [
        "# Core dependency scope and environment conflict audit",
        "",
        "## Import scopes",
        "",
    ]
    for scope, mods in result["scope_import_roots"].items():
        lines.append(f"- **{scope}:** {', '.join(mods)}")
    lines += [
        "",
        "## Core and test package probes",
        "",
        "| Import root | Distribution | Observed version | Importable | Scope |",
        "|---|---|---:|---|---|",
    ]
    for p in result["core_and_test_packages"]:
        lines.append(
            f"| {p['import_root']} | {p['distribution']} | {p['version_observed'] or 'not found'} | {'yes' if p['importable'] else 'no'} | {', '.join(p['scope'])} |"
        )
    lines += ["", "## Shared environment conflicts", ""]
    lines.extend(
        f"- `{c['line']}` ? {c['classification']}"
        for c in result["pip_check"]["conflicts"]
    )
    lines += ["", "## Invalid distribution warnings", ""]
    lines.extend(f"- {x}" for x in result["pip_check"]["invalid_distribution_warnings"])
    lines += [
        "",
        "## Interpretation",
        "",
        "The listed `pip check` conflicts are environment-wide. The conflicting distributions belong to application/tooling stacks outside the selected core-analysis import set; this does not prove that every historical project script is compatible with every package version. The invalid-distribution warnings are workstation environment hygiene issues and were not repaired.",
        "",
        "No requirements file or lockfile is inferred from this workstation. No clean environment was created and no packages were changed.",
        "",
        "## Limitations",
        "",
    ]
    lines.extend(f"- {x}" for x in result["limitations"])
    try:
        from scripts.safe_acquisition_io import atomic_write_text
    except ModuleNotFoundError:  # Direct execution
        from safe_acquisition_io import atomic_write_text
    atomic_write_text(jp, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    atomic_write_text(mp, "\n".join(lines) + "\n")
    print(
        json.dumps(
            {
                "json": str(jp),
                "markdown": str(mp),
                "core_missing": result["findings"]["core_import_roots_missing"],
                "package_count": len(result["core_and_test_packages"]),
                "conflicts": result["pip_check"]["conflict_count"],
                "invalid_distribution_warnings": len(
                    result["pip_check"]["invalid_distribution_warnings"]
                ),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
