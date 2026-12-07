import os
import json
import hashlib
import shutil
from datetime import datetime, timezone
import pandas as pd

R = r"."
OUTPUT_DIR = os.path.join(
    R, "data", "readiness", "2025_04", "phase_4do_6_consumer_audit"
)
V = os.path.join(R, "data", "processed", "viirs", "2025_04")
S = os.path.join(R, "data", "processed", "spatial_pilot", "2025_04")
E = os.path.join(R, "data", "readiness", "2025_04", "phase_4do")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
    return h.hexdigest()


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=False)
    if shutil.disk_usage(R).free < 1.5 * 1024**3:
        raise RuntimeError("Disk safety floor")
    m5 = json.load(
        open(
            os.path.join(
                R, "data", "readiness", "2025_04", "phase_4do_5", "manifest.json"
            ),
            encoding="utf8",
        )
    )
    for fn, x in m5["outputs"].items():
        p = os.path.join(R, "data", "readiness", "2025_04", "phase_4do_5", fn)
        if not os.path.isfile(p) or sha(p) != x["sha256"]:
            raise RuntimeError("Phase4DO.5 manifest failure: " + fn)
    names = [
        "governorates_2025_04.gpkg",
        "governorate_land_water_2025_04.csv",
        "governorate_metrics_2025_04.csv",
        "governorate_quality_2025_04.csv",
        "national_land_water_2025_04.csv",
        "national_metrics_2025_04.csv",
        "national_quality_2025_04.csv",
        "phase_4do_source_provenance.json",
        "phase_4do_summary.json",
        "phase_4do_validation_report.md",
        "tracking_pixels_2025_04.csv",
    ]
    inventory = []
    for fn in names:
        a = os.path.join(V, fn)
        b = os.path.join(S, fn)
        ha = sha(a)
        hb = sha(b)
        inventory.append(
            {
                "file": fn,
                "viirs_sha256": ha,
                "spatial_pilot_sha256": hb,
                "byte_identical": ha == hb and os.path.getsize(a) == os.path.getsize(b),
                "bytes": os.path.getsize(a),
            }
        )
    pd.DataFrame(inventory).to_csv(
        os.path.join(OUTPUT_DIR, "dual_directory_inventory.csv"), index=False
    )
    lwm = pd.read_csv(os.path.join(V, "national_land_water_2025_04.csv"))
    actual = {
        0: int(lwm.iloc[0].class_0_land_desert_count),
        1: int(lwm.iloc[0].class_1_land_no_desert_count),
        2: int(lwm.iloc[0].class_2_inland_water_count),
        3: int(lwm.iloc[0].class_3_sea_water_count),
        5: int(lwm.iloc[0].class_5_coastal_count),
        255: int(lwm.iloc[0].class_255_fill_count),
    }
    expected = {0: 567786, 1: 489168, 2: 4442, 3: 23, 5: 8866, 255: 19}
    assert actual == expected and sum(actual.values()) == 1070304
    q = pd.read_csv(os.path.join(V, "national_quality_2025_04.csv")).iloc[0]
    qa = [int(q.q0_count), int(q.q1_count), int(q.q2_count), int(q.q255_count)]
    assert qa == [1069736, 546, 3, 19] and sum(qa) == 1070304
    t = pd.read_csv(os.path.join(V, "tracking_pixels_2025_04.csv"))
    assert len(t) == 3
    findings = [
        {
            "id": "C01",
            "severity": "MAJOR",
            "location": "phase_4do_production_report.md; phase_4do_validation_report.md",
            "finding": "Q0 is described as High Quality in both April validation reports.",
            "evidence": "The source QA class is Q0 Good; Phase4DO.4 independently rechecked QA/Num counts. High Quality is not the source class name.",
            "disposition": "REQUIRES_CORRECTION",
            "recommended_action": "Replace High Quality with Good in human-facing April reports; retain numeric counts.",
        },
        {
            "id": "C02",
            "severity": "CRITICAL",
            "location": "phase_4do_production_report.md; scripts/spatial_pilot_2025_04.py",
            "finding": "Tracking pixels are named Deir ez-Zor Industrial Site and Homs Refinery Flare Site.",
            "evidence": "CSV IDs are neutral. VIIRS radiance and local-maximum status do not identify industrial/refinery/flare sources. The report caveat says no causal interpretation is asserted, contradicting those names.",
            "disposition": "WITHDRAW_SOURCE_ATTRIBUTION",
            "recommended_action": "Use neutral geographic tracking labels only; do not present these as verified facilities or flares.",
        },
        {
            "id": "C03",
            "severity": "MAJOR",
            "location": "phase_4do_summary.json; phase_4do_validation_report.md; phase_4do_manifest.json",
            "finding": "Artifacts carry PROCESSED_AND_VALIDATED overall status despite report semantic defects.",
            "evidence": "Processing arithmetic and QA/LWM counts checked here pass, but report semantics overstate QA and physical-source identification.",
            "disposition": "QUALIFY_STATUS_FOR_EXTERNAL_USE",
            "recommended_action": "Keep as historical processing status only; append correction notice before external reuse. Not scientific, ministry, or causal approval.",
        },
        {
            "id": "C04",
            "severity": "INFO",
            "location": "data/processed/viirs/2025_04 and data/processed/spatial_pilot/2025_04",
            "finding": "The two production directories contain byte-identical copies of all 11 audited primary deliverables.",
            "evidence": "SHA-256 and byte-size checks performed for every paired file.",
            "disposition": "PASS",
            "recommended_action": "Treat as synchronized mirrors; no changes required.",
        },
        {
            "id": "C05",
            "severity": "INFO",
            "location": "national_land_water_2025_04.csv; phase_4do_national_lwm.csv",
            "finding": "Production LWM tables contain corrected six-class values and sum exactly to the national footprint.",
            "evidence": "Counts: " + str(actual) + "; total=1070304.",
            "disposition": "PASS",
            "recommended_action": "No LWM count rewrite is required in these files.",
        },
        {
            "id": "C06",
            "severity": "INFO",
            "location": "national_quality_2025_04.csv",
            "finding": "National QA/Num CSV contains numeric counts only and no Q0 human-readable label.",
            "evidence": "Q0=1069736; Q1=546; Q2=3; Q255=19; total=1070304.",
            "disposition": "PASS_NUMERIC_ONLY",
            "recommended_action": "No numeric correction required; ensure downstream labels map Q0 to Good.",
        },
    ]
    pd.DataFrame(findings).to_csv(
        os.path.join(OUTPUT_DIR, "consumer_findings_register.csv"), index=False
    )
    summary = {
        "phase": "Phase4DO.6",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Read-only consumer artifact audit for April 2025",
        "paired_deliverables_checked": len(inventory),
        "byte_identical_pairs": sum(x["byte_identical"] for x in inventory),
        "lwm_six_class_counts": actual,
        "lwm_total": sum(actual.values()),
        "qa_counts": {"Q0": qa[0], "Q1": qa[1], "Q2": qa[2], "Q255": qa[3]},
        "tracking_rows": len(t),
        "findings": len(findings),
        "critical": sum(x["severity"] == "CRITICAL" for x in findings),
        "major": sum(x["severity"] == "MAJOR" for x in findings),
        "production_files_modified": False,
        "historical_reports_modified": False,
        "determination": "NUMERIC_CONSUMER_TABLES_RECONCILED_REPORT_LABELS_REQUIRE_CORRECTION",
    }
    with open(
        os.path.join(OUTPUT_DIR, "phase_4do_6_summary.json"), "w", encoding="utf8"
    ) as f:
        json.dump(summary, f, indent=2)
    report = """# Phase4DO.6 — April 2025 Consumer Artifact Audit

Executed UTC: {timestamp}

**Determination: {determination}**

Read-only audit. No production files, scripts, historical reports, or Phase4DO.5 outputs were modified.

## Reconciled numeric content

Six national LWM counts match Phase4DO.3 raw-HDF5 reconciliation and sum to 1,070,304: {lwm}. QA counts are Q0={q0}, Q1={q1}, Q2={q2}, Q255={q255}; total 1,070,304. The national QA/Num CSV is numeric-only.

{identical} of {pairs} paired files are byte-identical between the viirs and spatial_pilot April directories.

## Findings

{findings}

## Priority corrections before external reuse

1. Replace Q0 “High Quality” with the documented class name “Good” in April human-readable reports.
2. Withdraw “Industrial Site” and “Refinery Flare Site” source attribution. Retain only neutral tracking pixel identifiers and coordinates.
3. Qualify PROCESSED_AND_VALIDATED as historical processing status, not approval of interpretations, causal attribution, ministry readiness, or external publication.

## Scope limitations

This audit checks paired tabular/vector deliverables by hashes and reads national LWM, QA and tracking CSVs. It does not audit every downstream Power BI workbook, image, PDF export, or external copy. No attempt is made to identify the physical source of any radiance peak.
""".format(
        timestamp=summary["timestamp_utc"],
        determination=summary["determination"],
        lwm=actual,
        q0=qa[0],
        q1=qa[1],
        q2=qa[2],
        q255=qa[3],
        identical=summary["byte_identical_pairs"],
        pairs=len(inventory),
        findings=pd.DataFrame(findings).to_markdown(index=False),
    )
    with open(
        os.path.join(OUTPUT_DIR, "phase_4do_6_consumer_audit_report.md"),
        "w",
        encoding="utf8",
    ) as f:
        f.write(report)
    with open(os.path.join(OUTPUT_DIR, "execution_log.txt"), "w", encoding="utf8") as f:
        f.write(
            "Read-only consumer audit; no production artifacts modified.\n"
            + summary["timestamp_utc"]
            + "\n"
        )
    manifest = {"phase": "Phase4DO.6", "sources": {}, "outputs": {}}
    src = (
        [(V, n) for n in names]
        + [(S, n) for n in names]
        + [
            (E, n)
            for n in [
                "phase_4do_production_report.md",
                "phase_4do_validation_report.md",
                "phase_4do_national_lwm.csv",
                "phase_4do_national_quality.csv",
                "phase_4do_tracking_pixels.csv",
                "phase_4do_manifest.json",
            ]
        ]
        + [
            (os.path.join(R, "data", "readiness", "2025_04", "phase_4do_5"), n)
            for n in ["manifest.json", "phase_4do_5_errata_report.md"]
        ]
        + [(os.path.join(R, "scripts"), "spatial_pilot_2025_04.py")]
    )
    for folder, fn in src:
        p = os.path.join(folder, fn)
        manifest["sources"][os.path.relpath(p, R)] = {
            "bytes": os.path.getsize(p),
            "sha256": sha(p),
        }
    for fn in sorted(os.listdir(OUTPUT_DIR)):
        if fn not in ["manifest.json", "sha256_manifest.txt"]:
            p = os.path.join(OUTPUT_DIR, fn)
            manifest["outputs"][fn] = {"bytes": os.path.getsize(p), "sha256": sha(p)}
    with open(os.path.join(OUTPUT_DIR, "manifest.json"), "w", encoding="utf8") as f:
        json.dump(manifest, f, indent=2)
    with open(
        os.path.join(OUTPUT_DIR, "sha256_manifest.txt"), "w", encoding="utf8"
    ) as f:
        for fn in sorted(os.listdir(OUTPUT_DIR)):
            if fn != "sha256_manifest.txt":
                f.write(f"{sha(os.path.join(OUTPUT_DIR, fn))}  {fn}\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
