from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/new_study_2026"
SOURCE = OUT / "A1_UPSTREAM_POINTER_REFERENCE_INVENTORY_OCT01_20_V2.csv"
CSV_OUT = OUT / "A1_POINTER_COVERAGE_BY_DAY_AND_FAMILY_OCT01_20_V1.csv"
JSON_OUT = OUT / "A1_POINTER_COVERAGE_BY_DAY_AND_FAMILY_OCT01_20_V1.json"
MD_OUT = OUT / "A1_POINTER_COVERAGE_BY_DAY_AND_FAMILY_OCT01_20_V1.md"


def main() -> None:
    with SOURCE.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))

    groups = defaultdict(lambda: {"all": set(), "local": set()})
    global_groups = defaultdict(lambda: {"all": set(), "local": set()})
    for row in rows:
        day, family, attribute = row["a1_date_doy"], row["family"], row["attribute"]
        name = row["referenced_file"]
        groups[(day, attribute, family)]["all"].add(name)
        global_groups[(attribute, family)]["all"].add(name)
        if row["local_present"].lower() == "true":
            groups[(day, attribute, family)]["local"].add(name)
            global_groups[(attribute, family)]["local"].add(name)

    daily_rows = []
    for (day, attribute, family), files in sorted(groups.items()):
        total, local = len(files["all"]), len(files["local"])
        daily_rows.append(
            {
                "a1_date_doy": day,
                "attribute": attribute,
                "family": family,
                "unique_referenced_files": total,
                "unique_local_present": local,
                "unique_missing_local": total - local,
                "local_coverage_pct": round(100 * local / total, 2) if total else 0,
            }
        )

    global_rows = []
    for (attribute, family), files in sorted(global_groups.items()):
        total, local = len(files["all"]), len(files["local"])
        days = {day for day, attr, fam in groups if attr == attribute and fam == family}
        global_rows.append(
            {
                "attribute": attribute,
                "family": family,
                "unique_referenced_files": total,
                "unique_local_present": local,
                "unique_missing_local": total - local,
                "local_coverage_pct": round(100 * local / total, 2) if total else 0,
                "a1_days_referenced": len(days),
            }
        )

    with CSV_OUT.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(daily_rows[0]))
        writer.writeheader()
        writer.writerows(daily_rows)

    payload = {
        "version": 1,
        "source_inventory": SOURCE.name,
        "scope": "48 A1 granules across acquisition days 2026-10-01 to 2026-10-08 and 2026-10-17 to 2026-10-20",
        "method": "Exact referenced basename matching against the local new_study_2026 raw-data tree, as recorded in source inventory V2.",
        "a1_granules": len({row["a1_file"] for row in rows}),
        "reference_rows": len(rows),
        "daily_family_rows": daily_rows,
        "global_family_summary": global_rows,
        "limitations": [
            "A pointer is provenance evidence, not proof that every referenced granule contributed pixels in Syria.",
            "Local presence is exact basename presence only; this report does not revalidate file contents or checksums.",
            "A missing local file is not classified as publicly downloadable or license-gated without a separate archive-availability check.",
            "NPP_CMN, NPP_PTDN and NPP_DNBN are kept as A1-declared intermediate families; archive availability is not inferred.",
        ],
    }
    JSON_OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# A1 pointer coverage by acquisition day and input family",
        "",
        "**Scope:** 48 A1 granules across 1–8 and 17–20 October 2026.",
        "",
        "This is an exact-name local-presence audit of the A1 pointer inventory. It is not a download-availability report and does not imply every pointer contributed pixels inside Syria.",
        "",
        "## Global coverage",
        "",
        "| Pointer attribute | Input family | Referenced unique files | Present locally | Missing locally | Coverage |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for item in global_rows:
        lines.append(
            f"| {item['attribute']} | {item['family']} | {item['unique_referenced_files']} | "
            f"{item['unique_local_present']} | {item['unique_missing_local']} | {item['local_coverage_pct']:.2f}% |"
        )
    lines += [
        "",
        "## Daily coverage",
        "",
        "| A1 acquisition day (DOY) | Pointer attribute | Family | Referenced | Local | Missing | Coverage |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for item in daily_rows:
        lines.append(
            f"| {item['a1_date_doy']} | {item['attribute']} | {item['family']} | "
            f"{item['unique_referenced_files']} | {item['unique_local_present']} | "
            f"{item['unique_missing_local']} | {item['local_coverage_pct']:.2f}% |"
        )
    lines += [
        "",
        "## Interpretation limits",
        "",
        "- A pointer is provenance evidence, not proof that every referenced granule contributed pixels in Syria.",
        "- Local presence is exact basename presence only; file content and checksums are not revalidated here.",
        "- Missing locally does not mean publicly downloadable or license-gated; archive availability requires a separate check.",
        "- NPP_CMN, NPP_PTDN, and NPP_DNBN remain separately identified intermediate families. Their public archive availability is not inferred.",
        "",
        f"Source CSV SHA-256: {hashlib.sha256(SOURCE.read_bytes()).hexdigest()}",
        "",
    ]
    MD_OUT.write_text("\n".join(lines), encoding="utf-8")
    print(
        json.dumps(
            {
                "daily_rows": len(daily_rows),
                "global_families": len(global_rows),
                "outputs": [str(CSV_OUT), str(JSON_OUT), str(MD_OUT)],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
