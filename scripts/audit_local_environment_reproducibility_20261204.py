from __future__ import annotations

import ast
import importlib.util
import json
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
SELECTED_DISTRIBUTIONS = {
    "affine",
    "geopandas",
    "h5py",
    "matplotlib",
    "numpy",
    "openpyxl",
    "pandas",
    "pyarrow",
    "pyhdf",
    "pyogrio",
    "pyproj",
    "pytest",
    "rasterio",
    "requests",
    "ruff",
    "scipy",
    "shapely",
}


def collect() -> dict:
    pyfiles = sorted([*ROOT.glob("scripts/**/*.py"), *ROOT.glob("tests/**/*.py")])
    stdlib = set(sys.stdlib_module_names)
    local = (
        {"scripts", "tests"}
        | {p.stem for p in ROOT.glob("scripts/*.py")}
        | {p.stem for p in ROOT.glob("*.py")}
    )
    imports: set[str] = set()
    parse_errors = []
    dynamic_imports = []
    parsed = 0
    for path in pyfiles:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            parsed += 1
        except Exception as exc:
            parse_errors.append(
                {"file": str(path.relative_to(ROOT)), "error": repr(exc)}
            )
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[0])
            elif isinstance(node, ast.Call) and (
                (isinstance(node.func, ast.Name) and node.func.id == "__import__")
                or (
                    isinstance(node.func, ast.Attribute)
                    and node.func.attr == "import_module"
                )
            ):
                dynamic_imports.append(
                    {"file": str(path.relative_to(ROOT)), "line": node.lineno}
                )
    third_party = []
    for module in sorted(imports - stdlib - local):
        try:
            present = importlib.util.find_spec(module) is not None
        except Exception as exc:
            present = False
            error = repr(exc)
        else:
            error = None
        third_party.append(
            {"import_root": module, "importable": present, "probe_error": error}
        )
    pip_check = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    pip_list = subprocess.run(
        [sys.executable, "-m", "pip", "list", "--format=json"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    distributions = json.loads(pip_list.stdout) if pip_list.returncode == 0 else []
    selected = {
        item["name"]: item["version"]
        for item in distributions
        if item["name"].lower().replace("-", "_")
        in {x.replace("-", "_") for x in SELECTED_DISTRIBUTIONS}
    }
    lock_candidates = [
        "requirements.txt",
        "requirements-dev.txt",
        "pyproject.toml",
        "environment.yml",
        "conda-lock.yml",
        "uv.lock",
        "poetry.lock",
        "Pipfile.lock",
        "setup.cfg",
        "tox.ini",
    ]
    existing = [name for name in lock_candidates if (ROOT / name).is_file()]
    git = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    conflicts = [
        line.strip()
        for line in (pip_check.stdout + pip_check.stderr).splitlines()
        if "has requirement" in line
    ]
    invalid_distribution_warnings = [
        line.strip()
        for line in (pip_check.stdout + pip_check.stderr).splitlines()
        if "Ignoring invalid distribution" in line
    ]
    return {
        "audit": "local_environment_reproducibility_inventory",
        "date": "2026-12-04",
        "python": {
            "version": sys.version,
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
            "executable": sys.executable,
        },
        "source_scan": {
            "python_files": len(pyfiles),
            "ast_parsed": parsed,
            "parse_errors": parse_errors,
            "import_roots": len(imports),
            "stdlib_roots": len(imports & stdlib),
            "local_roots": len(imports & local),
            "third_party_roots": third_party,
            "dynamic_import_call_sites": dynamic_imports,
        },
        "packaging_metadata": {
            "candidate_files_checked": lock_candidates,
            "present": existing,
            "canonical_dependency_specification_present": bool(existing),
            "git_repository_detected": git.returncode == 0,
        },
        "installed_environment": {
            "selected_distribution_versions": selected,
            "distribution_count": len(distributions),
            "pip_check_exit_code": pip_check.returncode,
            "pip_check_conflicts": conflicts,
            "invalid_distribution_warnings": invalid_distribution_warnings,
        },
        "limitations": [
            "Import-root find_spec checks are not a complete runtime import test.",
            "The installed distribution list is an observation of this workstation, not a lockfile or installation recipe.",
            "pip check inspects the entire shared Python environment; conflicts may belong to unrelated applications and are not attributed to this project without an isolated environment.",
            "No clean virtual environment was created; no packages were installed, upgraded, or removed.",
            "No acquisition, credential access, external network call, or production pipeline was run.",
            "No git metadata is available in this project folder, so a commit-level source identity cannot be attested.",
        ],
        "preservation": {
            "raw_hdf5_modified": False,
            "production_outputs_modified": False,
            "historical_outputs_modified": False,
            "credentials_read": False,
            "network_used": False,
            "packages_changed": False,
        },
    }


def main() -> None:
    result = collect()
    json_path = CLOSURE / "local_environment_reproducibility_inventory_2026_12_04.json"
    md_path = CLOSURE / "local_environment_reproducibility_inventory_2026_12_04.md"
    if json_path.exists() or md_path.exists():
        raise FileExistsError("Refusing to overwrite existing reproducibility evidence")
    lines = [
        "# Local environment reproducibility inventory",
        "",
        f"- Date: {result['date']}",
        f"- Python: {result['python']['implementation']} {result['python']['version'].split()[0]} ({result['python']['platform']})",
        f"- Source scan: {result['source_scan']['ast_parsed']}/{result['source_scan']['python_files']} Python files parsed; {len(result['source_scan']['parse_errors'])} parse errors",
        f"- Import roots: {result['source_scan']['import_roots']} total ({result['source_scan']['stdlib_roots']} stdlib, {result['source_scan']['local_roots']} local, {len(result['source_scan']['third_party_roots'])} third-party)",
        f"- Packaging metadata: {'present: ' + ', '.join(result['packaging_metadata']['present']) if result['packaging_metadata']['present'] else 'no canonical dependency/lock file found'}",
        f"- Git metadata: {'available' if result['packaging_metadata']['git_repository_detected'] else 'not available in this folder'}",
        f"- Installed distributions observed: {result['installed_environment']['distribution_count']}",
        f"- Environment-wide pip check: exit {result['installed_environment']['pip_check_exit_code']}; {len(result['installed_environment']['pip_check_conflicts'])} dependency conflicts",
        "",
        "## Selected installed package versions",
        "",
        "| Distribution | Observed version |",
        "|---|---:|",
    ]
    lines.extend(
        f"| {name} | {version} |"
        for name, version in sorted(
            result["installed_environment"]["selected_distribution_versions"].items()
        )
    )
    lines += [
        "",
        "## Third-party import-root probes",
        "",
        "| Import root | Available |",
        "|---|---|",
    ]
    lines.extend(
        f"| {item['import_root']} | {'yes' if item['importable'] else 'no'} |"
        for item in result["source_scan"]["third_party_roots"]
    )
    lines += ["", "## Environment-wide dependency conflicts", ""]
    lines.extend(
        f"- {item}" for item in result["installed_environment"]["pip_check_conflicts"]
    )
    if not result["installed_environment"]["pip_check_conflicts"]:
        lines.append("- None reported")
    lines += ["", "## Limitations", ""]
    lines.extend(f"- {item}" for item in result["limitations"])
    lines += [
        "",
        "No clean-environment installation or end-to-end rerun is claimed. This inventory does not establish a supported installation recipe.",
        "",
    ]
    try:
        from scripts.safe_acquisition_io import atomic_write_text
    except ModuleNotFoundError:  # Direct execution
        from safe_acquisition_io import atomic_write_text
    atomic_write_text(
        json_path, json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    )
    atomic_write_text(md_path, "\n".join(lines))
    print(
        json.dumps(
            {
                "json": str(json_path),
                "markdown": str(md_path),
                "python_files": result["source_scan"]["python_files"],
                "parsed": result["source_scan"]["ast_parsed"],
                "parse_errors": len(result["source_scan"]["parse_errors"]),
                "third_party_roots": result["source_scan"]["third_party_roots"],
                "pip_check_conflicts": len(
                    result["installed_environment"]["pip_check_conflicts"]
                ),
                "distribution_count": result["installed_environment"][
                    "distribution_count"
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
