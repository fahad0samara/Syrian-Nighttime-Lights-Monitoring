from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/ghcnd_syria_isd_original_synoptic_reconciliation_2026_12_05/ghcnd_isd_original_synoptic_reconciliation_2026_12_05.json"
)
OUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/synop_snow_ice_code_semantics_reconciliation_2026_12_05_v2"
)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=False)
    source = json.loads(SOURCE.read_text(encoding="utf-8-sig"))
    rows = []
    for r in source["records"]:
        group = str(r["SYNOP_4Esss"])
        if len(group) != 5 or group[0] != "4":
            raise ValueError(f"Unexpected 4E-prime sss group: {group}")
        eprime = group[1]
        sss = int(group[2:])
        aj1 = r.get("AJ1_decoded") or {}
        rows.append(
            {
                "station": r["station"],
                "date": r["date"],
                "synop_group_4Eprime_sss": group,
                "wmo_eprime_code": eprime,
                "wmo_eprime_meaning": "Ground predominantly covered by ice (as opposed to snow)"
                if eprime == "0"
                else "Other WMO code-table 0975 class; not decoded by this audit",
                "sss_value_cm": sss,
                "aj1_depth_cm": aj1.get("snow_depth_cm"),
                "aj1_condition_code": aj1.get("condition_code"),
                "aj1_condition_meaning": aj1.get("condition_code_meaning"),
                "aj1_quality_code": aj1.get("snow_depth_quality_code"),
                "aj1_quality_meaning": aj1.get("quality_meaning"),
                "gsod_snow_depth_inches": r.get("GSOD_SNDP_inches"),
                "gsod_depth_mm": r.get("GSOD_converted_mm"),
                "aj1_depth_matches_synop_sss": aj1.get("snow_depth_cm") == sss,
                "aj1_trace_code_conflicts_with_numeric_depth": aj1.get("condition_code")
                == "3"
                and aj1.get("snow_depth_cm", 0) > 0,
                "snow_specific_ground_truth": eprime != "0"
                and not (
                    aj1.get("condition_code") == "3" and aj1.get("snow_depth_cm", 0) > 0
                ),
            }
        )
    if len(rows) != 3:
        raise AssertionError(
            f"Expected three source-traceable records, got {len(rows)}"
        )
    if not all(r["wmo_eprime_code"] == "0" for r in rows):
        raise AssertionError("This audit expects all retained records to use E-prime 0")
    report = {
        "audit": "WMO SYNOP 4E-prime sss and NOAA ISD AJ1 snow/ice code-semantics reconciliation",
        "date_utc": datetime.now(timezone.utc).isoformat(),
        "source_evidence": str(SOURCE.relative_to(ROOT)),
        "record_count": len(rows),
        "records": rows,
        "official_code_semantics": {
            "wmo_group": "4E-prime sss",
            "wmo_inclusion_rule": "Group is included only when ground snow or ice cover is present.",
            "wmo_eprime_table": "Code Table 0975; E-prime 0 means ground predominantly covered by ice (as opposed to snow).",
            "wmo_sss": "Snow depth or thickness of ice cover, in centimetres.",
            "noaa_isd_aj1": "Snow-depth dimension (cm), snow-depth condition code, quality code, equivalent-water depth and related codes.",
            "noaa_aj1_condition_3": "Trace.",
            "noaa_aj1_quality_1": "Passed all quality control checks.",
        },
        "reconciliation": {
            "synop_eprime_zero_records": sum(r["wmo_eprime_code"] == "0" for r in rows),
            "numeric_depths_cm": [r["sss_value_cm"] for r in rows],
            "aj1_trace_condition_records_with_positive_depth": sum(
                r["aj1_trace_code_conflicts_with_numeric_depth"] for r in rows
            ),
            "aj1_depth_matches_synop_sss": all(
                r["aj1_depth_matches_synop_sss"] for r in rows
            ),
            "interpretation": "The raw SYNOP groups support a measured snow-or-ice depth value, but E-prime 0 classifies the surface as predominantly ice, not snow. The separate ISD AJ1 fields report condition code 3 (Trace) alongside positive 39/87 cm numeric depths and QC=1, which is internally contradictory. GSOD depth values are close to the same numeric depths but are derivative/related records, not independent observer confirmation.",
        },
        "sources": [
            {
                "name": "WMO Manual on Codes, Volume II, Region II, regulations 2/12.10.1-2/12.10.4 and Code Table 0975",
                "url": "https://repository.oceanbestpractices.org/bitstream/handle/11329/279/wmo_306-v2-2015_en.pdf?isAllowed=y&sequence=1#page=68",
                "supports": "4E-prime sss is included only when snow/ice cover exists; E-prime code 0 denotes predominantly ice; sss reports snow depth or ice thickness.",
            },
            {
                "name": "NOAA Integrated Surface Database Format Document, AJ1 snow-depth fields",
                "url": "https://noaaisd.blob.core.windows.net/noaa-isd/pub/data/noaa/isd-format-document.pdf#page=21",
                "supports": "AJ1 contains snow-depth dimension in cm, condition code and quality code; condition code 3 means Trace; quality code 1 means passed all QC.",
            },
        ],
        "limitations": [
            "The original national meteorological station logbook or observer form was not obtained.",
            "OGIMET republishes the same SYNOP telegram and is not an independent observation source.",
            "GSOD/ISD/GHCN archives are related or derivative streams and cannot independently validate the observation.",
            "E-prime 0 indicates ice predominance; the numeric sss value is not a snow-only depth.",
            "The AJ1 condition/depth conflict prevents treating the NOAA ISD AJ1 values as validated snow observations.",
        ],
        "decision": "RETAIN_AS_SOURCE_TRACEABLE_BUT_NOT_SNOW_GROUND_TRUTH",
        "independent_snow_validation": "OPEN_NOT_INDEPENDENTLY_VALIDATED",
        "raw_inputs_modified": False,
        "production_outputs_modified": False,
        "downloads": False,
        "license_terms_accepted": False,
        "release_status": "PARTIALLY_COMPLETE",
    }
    (OUT / "synop_snow_ice_code_semantics_reconciliation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lines = [
        "# SYNOP snow/ice code-semantics reconciliation",
        "",
        f"Generated: {report['date_utc']}",
        "",
        f"Source-traceable records: {len(rows)}.",
        "All three records use WMO E-prime code 0: ground predominantly covered by ice, not snow.",
        "The SYNOP sss value is snow depth or thickness of ice cover; it is not a snow-only measurement.",
        "The ISD AJ1 field reports condition code 3 (Trace) with positive 39/87 cm depths and QC=1, an internal contradiction.",
        "GSOD values closely match the numeric depth but are derivative/related records, not independent observer confirmation.",
        "",
        "Decision: retain as source-traceable but not snow ground truth. Independent snow validation remains open.",
        "",
        "Sources:",
        "- WMO Manual on Codes, Volume II, Code Table 0975: https://repository.oceanbestpractices.org/bitstream/handle/11329/279/wmo_306-v2-2015_en.pdf?isAllowed=y&sequence=1#page=68",
        "- NOAA ISD Format Document, AJ1: https://noaaisd.blob.core.windows.net/noaa-isd/pub/data/noaa/isd-format-document.pdf#page=21",
        "",
        "No raw or production files were modified.",
    ]
    (OUT / "synop_snow_ice_code_semantics_reconciliation.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "records": len(rows),
                "eprime_zero": report["reconciliation"]["synop_eprime_zero_records"],
                "aj1_trace_conflicts": report["reconciliation"][
                    "aj1_trace_condition_records_with_positive_depth"
                ],
                "depths_cm": report["reconciliation"]["numeric_depths_cm"],
                "decision": report["decision"],
                "snow_gate": report["independent_snow_validation"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
