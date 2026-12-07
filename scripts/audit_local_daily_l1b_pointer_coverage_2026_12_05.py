from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/vnp46_l1b_lut_lineage_sample_audit_2026_12_05.json"
)
EVENT = (
    ROOT
    / "data/readiness/project_closure_2026_11/vnp46a3_lut_event_exposure_reconciliation_2026_12_05_v2/vnp46a3_lut_event_exposure_reconciliation.json"
)
OUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/local_daily_l1b_pointer_coverage_2026_12_05_v2"
)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=False)
    sample = json.loads(SOURCE.read_text(encoding="utf-8-sig"))
    event = json.loads(EVENT.read_text(encoding="utf-8-sig"))
    daily = sample["vnp46a1_a2_samples"]
    l1b = sample["vnp02dnb_l1b_samples"]
    a1 = [r for r in daily if r["product"] == "VNP46A1"]
    a2 = [r for r in daily if r["product"] == "VNP46A2"]
    a1_refs = sum(int(r["vnp02dnb_input_count"]) for r in a1)
    a1_matches = sum(int(r["vnp02dnb_inputs_downloaded"]) for r in a1)
    missing_refs = sum(len(r["vnp02dnb_inputs_not_downloaded"]) for r in a1)
    unique_matched = sorted({x for r in a1 for x in r["vnp02dnb_matched_input_ids"]})
    a1_pge = Counter(r["pge_version"] for r in a1)
    a2_pge = Counter(r["pge_version"] for r in a2)
    l1b_pge = Counter(r["pge_version"] for r in l1b)
    daily_rows = []
    for r in daily:
        daily_rows.append(
            {
                "product": r["product"],
                "date_doy": r["date"],
                "tile": r["tile"],
                "daily_pge_version": r["pge_version"],
                "l1b_inputpointer_count": r["vnp02dnb_input_count"],
                "local_l1b_matches": r["vnp02dnb_inputs_downloaded"],
                "unavailable_l1b_references": len(r["vnp02dnb_inputs_not_downloaded"]),
                "local_l1b_ids": ";".join(r["vnp02dnb_matched_input_ids"]),
            }
        )
    pointer_rows = []
    for r in a1:
        for name in r["vnp02dnb_input_ids"]:
            matched = name in r["vnp02dnb_matched_input_ids"]
            l1b_row = next((x for x in l1b if x["file"] == name), None)
            pointer_rows.append(
                {
                    "daily_a1_file": r["file"],
                    "daily_date": r["date"],
                    "tile": r["tile"],
                    "daily_pge_version": r["pge_version"],
                    "l1b_input_id": name,
                    "local_file_available": matched,
                    "l1b_pge_version": l1b_row["pge_version"] if l1b_row else None,
                    "l1b_lut_versions": ";".join(l1b_row["lut_versions"])
                    if l1b_row
                    else None,
                    "known_issue_lut_035_present": l1b_row[
                        "contains_known_issue_lut_v3_1_0_35_20240809"
                    ]
                    if l1b_row
                    else None,
                    "later_lut_036_present": l1b_row[
                        "contains_later_lut_v3_1_0_36_20240913"
                    ]
                    if l1b_row
                    else None,
                }
            )
    total_event_refs = int(
        event["direct_lut_sample_limitations"]["daily_vnp46a1_a2_event_input_refs"]
    )
    report = {
        "audit": "Local daily VNP46A1/A2 to VNP02DNB L1B InputPointer coverage",
        "date_utc": datetime.now(timezone.utc).isoformat(),
        "source_sample": str(SOURCE.relative_to(ROOT)),
        "event_window_crosswalk": str(EVENT.relative_to(ROOT)),
        "daily_sample": {
            "total_daily_files": len(daily),
            "vnp46a1_files": len(a1),
            "vnp46a2_files": len(a2),
            "vnp46a1_l1b_inputpointer_references": a1_refs,
            "vnp46a1_l1b_local_pointer_matches": a1_matches,
            "vnp46a1_l1b_unavailable_references": missing_refs,
            "local_pointer_match_pct_within_sample": 100.0 * a1_matches / a1_refs
            if a1_refs
            else None,
            "unique_local_l1b_files": len(unique_matched),
            "vnp46a1_pge_version_counts": dict(sorted(a1_pge.items())),
            "vnp46a2_pge_version_counts": dict(sorted(a2_pge.items())),
            "l1b_pge_version_counts": dict(sorted(l1b_pge.items())),
        },
        "broader_event_window_context": {
            "daily_vnp46a1_a2_event_input_references": total_event_refs,
            "unique_l1b_files_with_direct_local_metadata": len(unique_matched),
            "sampled_l1b_fraction_of_event_window_daily_refs_pct": 100.0
            * len(unique_matched)
            / total_event_refs
            if total_event_refs
            else None,
        },
        "daily_granules": daily_rows,
        "l1b_pointer_crosswalk": pointer_rows,
        "interpretation": [
            "The local daily sample consists of ten VNP46A1 granules across five dates and both tiles, plus two VNP46A2 granules for 2024-10-05.",
            "The ten VNP46A1 granules expose 28 VNP02DNB InputPointer references; eight references match local L1B files (five unique L1B granules), while 20 referenced L1B files are unavailable locally.",
            "The local pointer match rate of 8/28 applies only to these selected daily granules. It must not be presented as coverage of the full 196 daily input references in the monthly event-window crosswalk.",
            "The five unique local L1B files represent 5/196 (2.55%) of the daily event-window references; all other source-L1B LUT provenance remains unobserved in this local sample.",
            "Daily VNP46A1 PGE versions vary between 2.0.14 and 2.0.13, while the two sampled VNP46A2 files report 2.0.5. These daily product PGE versions are distinct from the L1B PGE and do not establish which LUT files were used by unavailable L1B inputs.",
            "The known-issue LUT and later LUT observations remain limited to the five locally available L1B source granules. The later .36 LUT is not authoritatively confirmed as the issue-871 correction.",
        ],
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
        "downloads": False,
        "license_terms_accepted": False,
        "gate_disposition": "OPEN_L1B_LUT_PROVENANCE_COVERAGE_INCOMPLETE",
        "release_status": "PARTIALLY_COMPLETE",
    }
    (OUT / "local_daily_l1b_pointer_coverage.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    for filename, rows in (
        ("daily_granules.csv", daily_rows),
        ("l1b_pointer_crosswalk.csv", pointer_rows),
    ):
        with (OUT / filename).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    lines = [
        "# Local daily L1B InputPointer coverage",
        "",
        f"Generated: {report['date_utc']}",
        "",
        f"Daily files: {len(daily)} (A1={len(a1)}, A2={len(a2)}).",
        f"VNP46A1 L1B pointers: {a1_refs}; local matches: {a1_matches}; unavailable: {missing_refs}.",
        f"Local pointer match rate in this sample: {report['daily_sample']['local_pointer_match_pct_within_sample']:.2f}%.",
        f"Unique local L1B granules: {len(unique_matched)} of {total_event_refs} broader event-window daily references (2.55%).",
        "",
        "This is sample coverage only, not a full daily L1B lineage crosswalk. No raw or production files were modified.",
        "",
        f"Gate: {report['gate_disposition']}",
    ]
    (OUT / "local_daily_l1b_pointer_coverage.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "output_dir": str(OUT.relative_to(ROOT)),
                "daily_files": len(daily),
                "a1_refs": a1_refs,
                "local_matches": a1_matches,
                "unavailable": missing_refs,
                "unique_l1b": len(unique_matched),
                "sample_match_pct": report["daily_sample"][
                    "local_pointer_match_pct_within_sample"
                ],
                "broader_event_refs": total_event_refs,
                "unique_l1b_fraction_pct": report["broader_event_window_context"][
                    "sampled_l1b_fraction_of_event_window_daily_refs_pct"
                ],
                "a1_pge": dict(a1_pge),
                "a2_pge": dict(a2_pge),
                "l1b_pge": dict(l1b_pge),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
