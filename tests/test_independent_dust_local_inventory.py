import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def test_local_dust_inventory_keeps_independent_validation_open():
    missing = [
        str(path.relative_to(ROOT))
        for path in (
            BASE / "independent_dust_evidence_local_inventory_2026_12_03.json",
            BASE / "closure_status.json",
        )
        if not path.is_file()
    ]
    if missing:
        pytest.skip("private/local evidence is not published: " + ", ".join(missing))
    audit = json.loads(
        (BASE / "independent_dust_evidence_local_inventory_2026_12_03.json").read_text(
            encoding="utf-8"
        )
    )
    status = json.loads((BASE / "closure_status.json").read_text(encoding="utf-8"))
    assert audit["mcd19a2_granule_hash_checks_pass"] == 2
    assert audit["mcd19a2_granule_hash_checks_total"] == 2
    assert audit["independent_reference_found_in_scanned_roots"] is False
    assert audit["range_discrepancy_numeric_effect_in_existing_pilot"] == 0
    assert (
        audit["dust_residual_validation_status"] == "OPEN_NOT_INDEPENDENTLY_VALIDATED"
    )
    gate = status["validation"]["independent_dust_evidence_local_inventory"]
    assert gate["independent_reference_found_in_scanned_roots"] is False
    assert status["release_status"] == "PARTIALLY_COMPLETE"
