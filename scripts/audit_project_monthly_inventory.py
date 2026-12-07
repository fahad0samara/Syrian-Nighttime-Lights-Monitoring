from pathlib import Path
from datetime import datetime, timedelta
import re
import csv
import json

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
try:
    from .safe_audit_outputs import ensure_outputs_absent
except ImportError:  # Direct execution: python scripts/<audit>.py
    from safe_audit_outputs import ensure_outputs_absent


def main() -> None:
    OUT = ROOT / "data/readiness/project_closure_2026_11"
    ensure_outputs_absent(
        [
            OUT / "monthly_availability_matrix.csv",
            OUT / "processed_file_gaps.csv",
            OUT / "monthly_inventory_summary.json",
        ]
    )
    OUT.mkdir(parents=True, exist_ok=True)
    raw = {}
    for p in RAW.glob("*.h5"):
        m = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.", p.name)
        if not m:
            continue
        year = int(m.group(1))
        doy = int(m.group(2))
        month = (datetime(year, 1, 1) + timedelta(days=doy - 1)).strftime("%Y_%m")
        tile = re.search(r"\.(h2[12]v05)\.", p.name)
        if tile:
            raw.setdefault(month, set()).add(tile.group(1))
    processed = []
    required = [
        "governorates_{m}.gpkg",
        "governorate_land_water_{m}.csv",
        "governorate_metrics_{m}.csv",
        "governorate_quality_{m}.csv",
        "national_land_water_{m}.csv",
        "national_metrics_{m}.csv",
        "national_quality_{m}.csv",
    ]
    for tree in ["spatial_pilot", "viirs"]:
        base = ROOT / "data/processed" / tree
        for d in sorted(base.iterdir()):
            if not d.is_dir() or not re.fullmatch(r"20\d{2}_\d{2}", d.name):
                continue
            missing = [
                f.format(m=d.name)
                for f in required
                if not (d / f.format(m=d.name)).is_file()
            ]
            processed.append(
                {
                    "month": d.name,
                    "tree": tree,
                    "files_present": 7 - len(missing),
                    "files_expected": 7,
                    "missing_files": ";".join(missing),
                }
            )
    months = sorted(set(raw) | {x["month"] for x in processed})
    matrix = []
    for m in months:
        tiles = sorted(raw.get(m, set()))
        p = [x for x in processed if x["month"] == m]
        matrix.append(
            {
                "month": m,
                "raw_h21v05": int("h21v05" in tiles),
                "raw_h22v05": int("h22v05" in tiles),
                "raw_pair_complete": int({"h21v05", "h22v05"}.issubset(tiles)),
                "processed_trees": ";".join(x["tree"] for x in p),
                "processed_folder_count": len(p),
                "processed_complete_7file_sets": sum(
                    x["files_present"] == 7 for x in p
                ),
                "processed_missing_file_count": sum(7 - x["files_present"] for x in p),
            }
        )
    with (OUT / "monthly_availability_matrix.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        w = csv.DictWriter(f, fieldnames=list(matrix[0]))
        w.writeheader()
        w.writerows(matrix)
    with (OUT / "processed_file_gaps.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "month",
                "tree",
                "files_present",
                "files_expected",
                "missing_files",
            ],
        )
        w.writeheader()
        w.writerows(processed)
    summary = {
        "raw_month_count": len(raw),
        "raw_complete_tile_pairs": sum(
            {"h21v05", "h22v05"}.issubset(v) for v in raw.values()
        ),
        "raw_incomplete_months": {
            k: sorted(v) for k, v in raw.items() if not {"h21v05", "h22v05"}.issubset(v)
        },
        "raw_months": sorted(raw),
        "processed_folder_count": len(processed),
        "processed_folder_months": sorted({x["month"] for x in processed}),
        "processed_complete_7file_folders": sum(
            x["files_present"] == 7 for x in processed
        ),
        "processed_incomplete_folders": sum(x["files_present"] < 7 for x in processed),
        "processed_gaps": processed,
        "scope_note": "Seven-file completeness is a closure audit convention; older pilot months may not have been designed to emit national tables.",
    }
    (OUT / "monthly_inventory_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {k: v for k, v in summary.items() if k not in ("processed_gaps",)}, indent=2
        )
    )


if __name__ == "__main__":
    main()
