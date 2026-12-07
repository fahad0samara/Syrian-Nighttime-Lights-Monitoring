import os
import json
import hashlib
import shutil
from datetime import datetime, timezone
import pandas as pd

R = r"."
OUTPUT_DIR = os.path.join(R, "data", "readiness", "2025_04", "phase_4do_5")
P = os.path.join(R, "data", "processed", "spatial_pilot", "2025_04")
A = os.path.join(R, "data", "readiness", "2025_04", "phase_4do_1")
B = os.path.join(R, "data", "readiness", "2025_04", "phase_4do_2")
C = os.path.join(R, "data", "readiness", "2025_04", "phase_4do_3_final")
D = os.path.join(R, "data", "readiness", "2025_04", "phase_4do_4_recheck")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
    return h.hexdigest()


def _build_into(output_dir):
    if shutil.disk_usage(R).free < 1.5 * 1024**3:
        raise RuntimeError("Disk safety floor")
    # Verify upstream phase manifests before deriving errata.
    for folder, mf in [(C, "manifest.json"), (D, "manifest.json")]:
        m = json.load(open(os.path.join(folder, mf), encoding="utf8"))
        for fn, x in m["outputs"].items():
            f = os.path.join(folder, fn)
            if (
                not os.path.isfile(f)
                or sha(f) != x["sha256"]
                or os.path.getsize(f) != x["bytes"]
            ):
                raise RuntimeError("Upstream manifest verification failed: " + fn)
    lwm = pd.read_csv(os.path.join(C, "national_lwm_reconciliation.csv"))
    gov = pd.read_csv(os.path.join(C, "governorate_lwm_reconciliation.csv"))
    rad = pd.read_csv(os.path.join(D, "national_radiance_reconciliation.csv"))
    gr = pd.read_csv(os.path.join(D, "governorate_radiance_reconciliation.csv"))
    qa = pd.read_csv(os.path.join(D, "national_qa_num_reconciliation.csv"))
    track = pd.read_csv(os.path.join(D, "tracking_pixel_reconciliation.csv"))
    old = pd.read_csv(os.path.join(A, "phase_4do_1_lwm_reconciliation.csv"))
    oldfind = pd.read_csv(os.path.join(A, "phase_4do_1_findings_register.csv"))
    oldcross = pd.read_csv(os.path.join(B, "phase_4do_2_cross_document_checks.csv"))
    # Confirm expected upstream row counts / all-PASS recomputations.
    assert len(lwm) == 6 and (lwm["difference"] == 0).all()
    assert len(gov) == 84 and (gov["difference"] == 0).all()
    assert len(rad) == 17 and (rad["status"] == "PASS").all()
    assert len(gr) == 238 and (gr["status"] == "PASS").all()
    assert len(qa) == 11 and (qa["status"] == "PASS").all()
    assert len(track) == 3 and (track["status"] == "PASS").all()
    # Errata mapping preserves original status, then supersedes unsupported conclusions.
    correction = []
    raw = lwm.set_index("class")
    for _, r in old.iterrows():
        k = int(r.lwm_class)
        n = raw.loc[k]
        correction.append(
            {
                "lwm_class": k,
                "class_name": r.class_name,
                "phase4do1_reported_count": int(r.reported_count),
                "phase4do1_audit_count": int(r.audit_count),
                "raw_hdf5_verified_count": int(n.raw_count),
                "production_csv_count": int(n.production_csv_count),
                "phase4do1_diff": int(r["diff"]),
                "phase4do1_status": r.status,
                "corrected_difference": int(n.difference),
                "corrected_status": "PASS" if int(n.difference) == 0 else "FAIL",
                "erratum": "Replace Phase4DO.1 reported/audit counts and withdraw its PASS status where old diff was non-zero.",
            }
        )
    pd.DataFrame(correction).to_csv(
        os.path.join(output_dir, "phase4do1_lwm_errata.csv"), index=False
    )
    # Revised finding disposition; retain non-LWM conclusions only to extent Phase4DO.4 verified them.
    rows = []
    for _, r in oldfind.iterrows():
        fid = r.finding_id
        if fid == "FIND-12":
            status = "SUPERSEDED_BY_PHASE4DO_3"
            detail = "Old Class 5 count 8,994 and LWM reconciliation are invalid. Raw HDF5 and production CSV count is 8,866; interpretation remains PENDING_REVIEW."
        elif fid == "FIND-11":
            status = "RECONFIRMED_BY_PHASE4DO_4"
            detail = "National QA counts and QA×Num cross-tab independently recomputed and match; Q0 label must be Good; Num is observations used in temporal composite."
        elif fid == "FIND-13":
            status = "RECONFIRMED_BY_PHASE4DO_4"
            detail = "Three tracking pixel coordinates, radiance values, QA/Num and strict 3x3 local maxima match raw HDF5. This does not identify physical source."
        elif fid == "FIND-09" or fid == "FIND-10":
            status = "RECONFIRMED_BY_PHASE4DO_4"
            detail = "National and governorate radiance metrics independently recalculated; 17 national and 238 governorate fields pass."
        elif fid == "FIND-18":
            status = "RETAINED_LIMITATION"
            detail = "Causal attribution restriction remains valid; bright pixels cannot establish industrial/economic function."
        elif fid == "FIND-19":
            status = "RETAINED_LIMITATION"
            detail = "PIP >1.0 is a project analytical threshold, not a NASA illumination class."
        elif fid == "FIND-03":
            status = "RETAINED_LIMITATION"
            detail = "CMR catalogue byte-size discrepancy is a source metadata note; raw hashes verified."
        elif fid == "FIND-15":
            status = "RETAINED_LIMITATION"
            detail = "GeoTIFF omission is a deliverable convention; this phase did not reassess the product design choice."
        else:
            status = "NOT_REASSESSED_IN_4DO_3_4"
            detail = "No new conclusion is asserted by Phases 4DO.3/4; retain original evidence only within its original scope."
        rows.append(
            {
                "finding_id": fid,
                "original_severity": r.severity,
                "original_status": r.status,
                "corrected_disposition": status,
                "corrected_note": detail,
            }
        )
    pd.DataFrame(rows).to_csv(
        os.path.join(output_dir, "phase4do1_findings_disposition.csv"), index=False
    )
    # Phase 4DO.2 XCHK-08 is explicitly withdrawn; do not silently reclassify all closure checks.
    xrows = []
    for _, r in oldcross.iterrows():
        status = (
            "WITHDRAWN_INVALID"
            if r.check_id == "XCHK-08"
            else (
                "RECONFIRMED_BY_PHASE4DO_3"
                if r.check_id == "XCHK-09"
                else "NOT_REASSESSED_BY_PHASE4DO_3_4"
            )
        )
        note = (
            "Old four-class distribution omits LWM classes 3 and 255 and uses incorrect counts. Six-class corrected distribution is in Phase4DO.3."
            if r.check_id == "XCHK-08"
            else (
                "Cross-check QA/Num/tracking has been superseded by the direct raw HDF5 reconciliation in Phase4DO.4."
                if r.check_id == "XCHK-09"
                else "This errata phase does not independently repeat this check."
            )
        )
        xrows.append(
            {
                "check_id": r.check_id,
                "original_result": r.check_result,
                "corrected_disposition": status,
                "note": note,
            }
        )
    pd.DataFrame(xrows).to_csv(
        os.path.join(output_dir, "phase4do2_crosscheck_disposition.csv"), index=False
    )
    # Report phase-2's unsupported blanket closure statement; do not claim whole phase is rejected.
    summary = {
        "phase": "Phase4DO.5",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "determination": "CORRECTED_WITH_SCOPE_LIMITATIONS",
        "phase4do1_lwm_rows_corrected": len(correction),
        "phase4do1_findings_disposed": len(rows),
        "phase4do2_crosschecks_disposed": len(xrows),
        "phase4do2_xchk08": "WITHDRAWN_INVALID",
        "production_lwm_classes_verified": 6,
        "governorate_lwm_rows_verified": 84,
        "national_radiance_fields_reverified": 17,
        "governorate_radiance_fields_reverified": 238,
        "qa_num_fields_reverified": 11,
        "tracking_pixels_reverified": 3,
        "upstream_manifests_verified": True,
        "limitations": [
            "This errata does not rewrite or replace historical Phase4DO.1/4DO.2 files.",
            "Phase4DO.3 and 4DO.4 do not independently revalidate every Phase4DO.1 claim such as all source-history and spatial-output checks.",
            "LWM Class 5 interpretation remains PENDING_REVIEW.",
            "This phase is not a ministry-ready determination or endorsement.",
        ],
    }
    with open(
        os.path.join(output_dir, "phase_4do_5_summary.json"), "w", encoding="utf8"
    ) as f:
        json.dump(summary, f, indent=2)
    report = f"""# Phase4DO.5 — April 2025 Audit Errata and Evidence Disposition

Executed UTC: {summary["timestamp_utc"]}

**Determination: CORRECTED_WITH_SCOPE_LIMITATIONS**

This non-destructive errata reconciles Phase4DO.1 and Phase4DO.2 against the independent raw-HDF5 checks in Phase4DO.3 and Phase4DO.4. Historical files remain unchanged.

## Confirmed corrected facts

- All six LWM class counts in the Phase4DO.1 reconciliation were incorrect and had been marked PASS despite non-zero differences.
- Verified national LWM counts from raw HDF5 and production CSV: class 0 = 567,786; class 1 = 489,168; class 2 = 4,442; class 3 = 23; class 5 = 8,866; class 255 = 19. Total = 1,070,304.
- Radiance Fill × LWM Fill: 19/19 overlap; zero cross-mask disagreement.
- All 84 governorate LWM class/code rows pass.
- Phase4DO.2 XCHK-08 is withdrawn: it used four classes only, omitted classes 3 and 255, and cited incorrect values.
- Phase4DO.1 FIND-12 must be corrected: Class 5 is 8,866, not 8,994; semantic interpretation remains PENDING_REVIEW.
- Phase4DO.1 executive summary count mismatch remains a historical document defect: narrative says 4 limitations/15 passes, while register says 5 limitations/14 passes.
- Phase4DO.4 independently reconfirmed 17 national radiance fields, 238 governorate radiance fields, 11 QA/Num fields and 3 tracking points with zero failures.

## Disposition

{pd.DataFrame(rows).to_markdown(index=False)}

## Phase4DO.2 cross-check disposition

{pd.DataFrame(xrows).to_markdown(index=False)}

## LWM class-by-class errata

{pd.DataFrame(correction).to_markdown(index=False)}

## Scope limitations

This errata does not revalidate every Phase4DO.1 assertion concerning historical invariance, all production deliverables, GeoPackage schema, or all source provenance. It does not change the original audit files, does not infer the physical cause of bright pixels, and does not interpret LWM Class 5 beyond PENDING_REVIEW. It is not ministry approval or a ministerial report.
"""
    with open(
        os.path.join(output_dir, "phase_4do_5_errata_report.md"), "w", encoding="utf8"
    ) as f:
        f.write(report)
    with open(os.path.join(output_dir, "execution_log.txt"), "w", encoding="utf8") as f:
        f.write(
            "Read Phase4DO.3/4 manifests, reconciled prior LWM and cross-check claims; no historical or production files modified.\n"
            + summary["timestamp_utc"]
            + "\n"
        )
    manifest = {"phase": "Phase4DO.5", "sources": {}, "outputs": {}}
    for label, folder, files in [
        (
            "production",
            P,
            ["national_land_water_2025_04.csv", "governorate_land_water_2025_04.csv"],
        ),
        (
            "phase4do1",
            A,
            [
                "phase_4do_1_findings_register.csv",
                "phase_4do_1_lwm_reconciliation.csv",
                "phase_4do_1_independent_audit_report.md",
            ],
        ),
        (
            "phase4do2",
            B,
            [
                "phase_4do_2_cross_document_checks.csv",
                "phase_4do_2_evidence_closure_report.md",
            ],
        ),
        (
            "phase4do3",
            C,
            [
                "national_lwm_reconciliation.csv",
                "governorate_lwm_reconciliation.csv",
                "radiance_lwm_crossmask.csv",
                "phase_4do_3_audit_report.md",
            ],
        ),
        (
            "phase4do4",
            D,
            [
                "national_radiance_reconciliation.csv",
                "governorate_radiance_reconciliation.csv",
                "national_qa_num_reconciliation.csv",
                "tracking_pixel_reconciliation.csv",
                "phase_4do_4_audit_report.md",
            ],
        ),
    ]:
        for fn in files:
            p = os.path.join(folder, fn)
            manifest["sources"][label + "/" + fn] = {
                "bytes": os.path.getsize(p),
                "sha256": sha(p),
            }
    for fn in sorted(os.listdir(output_dir)):
        if fn not in ["manifest.json", "sha256_manifest.txt"]:
            p = os.path.join(output_dir, fn)
            manifest["outputs"][fn] = {"bytes": os.path.getsize(p), "sha256": sha(p)}
    with open(os.path.join(output_dir, "manifest.json"), "w", encoding="utf8") as f:
        json.dump(manifest, f, indent=2)
    with open(
        os.path.join(output_dir, "sha256_manifest.txt"), "w", encoding="utf8"
    ) as f:
        for fn in sorted(os.listdir(output_dir)):
            if fn != "sha256_manifest.txt":
                f.write(f"{sha(os.path.join(output_dir, fn))}  {fn}\n")
    print(json.dumps(summary, indent=2))


def main():
    staging_dir = OUTPUT_DIR + ".building"
    if os.path.exists(OUTPUT_DIR):
        raise FileExistsError(
            f"Refusing to overwrite existing Phase4DO.5 outputs: {OUTPUT_DIR}"
        )
    if os.path.exists(staging_dir):
        raise FileExistsError(
            f"Refusing to reuse existing Phase4DO.5 staging directory: {staging_dir}"
        )
    os.makedirs(staging_dir, exist_ok=False)
    try:
        _build_into(staging_dir)
        if os.path.exists(OUTPUT_DIR):
            raise FileExistsError(
                f"Final Phase4DO.5 output appeared during build: {OUTPUT_DIR}"
            )
        os.rename(staging_dir, OUTPUT_DIR)
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise


if __name__ == "__main__":
    main()
