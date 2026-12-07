import json
from scripts.audit_scientific_gate_evidence_integrity_20261205 import audit_gates


def make_status(tmp_path):
    base = tmp_path / "data/readiness/project_closure_2026_11"
    base.mkdir(parents=True)
    evidence = []
    for i in range(8):
        p = base / f"e{i}.json"
        payload = f"evidence-{i}".encode()
        p.write_bytes(payload)
        import hashlib

        evidence.append(
            {
                "path": str(p.relative_to(tmp_path)).replace("\\", "/"),
                "size_bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        )
    gates = {
        "calibration_lut": "OPEN_NOT_CONFIRMED",
        "snow_residual": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
        "dust_residual": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
        "platform_comparability": "OPEN_NO_OVERLAP_DATA",
        "landwater_class5": "RESOLVED_SEMANTICS_AND_PARTITION",
        "qa_num_semantics": "RESOLVED_AS_SEPARATE_FIELDS",
    }
    d = {
        "release_status": "PARTIALLY_COMPLETE",
        "scientific_release_gate_reconciliation_2026_12_03": {
            "gates": {k: {"status": v} for k, v in gates.items()},
            "evidence": evidence,
            "all_preconditions_pass": True,
            "overall_release_status": "PARTIALLY_COMPLETE",
            "license_terms_accepted": False,
            "network_access_performed": False,
            "no_production_changes": True,
        },
    }
    p = base / "closure_status.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def test_gate_evidence_integrity_passes(tmp_path):
    p = make_status(tmp_path)
    assert audit_gates(tmp_path, p)["status"] == "PASS"


def test_evidence_hash_mismatch_fails(tmp_path):
    p = make_status(tmp_path)
    d = json.loads(p.read_text())
    f = (
        tmp_path
        / d["scientific_release_gate_reconciliation_2026_12_03"]["evidence"][0]["path"]
    )
    f.write_text("tampered")
    assert audit_gates(tmp_path, p)["status"] == "FAIL"


def test_open_gate_cannot_be_silently_closed(tmp_path):
    p = make_status(tmp_path)
    d = json.loads(p.read_text())
    d["scientific_release_gate_reconciliation_2026_12_03"]["gates"]["snow_residual"][
        "status"
    ] = "RESOLVED"
    p.write_text(json.dumps(d))
    assert audit_gates(tmp_path, p)["status"] == "FAIL"


def test_preconditions_do_not_override_partial_release(tmp_path):
    p = make_status(tmp_path)
    d = json.loads(p.read_text())
    d["release_status"] = "READY"
    p.write_text(json.dumps(d))
    assert audit_gates(tmp_path, p)["status"] == "FAIL"
