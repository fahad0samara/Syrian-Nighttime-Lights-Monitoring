from pathlib import Path
import csv
import json
import re
import h5py
import numpy as np
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/rasters"
OUT = ROOT / "data/readiness/project_closure_2026_11"
CSV_OUT = OUT / "raw_granule_mask_integrity_audit.csv"
JSON_OUT = OUT / "raw_granule_mask_integrity_audit.json"
try:
    from .safe_audit_outputs import ensure_outputs_absent
except ImportError:  # Direct execution: python scripts/<audit>.py
    from safe_audit_outputs import ensure_outputs_absent


def main() -> None:
    ensure_outputs_absent([CSV_OUT, JSON_OUT])
    BASE = "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/"
    records = []
    for path in sorted(RAW.glob("*.h5")):
        if not re.search(r"\.A\d{4}\d{3}\.", path.name):
            continue
        tile_match = re.search(r"\.(h\d{2}v\d{2})\.", path.name)
        date_match = re.search(r"\.A(\d{4})(\d{3})\.", path.name)
        if tile_match is None or date_match is None:
            continue
        with h5py.File(path, "r") as handle:
            radiance = handle[BASE + "AllAngle_Composite_Snow_Free"][:]
            num = handle[BASE + "AllAngle_Composite_Snow_Free_Num"][:]
            qa = handle[BASE + "AllAngle_Composite_Snow_Free_Quality"][:]
            lwm = handle[BASE + "Land_Water_Mask"][:]
        fill = (radiance == np.float32(-999.9)) | (~np.isfinite(radiance))
        valid = ~fill
        rad_fill_count = int(fill.sum())
        qa255_count = int((qa == 255).sum())
        lwm255_count = int((lwm == 255).sum())
        record = {
            "file": path.name,
            "tile": tile_match.group(1),
            "year": int(date_match.group(1)),
            "doy": int(date_match.group(2)),
            "pixels": int(radiance.size),
            "radiance_fill_count": rad_fill_count,
            "qa255_count": qa255_count,
            "lwm255_count": lwm255_count,
            "num_fill_count": int((num == 65535).sum()),
            "negative_nonfill_count": int(((radiance < 0) & valid).sum()),
            "num_fill_on_valid_radiance": int(((num == 65535) & valid).sum()),
            "qa255_on_valid_radiance": int(((qa == 255) & valid).sum()),
            "lwm255_on_valid_radiance": int(((lwm == 255) & valid).sum()),
            "qa255_minus_radiance_fill": qa255_count - rad_fill_count,
            "lwm255_minus_radiance_fill": lwm255_count - rad_fill_count,
        }
        records.append(record)
    checks = []
    for row in records:
        for field in [
            "negative_nonfill_count",
            "num_fill_on_valid_radiance",
            "qa255_on_valid_radiance",
            "lwm255_on_valid_radiance",
            "qa255_minus_radiance_fill",
            "lwm255_minus_radiance_fill",
        ]:
            checks.append(
                {
                    "file": row["file"],
                    "check": field,
                    "value": row[field],
                    "status": "PASS" if row[field] == 0 else "FAIL",
                }
            )
    counts = Counter(item["status"] for item in checks)
    with CSV_OUT.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    summary = {
        "audit": "read_only_raw_granule_mask_integrity",
        "granules_checked": len(records),
        "checks_total": len(checks),
        "status_counts": dict(counts),
        "negative_nonfill_total": sum(r["negative_nonfill_count"] for r in records),
        "num_fill_on_valid_radiance_total": sum(
            r["num_fill_on_valid_radiance"] for r in records
        ),
        "qa255_on_valid_radiance_total": sum(
            r["qa255_on_valid_radiance"] for r in records
        ),
        "lwm255_on_valid_radiance_total": sum(
            r["lwm255_on_valid_radiance"] for r in records
        ),
        "raw_hdf5_modified": False,
        "method": "Read-only scan of the existing 58 HDF5 granules; official radiance fill is exact float32 -999.9; Num fill is 65535; QA fill and LWM fill are 255.",
        "scope_note": "This scans the full two source tiles per granule, including areas outside the Syrian footprint. It verifies mask/value consistency for these local files, not calibration or scientific validity.",
    }
    JSON_OUT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    for item in checks:
        if item["status"] != "PASS":
            print("FAIL", item)
    if counts.get("FAIL", 0):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
