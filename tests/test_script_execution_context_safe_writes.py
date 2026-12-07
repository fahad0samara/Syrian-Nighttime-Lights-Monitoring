from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.audit_script_execution_context_safe_writes_20261204 import audit  # noqa: E402


def test_all_targeted_scripts_parse_and_no_workspace_hardcode_remains():
    r = audit()
    assert r["status"] == "PASS_WITH_ONE_REPAIR_AND_ONE_RETAINED_HARDENING_RISK"
    assert all(x["ast_parse"] == "PASS" for x in r["files"])
    assert not any(x["hardcoded_workspace_lines"] for x in r["files"])


def test_core_multi_file_outputs_use_staged_publication():
    r = audit()
    by = {x["path"]: x for x in r["files"]}
    assert by["scripts/build_temporal_diagnostics_29_months.py"][
        "uses_staged_output_set"
    ]
    assert by["scripts/audit_temporal_indicator_semantics_20261204.py"][
        "uses_staged_output_set"
    ]


def test_sensitivity_builder_partial_directory_risk_is_explicitly_retained():
    r = audit()
    assert any(
        x["severity"] == "RISK_RETAINED"
        and x["path"].endswith("build_qa_lwm_indicator_sensitivity_29_months.py")
        for x in r["findings"]
    )
