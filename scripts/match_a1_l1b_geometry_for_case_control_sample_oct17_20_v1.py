from __future__ import annotations

import csv
import json
import runpy
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/new_study_2026"
OUT = ROOT / "outputs/new_study_2026"
SAMPLE = OUT / "A1_L1B_CASE_CONTROL_NEAREST_CENTER_SAMPLE_OCT17_20_V1.csv"
CASE_GEOMETRY = OUT / "A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.json"
SCRIPT = ROOT / "scripts/analyze_a1_l1b_source_geometry_fingerprint_oct17_20_v1.py"
CSV_OUT = OUT / "A1_L1B_CASE_CONTROL_GEOMETRY_MATCHES_OCT17_20_V1.csv"
JSON_OUT = OUT / "A1_L1B_CASE_CONTROL_GEOMETRY_MATCHES_OCT17_20_V1.json"


def main() -> None:
    namespace = runpy.run_path(str(SCRIPT))
    process_group = namespace["process_group"]
    index_files = namespace["index_files"]
    a1_index = index_files(RAW / "upstream_a1_daily")
    geo_index = index_files(RAW / "upstream_geolocation_swaths")
    l1b_index = index_files(RAW / "upstream_l1b_dnb_swaths")

    case_payload = json.loads(CASE_GEOMETRY.read_text(encoding="utf-8"))
    case_by_key = {
        (row["a1_file"], int(row["a1_row"]), int(row["a1_col"])): row
        for row in case_payload["rows"]
    }
    with SAMPLE.open(encoding="utf-8-sig", newline="") as stream:
        sample_rows = list(csv.DictReader(stream))

    controls_by_group = defaultdict(list)
    for row in sample_rows:
        if row["case_control"] != "control":
            continue
        key = (row["a1_file"], row["geo_file"], row["l1b_file"])
        controls_by_group[key].append(
            {
                "a1_row": int(row["a1_row"]),
                "a1_col": int(row["a1_col"]),
                "granule_index": int(row["input_pointer_index"]),
            }
        )

    control_matches = {}
    for key, rows in controls_by_group.items():
        results = process_group(*key, rows, a1_index, geo_index, l1b_index)
        for result in results:
            control_matches[(result["a1_file"], result["a1_row"], result["a1_col"])] = (
                result
            )

    output = []
    for row in sample_rows:
        key = (row["a1_file"], int(row["a1_row"]), int(row["a1_col"]))
        if row["case_control"] == "case":
            geometry = case_by_key.get(key)
            if geometry is None:
                raise RuntimeError(f"case missing from geometry fingerprint: {key}")
        else:
            geometry = control_matches.get(key)
            if geometry is None:
                raise RuntimeError(f"control missing geometry result: {key}")
        candidate = geometry.get("geometry_match_candidate") or {}
        output.append(
            {
                **row,
                "geometry_match_count": int(geometry["geometry_match_count"]),
                "geometry_match_unique": bool(geometry["geometry_match_unique"]),
                "geometry_selected_raw_row": candidate.get("raw_row"),
                "geometry_selected_raw_col": candidate.get("raw_col"),
                "geometry_selected_distance_m": candidate.get("distance_m"),
                "geometry_selected_l1b_radiance_nw": candidate.get("l1b_radiance_nw"),
                "geometry_selected_l1b_radiance_zero_floored_nw": candidate.get(
                    "l1b_radiance_zero_floored_nw"
                ),
                "geometry_selected_raw_abs_error_nw": candidate.get(
                    "raw_radiance_abs_error"
                ),
                "geometry_selected_zero_floored_abs_error_nw": candidate.get(
                    "zero_floored_radiance_abs_error"
                ),
                "geometry_max_abs_difference_raw_units": candidate.get(
                    "geometry_max_abs_difference_raw_units"
                ),
            }
        )

    control_rows = [row for row in output if row["case_control"] == "control"]
    case_rows = [row for row in output if row["case_control"] == "case"]
    summary = {
        "cases": len(case_rows),
        "controls": len(control_rows),
        "case_unique_geometry_matches": sum(
            row["geometry_match_unique"] for row in case_rows
        ),
        "control_unique_geometry_matches": sum(
            row["geometry_match_unique"] for row in control_rows
        ),
        "case_zero_floored_radiance_matches_le_1e_4": sum(
            row["geometry_selected_zero_floored_abs_error_nw"] is not None
            and row["geometry_selected_zero_floored_abs_error_nw"] <= 1e-4
            for row in case_rows
        ),
        "control_zero_floored_radiance_matches_le_1e_4": sum(
            row["geometry_selected_zero_floored_abs_error_nw"] is not None
            and row["geometry_selected_zero_floored_abs_error_nw"] <= 1e-4
            for row in control_rows
        ),
        "control_geometry_match_count_distribution": {
            str(n): sum(row["geometry_match_count"] == n for row in control_rows)
            for n in sorted({row["geometry_match_count"] for row in control_rows})
        },
        "method": "Controls are reprocessed with the same eight-field A1-to-L1B geometry fingerprint procedure as cases; nearest-centre residual alone is not treated as source-pixel identity.",
    }
    if len(case_rows) != 452 or len(control_rows) != 452:
        raise RuntimeError(
            f"expected 452 cases and controls, got {len(case_rows)} and {len(control_rows)}"
        )

    fields = list(output[0])
    with CSV_OUT.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(output)
    payload = {
        "period": "2026-10-17_to_2026-10-20",
        "status": "COMPLETED_GEOMETRY_MATCHED_CASE_CONTROL_SAMPLE",
        "summary": summary,
        "rows": output,
        "outputs": {"csv": str(CSV_OUT.relative_to(ROOT))},
    }
    JSON_OUT.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {"status": payload["status"], "summary": summary, "csv": str(CSV_OUT)},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
