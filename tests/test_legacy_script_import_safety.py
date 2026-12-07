import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEGACY_SCRIPTS = (
    "audit_4c_1.py",
    "audit_4c_3.py",
    "audit_4d_1.py",
    "cross_month_review.py",
    "execute_phase_4c_6.py",
    "execute_phase_4d_2.py",
    "finalize_documentation_4c_4.py",
    "generate_v3_and_reports_4c_5.py",
    "phase_3_1_investigation.py",
    "phase_3_2_verification.py",
    "preflight_and_review_4c_5.py",
    "quality_assessment_2023.py",
    "reconciliation_2023_01.py",
    "reconciliation_2023_02.py",
    "reconciliation_2023_03.py",
    "spatial_pilot_2023_01.py",
    "spatial_pilot_2023_02.py",
    "spatial_pilot_2023_03.py",
    "spatial_pilot_2023_04.py",
    "spatial_pilot_2023_05.py",
)


def test_legacy_scripts_import_without_filesystem_or_logging_side_effects():
    script = r"""
import importlib.util
import logging
import sys
from pathlib import Path
root = Path(sys.argv[1])
files = sys.argv[2:]
start_handlers = tuple(logging.getLogger().handlers)
for index, filename in enumerate(files):
    path = root / "scripts" / filename
    spec = importlib.util.spec_from_file_location(f"legacy_import_{index}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
assert tuple(logging.getLogger().handlers) == start_handlers
assert list(Path.cwd().rglob("*")) == []
"""
    with tempfile.TemporaryDirectory() as working_dir:
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONPATH"] = str(ROOT)
        result = subprocess.run(
            [sys.executable, "-B", "-c", script, str(ROOT), *LEGACY_SCRIPTS],
            cwd=working_dir,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
    assert result.returncode == 0, result.stdout + result.stderr
