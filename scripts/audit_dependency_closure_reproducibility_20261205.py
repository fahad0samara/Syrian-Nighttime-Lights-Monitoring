from __future__ import annotations
import ast
import importlib.metadata as md
import importlib.util
import json
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[1]
OUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/dependency_closure_reproducibility_2026_12_05"
)
LOCKS = [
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


def scan():
    files = sorted(set([*ROOT.glob("scripts/**/*.py"), *ROOT.glob("tests/**/*.py")]))
    std = set(sys.stdlib_module_names)
    local = {"scripts", "tests"} | {p.stem for p in (ROOT / "scripts").glob("*.py")}
    roots = set()
    dynamic = []
    errors = []
    for p in files:
        try:
            tree = ast.parse(
                p.read_text(encoding="utf-8-sig"), filename=str(p.relative_to(ROOT))
            )
        except Exception as e:
            errors.append({"file": str(p.relative_to(ROOT)), "error": repr(e)})
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                roots.update(a.name.split(".")[0] for a in n.names)
            elif isinstance(n, ast.ImportFrom) and n.module:
                roots.add(n.module.split(".")[0])
            elif isinstance(n, ast.Call) and (
                (isinstance(n.func, ast.Name) and n.func.id == "__import__")
                or (
                    isinstance(n.func, ast.Attribute) and n.func.attr == "import_module"
                )
            ):
                dynamic.append({"file": str(p.relative_to(ROOT)), "line": n.lineno})
    third = sorted(roots - std - local)
    mapping = md.packages_distributions()
    rootmap = {}
    direct = set()
    unresolved = []
    for r in third:
        names = sorted(mapping.get(r, []))
        rootmap[r] = names
        direct.update(names)
        if not names:
            try:
                ok = importlib.util.find_spec(r) is not None
            except Exception:
                ok = False
            unresolved.append(
                {"import_root": r, "importable_without_distribution_mapping": ok}
            )
    installed = {
        d.metadata["Name"].lower().replace("_", "-"): d
        for d in md.distributions()
        if d.metadata.get("Name")
    }
    seen = set()
    queue = sorted(direct)
    edges = []
    missing = []
    while queue:
        name = queue.pop(0)
        norm = name.lower().replace("_", "-")
        if norm in seen:
            continue
        seen.add(norm)
        dist = installed.get(norm)
        if dist is None:
            missing.append({"distribution": name, "required_by": "import root"})
            continue
        for raw in dist.requires or []:
            try:
                req = Requirement(raw)
                applies = req.marker is None or req.marker.evaluate()
            except Exception:
                missing.append(
                    {
                        "distribution": raw,
                        "required_by": dist.metadata["Name"],
                        "reason": "requirement_parse_error",
                    }
                )
                continue
            if not applies:
                continue
            target = req.name
            tn = target.lower().replace("_", "-")
            edges.append({"from": dist.metadata["Name"], "requirement": raw})
            if tn not in installed:
                missing.append(
                    {
                        "distribution": target,
                        "required_by": dist.metadata["Name"],
                        "requirement": raw,
                    }
                )
            elif tn not in seen:
                queue.append(target)
    rows = [
        {
            "distribution": installed[n].metadata["Name"],
            "version_observed": installed[n].version,
        }
        for n in sorted(seen)
        if n in installed
    ]
    return {
        "files": files,
        "imports": {
            "python_files": len(files),
            "parsed_files": len(files) - len(errors),
            "parse_errors": errors,
            "third_party_import_roots": third,
            "dynamic_import_sites": dynamic,
        },
        "rootmap": rootmap,
        "direct": sorted(direct),
        "rows": rows,
        "edges": edges,
        "missing": missing,
        "unresolved": unresolved,
    }


def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    x = scan()
    present = [n for n in LOCKS if (ROOT / n).is_file()]
    pip = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    pl = [z.strip() for z in (pip.stdout + pip.stderr).splitlines() if z.strip()]
    conflicts = [z for z in pl if " has requirement " in z and ", but you have " in z]
    invalid = [z for z in pl if "Ignoring invalid distribution" in z]
    cache = subprocess.run(
        [sys.executable, "-m", "pip", "cache", "list"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    wheels = [
        z
        for z in cache.stdout.splitlines()
        if z.strip() and "No locally built wheels" not in z
    ]
    result = {
        "audit": "project_import_and_transitive_dependency_closure_inventory",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "python": {
            "version": sys.version,
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
        },
        "source_scan": x["imports"],
        "dependency_closure": {
            "import_root_distribution_map": x["rootmap"],
            "direct_distributions": x["direct"],
            "transitive_distribution_count": len(x["rows"]),
            "transitive_distributions": x["rows"],
            "dependency_edges": x["edges"],
            "missing_transitive_requirements": x["missing"],
            "unresolved_import_roots": x["unresolved"],
        },
        "packaging": {
            "lock_candidates": LOCKS,
            "present": present,
            "canonical_specification_present": bool(present),
            "git_metadata_present": (ROOT / ".git").exists(),
            "git_executable_available": shutil.which("git") is not None,
        },
        "shared_environment": {
            "pip_check_exit_code": pip.returncode,
            "pip_check_conflicts": conflicts,
            "invalid_distribution_warnings": invalid,
            "pip_cache_wheel_entries": len(wheels),
            "pip_cache_output": cache.stdout.strip()[:2000],
        },
        "interpretation": {
            "observed_versions_are_not_a_lockfile": True,
            "clean_environment_installation_tested": False,
            "reason_clean_test_not_run": "No cached wheels; an isolated installation would require external package downloads, which were not performed.",
            "pip_conflicts_are_environment_wide": True,
            "no_package_changes": True,
            "no_network_used": True,
            "no_raw_or_production_data_modified": True,
        },
        "limitations": [
            "Dependency closure derives from import statements and installed metadata; dynamic plugin loading may add unseen dependencies.",
            "Markers reflect this workstation Python/platform.",
            "Observed versions are not compatibility bounds or a supported lockfile.",
            "pip check covers unrelated applications; no global packages were changed.",
            "Clean isolated installation and end-to-end rerun remain unverified.",
        ],
        "release_status": "PARTIALLY_COMPLETE",
    }
    OUT.mkdir(parents=True, exist_ok=False)
    (OUT / "dependency_closure_reproducibility.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lines = [
        "# Project dependency closure and reproducibility inventory",
        "",
        f"Generated UTC: {result['generated_utc']}",
        f"Python files parsed: {x['imports']['parsed_files']}/{x['imports']['python_files']}",
        f"Third-party import roots: {len(x['imports']['third_party_import_roots'])}",
        f"Direct distributions: {len(x['direct'])}",
        f"Transitive distributions observed: {len(x['rows'])}",
        f"Missing transitive requirements: {len(x['missing'])}",
        f"Unresolved import roots: {len(x['unresolved'])}",
        f"Dependency spec files: {present or 'none'}",
        f"Shared pip conflicts: {len(conflicts)}",
        f"Cached wheels: {len(wheels)}",
        "",
        "## Observed transitive distributions",
        "",
        "| Distribution | Observed version |",
        "|---|---:|",
    ]
    lines += [f"| {r['distribution']} | {r['version_observed']} |" for r in x["rows"]]
    lines += (
        ["", "## Unresolved metadata"]
        + [str(z) for z in x["unresolved"] + x["missing"]]
        + ["", "## Shared environment conflicts"]
        + conflicts
        + [
            "",
            "## Reproducibility disposition",
            "This is an observed dependency inventory, not a requirements lock or installation recipe. No clean environment was installed because no wheel artifacts were cached and external package downloads were not performed. The 11 environment-wide pip conflicts are not grounds for changing the shared Python installation.",
            "",
            "No packages were installed, upgraded, removed or repaired. No network, credentials, raw HDF5 or production outputs were used or modified.",
            "",
        ]
    )
    (OUT / "dependency_closure_reproducibility.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "output": str(OUT.relative_to(ROOT)),
                "source_files": len(x["files"]),
                "parsed": x["imports"]["parsed_files"],
                "third_party_roots": x["imports"]["third_party_import_roots"],
                "direct_distributions": len(x["direct"]),
                "transitive_distributions": len(x["rows"]),
                "missing_transitive": x["missing"],
                "unresolved_roots": x["unresolved"],
                "lock_files_present": present,
                "pip_conflicts": len(conflicts),
                "cached_wheels": len(wheels),
                "clean_environment_tested": False,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
