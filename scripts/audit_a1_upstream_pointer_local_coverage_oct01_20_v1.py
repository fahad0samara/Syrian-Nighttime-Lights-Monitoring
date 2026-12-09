from __future__ import annotations
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/new_study_2026"
SOURCE = OUT / "A1_UPSTREAM_POINTER_REFERENCE_INVENTORY_OCT01_20_V2.csv"
CSV_OUT = OUT / "A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.csv"
JSON_OUT = OUT / "A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.json"
MD_OUT = OUT / "A1_UPSTREAM_POINTER_LOCAL_COVERAGE_OCT01_20_V1.md"


def main():
    with SOURCE.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("Pointer inventory is empty")
    groups = defaultdict(list)
    for row in rows:
        groups[(row["attribute"], row["family"])].append(row)
    summary = []
    for (attr, fam), group in sorted(groups.items()):
        unique = {r["referenced_file"]: r for r in group}
        present = {n for n, r in unique.items() if r["local_present"] == "True"}
        missing = sorted(set(unique) - present)
        summary.append(
            {
                "attribute": attr,
                "family": fam,
                "references": len(group),
                "unique_referenced_files": len(unique),
                "unique_local_files": len(present),
                "unique_missing_files": len(missing),
                "local_coverage_pct": round(100 * len(present) / len(unique), 3),
                "a1_dates": sorted({r["a1_date_doy"] for r in group}),
                "missing_filenames": missing,
            }
        )
    daily = []
    for day in sorted({r["a1_date_doy"] for r in rows}):
        dayrows = [r for r in rows if r["a1_date_doy"] == day]
        fams = defaultdict(dict)
        for r in dayrows:
            fams[(r["attribute"], r["family"])][r["referenced_file"]] = (
                r["local_present"] == "True"
            )
        for (attr, fam), files in sorted(fams.items()):
            n = sum(files.values())
            daily.append(
                {
                    "a1_date_doy": day,
                    "attribute": attr,
                    "family": fam,
                    "unique_referenced_files": len(files),
                    "unique_local_files": n,
                    "unique_missing_files": len(files) - n,
                }
            )
    payload = {
        "audit": "Exact-filename local coverage of A1 upstream pointer references",
        "source_inventory": str(SOURCE.relative_to(ROOT)).replace("\\", "/"),
        "a1_files": len({r["a1_file"] for r in rows}),
        "a1_dates": sorted({r["a1_date_doy"] for r in rows}),
        "reference_rows": len(rows),
        "unique_referenced_files_across_all_families": len(
            {r["referenced_file"] for r in rows}
        ),
        "summary": summary,
        "daily_summary": daily,
        "interpretation": [
            "Local presence is an exact filename match under data/raw/new_study_2026; it is not proof of successful production use.",
            "Missing means absent from this October study raw-data tree, not necessarily absent from NASA or another archive.",
            "The 17/17 geolocation integrity result applies only to the 17 acquired geolocation files; it is not complete coverage of all A1 pointer-referenced geolocation granules.",
            "The 13 public CLDMSK comparison files are independent products and do not replace A1-declared VNP35_L2/VJ135_L2 inputs.",
        ],
    }
    fields = [
        "a1_date_doy",
        "attribute",
        "family",
        "unique_referenced_files",
        "unique_local_files",
        "unique_missing_files",
    ]
    with CSV_OUT.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(daily)
    JSON_OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# A1 upstream pointer local-coverage audit — 1–20 October 2026",
        "",
        f"- A1 granules: **{payload['a1_files']}** across **{len(payload['a1_dates'])} acquisition dates**.",
        f"- Pointer rows: **{payload['reference_rows']}**; unique filenames across families: **{payload['unique_referenced_files_across_all_families']}**.",
        "- Matching rule: exact basename lookup within data/raw/new_study_2026.",
        "",
        "| Pointer attribute | Product family | Unique references | Local exact matches | Missing locally | Coverage |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for x in summary:
        lines.append(
            f"| {x['attribute']} | {x['family']} | {x['unique_referenced_files']} | {x['unique_local_files']} | {x['unique_missing_files']} | {x['local_coverage_pct']:.1f}% |"
        )
    lines += (
        ["", "## Interpretation and boundaries", ""]
        + [f"- {x}" for x in payload["interpretation"]]
        + [
            "",
            "Daily product-family counts are retained in the companion CSV. This is an acquisition-coverage audit, not a scientific attribution result.",
            "",
            "Reproduction script: scripts/audit_a1_upstream_pointer_local_coverage_oct01_20_v1.py.",
        ]
    )
    MD_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "a1_files": payload["a1_files"],
                "dates": len(payload["a1_dates"]),
                "pointer_rows": payload["reference_rows"],
                "families": len(summary),
                "family_coverage": [
                    {
                        k: x[k]
                        for k in (
                            "family",
                            "unique_referenced_files",
                            "unique_local_files",
                            "unique_missing_files",
                            "local_coverage_pct",
                        )
                    }
                    for x in summary
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
