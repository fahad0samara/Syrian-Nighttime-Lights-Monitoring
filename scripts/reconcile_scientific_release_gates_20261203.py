from __future__ import annotations

import hashlib
import json
from pathlib import Path

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution: python scripts/<audit>.py
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
OUTPUT_MD = CLOSURE / "scientific_release_gate_reconciliation_2026_12_03.md"
OUTPUT_JSON = CLOSURE / "scientific_release_gate_reconciliation_2026_12_03.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(name: str) -> dict:
    return json.loads((CLOSURE / name).read_text(encoding="utf-8-sig"))


def write_outputs(results: dict, report: str) -> str:
    """Publish the Markdown/JSON reconciliation as one recoverable output set."""

    def build(stage: Path) -> None:
        (stage / OUTPUT_MD.name).write_text(report, encoding="utf-8")
        (stage / OUTPUT_JSON.name).write_text(
            json.dumps(results, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    return run_staged_output_set(
        CLOSURE,
        "scientific_release_gate_reconciliation_2026_12_03",
        [OUTPUT_MD.name, OUTPUT_JSON.name],
        build,
    )


def main() -> None:
    # Fail closed before reading evidence or creating any output.
    existing = [path for path in (OUTPUT_MD, OUTPUT_JSON) if path.exists()]
    if existing:
        raise FileExistsError(
            f"Refusing to overwrite existing reconciliation: {existing}"
        )

    status = load("closure_status.json")
    platform = load("platform_lut_provenance_local_reaudit_2026_12_03.json")
    dust = load("independent_dust_evidence_local_inventory_2026_12_03.json")
    mod10cm = load("mod10cm_full_local_metadata_reaudit_2026_12_03.json")
    snow_raw = load("mod10cm_29_month_raw_reconciliation_qa_audit_2026_12_03.json")
    snow_corr = load("mod10cm_vnp46a3_correlation_decomposition_2026_12_03.json")
    class5 = load("landwater_class5_semantics_validation.json")
    lineage = load("calibration_reprocessing_lineage_audit_2026_11_25.json")
    qa_num = status["validation"]["snow_qa_num_platform_audit"]

    checks = {
        "platform_58_granules": platform["local_vnp46a3_granules"] == 58,
        "platform_only_snpp": platform["local_pixel_platform_counts"]
        == {
            "suomi_npp": 31038816,
            "noaa20": 0,
            "noaa21": 0,
            "noaa20_noaa21_combined": 0,
            "fill": 0,
        },
        "noaa20_license_not_accepted": platform["noaa20_local_pilot"]["terms_accepted"]
        is False,
        "calibration_a1_cmr": lineage["cmr_reconciliation"]["VNP46A1"][
            "matched_records"
        ]
        == 92,
        "calibration_a2_cmr": lineage["cmr_reconciliation"]["VNP46A2"][
            "matched_records"
        ]
        == 104,
        "calibration_lut_not_exposed": lineage["cmr_exposes_calibration_lut_identifier"]
        is False,
        "dust_no_independent_reference": dust[
            "independent_reference_found_in_scanned_roots"
        ]
        is False,
        "dust_pilot_hashes": dust["mcd19a2_granule_hash_checks_pass"]
        == dust["mcd19a2_granule_hash_checks_total"]
        == 2,
        "dust_best_quality_class_count": dust["pilot_dust_model_best_quality_records"]
        == 6,
        "mod10cm_all_reconciled": mod10cm["sidecar_sha256_matches"] == 29,
        "mod10cm_not_science_investigated": set(mod10cm["science_quality_flags"].keys())
        == {"Not Investigated"},
        "snow_raw_recalculation_zero_mismatch": snow_raw[
            "persisted_field_mismatch_count"
        ]
        == 0
        and snow_raw["cross_level_reconciliation_mismatch_count"] == 0,
        "snow_joined_rows": snow_corr["joined_rows"] == 406,
        "class5_semantics": class5["official_class_5_meaning"] == "Coastal",
        "class5_zero_errors": class5["error_count"] == 0 and class5["passed"] is True,
        "qa_num_separate": "separate fields"
        in qa_num["qa_num_cross_tab_interpretation"].lower(),
    }
    if not all(checks.values()):
        failed = [key for key, value in checks.items() if not value]
        raise AssertionError(f"Scientific gate evidence preconditions failed: {failed}")

    evidence_names = [
        "platform_lut_provenance_local_reaudit_2026_12_03.json",
        "independent_dust_evidence_local_inventory_2026_12_03.json",
        "mod10cm_full_local_metadata_reaudit_2026_12_03.json",
        "mod10cm_29_month_raw_reconciliation_qa_audit_2026_12_03.json",
        "mod10cm_vnp46a3_correlation_decomposition_2026_12_03.json",
        "landwater_class5_semantics_validation.json",
        "calibration_reprocessing_lineage_audit_2026_11_25.json",
        "snow_qa_num_platform_29_months_summary.json",
    ]
    evidence = []
    for name in evidence_names:
        path = CLOSURE / name
        if not path.is_file():
            raise FileNotFoundError(path)
        evidence.append(
            {
                "path": f"data/readiness/project_closure_2026_11/{name}",
                "size_bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
        )

    results = {
        "audit_date": "2026-12-03",
        "overall_release_status": "PARTIALLY_COMPLETE",
        "checks": checks,
        "all_preconditions_pass": True,
        "gates": {
            "calibration_lut": {
                "status": "OPEN_NOT_CONFIRMED",
                "supporting_evidence": "92/92 VNP46A1 and 104/104 VNP46A2 InputPointer producer IDs reconcile to NASA CMR; all matched filename production timestamps agree with CMR and listed inputs inside the exact anomaly windows postdate the 2024-10-10 notice.",
                "remaining_gap": "Neither CMR UMM nor local monthly VNP46A3 HDF5 metadata exposes a calibration LUT identifier or corrected-LUT flag. The 58 monthly granules have no ReprocessingPlanned/ReprocessingActual attributes. PGE/Algorithm versions do not prove LUT identity.",
                "disposition": "Do not claim corrected-LUT provenance or a clean bill of health; do not infer a spatial impact without evidence.",
            },
            "snow_residual": {
                "status": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
                "supporting_evidence": "MOD10CM 29/29 sidecar hashes match; independent raw-HDF recalculation reproduces all 406 governorate-month and 29 monthly persisted records with zero field or cross-level mismatches.",
                "remaining_gap": "MOD10CM ScienceQualityFlag is Not Investigated in 29/29; AutomaticQualityFlag Passed is explicitly not an automatic science QA assessment. Correlation decomposition has pooled rho 0.278, month-adjusted rank correlation -0.0035, and two-way residualized rank correlation -0.155; the cross-product comparison is not a residual-snow validation.",
                "disposition": "Keep MOD10CM as an exploratory comparator only; no snow mask/correction to production.",
            },
            "dust_residual": {
                "status": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
                "supporting_evidence": "Two MCD19A2 pilot granule hashes match; the 2024-08-13 pilot has 414,899 strict clear-land best-quality records.",
                "remaining_gap": "Only six best-quality algorithmic dust-model records; no independent dust station/reference series or second aerosol product identified in scanned local roots; granule ScienceQualityFlag Not Investigated; AOD valid-range documentation/metadata discrepancy remains open.",
                "disposition": "No causal dust attribution or production correction. Local inventory is bounded to scanned roots.",
            },
            "platform_comparability": {
                "status": "OPEN_NO_OVERLAP_DATA",
                "supporting_evidence": "58/58 VNP46A3 granules and 31,038,816 footprint pixels are attributed to Suomi-NPP.",
                "remaining_gap": "Zero NOAA-20/NOAA-21 granules or platform pixels; the NOAA-20 pilot is blocked by explicit LAADS license acceptance, which has not been accepted.",
                "disposition": "No cross-platform comparability claim. Do not accept licensing terms or download without explicit user approval.",
            },
            "landwater_class5": {
                "status": "RESOLVED_SEMANTICS_AND_PARTITION",
                "supporting_evidence": "NASA class 5 means Coastal; 258,654 pixel-months (0.8333%); 29 months; 145 national reconciliation checks; zero errors. Existing code keeps Coastal separate from land and water.",
                "remaining_gap": "None identified in the scoped class semantics/partition audit.",
                "disposition": "Close this semantic question; do not reopen without contradictory source evidence.",
            },
            "qa_num_semantics": {
                "status": "RESOLVED_AS_SEPARATE_FIELDS",
                "supporting_evidence": "Collection 2.0 guide and HDF SDS metadata define QA quality classes and Num observation count as separate fields; QA=1 with Num>3 is not a contradiction. Independent GDAL/h5py arrays agree for all 58 granules.",
                "remaining_gap": "No deterministic QA-to-Num threshold is specified by the product guide.",
                "disposition": "Keep QA and Num independent; retain cross-tab as descriptive only.",
            },
        },
        "no_production_changes": True,
        "license_terms_accepted": False,
        "network_access_performed": False,
        "evidence": evidence,
    }
    report = """# Scientific release-gate reconciliation â€” 3 December 2026

**Determination: `PARTIALLY_COMPLETE`.** This is a read-only reconciliation of existing evidence, not a new scientific validation campaign. No production indicator, mask, raw HDF5, or license setting was changed.

## Gate dispositions

| Gate | Current disposition | Decision |
|---|---|---|
| Corrected calibration LUT | `OPEN_NOT_CONFIRMED` | CMR reconciliation supports later production dates, but no LUT identifier/flag proves the corrected LUT. |
| Residual snow | `OPEN_NOT_INDEPENDENTLY_VALIDATED` | MOD10CM integrity/recalculation pass; science flag is Not Investigated and correlation decomposition is not validation. |
| Residual dust | `OPEN_NOT_INDEPENDENTLY_VALIDATED` | One-day MAIAC pilot, six best-quality dust-model records, no independent reference series in scanned roots. |
| SNPP vs NOAA-20/21 | `OPEN_NO_OVERLAP_DATA` | Archive is entirely SNPP; NOAA-20 acquisition remains behind user-controlled LAADS license acceptance. |
| Land/Water class 5 | `RESOLVED_SEMANTICS_AND_PARTITION` | Class 5 is Coastal; separate treatment and 29-month reconciliation pass. |
| QA vs Num | `RESOLVED_AS_SEPARATE_FIELDS` | Quality class and observation count are separate; no deterministic mapping is documented. |

## Evidence interpretation

### Calibration

The event-input audit reconciles 92/92 VNP46A1 and 104/104 VNP46A2 producer IDs to CMR, with exact filename/ProductionDateTime matches. All listed inputs inside the documented anomaly windows were produced on or after NASA's 2024-10-10 notice. This is consistent with later reprocessing, but CMR does not expose a LUT identifier or corrected-LUT flag. The local 58 monthly composites also lack LUT-specific attributes and ReprocessingPlanned/ReprocessingActual fields. Therefore the corrected LUT remains unconfirmed; neither a production defect nor a clean bill of health is established.

### Snow

MOD10CM's 29 local granules pass sidecar SHA-256 checks, and raw-HDF recalculation reproduces all 406 governorate-month rows and 29 monthly rows with zero mismatches. That establishes local integrity and reproducibility, not independent science quality. All 29 have `ScienceQualityFlag=Not Investigated`; the metadata's `AutomaticQualityFlag=Passed` is accompanied by an explicit statement that no automatic quality assessment is performed. The MOD10CM/VNP46A3 pooled rank correlation (0.278) collapses to -0.0035 after month adjustment and -0.155 after two-way month/governorate residualization. The comparison is not evidence that residual snow contamination has been validated.

### Dust

The MAIAC MCD19A2 pilot is a single date (2024-08-13). It has 414,899 strict clear-land best-quality AOD records but only six best-quality algorithmic dust-model records. No independent station/reference time series or second aerosol product was identified in the scanned local roots. The algorithmic class is not ground truth, and the AOD range documentation/metadata discrepancy remains open. Do not attribute radiance residuals to dust or apply a correction.

### Platform

All 58 monthly VNP46A3 granules and all 31,038,816 footprint pixels are attributed to Suomi-NPP. No NOAA-20/21 overlap data are present. The NOAA-20 pilot has not passed LAADS license acceptance; no terms were accepted. Cross-platform comparability is therefore untested, not failed. Do not accept terms or acquire data without explicit user approval.

### Resolved semantics

Land/Water class 5 is Coastal, not an unknown category. The 29-month partition and 145 national reconciliation checks have zero errors; the existing separate treatment is correct. QA and Num remain separate product fields; QA=1 with Num>3 is a descriptive cross-tab combination, not a contradiction.

## Closure decision

Keep `PARTIALLY_COMPLETE`. The resolved Class 5 and QA/Num semantic questions can be closed. Calibration LUT provenance, independent dust/snow residual validation, and cross-platform comparability remain open. No snow/dust correction, calibration adjustment, or cross-platform normalization is justified by current evidence. No production outputs were modified.

## Evidence integrity

The accompanying JSON records SHA-256 and size for each source evidence file. The reconciliation is additive and fail-closed: it refuses to overwrite either output if already present.
"""
    publication = write_outputs(results, report)
    print(
        json.dumps(
            {
                "report": str(OUTPUT_MD),
                "json": str(OUTPUT_JSON),
                "checks_passed": sum(checks.values()),
                "checks_total": len(checks),
                "evidence_files": len(evidence),
                "release_status": results["overall_release_status"],
                "publication": publication,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
