from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import h5py

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "rasters"
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
INPUTS = CLOSURE / "vnp46a3_inputpointer_daily_inputs_v2.csv"
OUT = CLOSURE / "vnp46a3_event_input_production_lineage_v2.json"
MONTHLY_RE = re.compile(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.")

EVENTS = {
    "calibration_anomaly_vnp46a1": (date(2024, 8, 13), date(2024, 9, 28)),
    "calibration_anomaly_vnp46a2": (date(2024, 8, 13), date(2024, 10, 5)),
    "gps_anomaly_sep": (date(2024, 9, 26), date(2024, 9, 27)),
    "gps_anomaly_jul": (date(2024, 7, 9), date(2024, 7, 16)),
    "cdp_reset": (date(2024, 7, 24), date(2024, 7, 29)),
}


def parse_stamp(stamp: str) -> date:
    return datetime.strptime(stamp[:7], "%Y%j").date()


def main():
    if OUT.exists():
        raise SystemExit(f"Refusing to overwrite existing evidence: {OUT}")
    rows = list(csv.DictReader(INPUTS.open(encoding="utf-8-sig", newline="")))
    monthly = []
    for path in sorted(RAW.glob("VNP46A3.A*.h5")):
        match = MONTHLY_RE.search(path.name)
        if not match:
            continue
        month = datetime.strptime(match.group(1) + match.group(2), "%Y%j").strftime(
            "%Y-%m"
        )
        if month not in {r["month"] for r in rows}:
            continue
        with h5py.File(path, "r") as h:
            pointer = h.attrs.get("InputPointer", "")
            if isinstance(pointer, bytes):
                pointer = pointer.decode("utf-8", errors="replace")
            pointer_tokens = [x.strip() for x in str(pointer).split(",") if x.strip()]
            n_attr = h.attrs.get(
                "NumberofInputGranules", h.attrs.get("NumberOfInputGranules")
            )
            if isinstance(n_attr, bytes):
                n_attr = n_attr.decode("utf-8", errors="replace")
            monthly.append(
                {
                    "file": path.name,
                    "month": month,
                    "tile": match.group(3),
                    "number_of_input_granules_attribute": str(n_attr)
                    if n_attr is not None
                    else None,
                    "inputpointer_token_count": len(pointer_tokens),
                    "inputpointer_a1_count": sum(
                        t.startswith("VNP46A1.") for t in pointer_tokens
                    ),
                    "inputpointer_a2_count": sum(
                        t.startswith("VNP46A2.") for t in pointer_tokens
                    ),
                    "numberofinputgranules_matches_vnp46a2_count": (
                        str(n_attr)
                        == str(sum(t.startswith("VNP46A2.") for t in pointer_tokens))
                    ),
                    "inputpointer_matches_daily_csv": len(pointer_tokens)
                    == sum(r["monthly_granule"] == path.name for r in rows),
                }
            )
    result_events = {}
    for event_name, (start, end) in EVENTS.items():
        selected = [
            r for r in rows if start <= date.fromisoformat(r["input_date"]) <= end
        ]
        by_product = {}
        for product in ("VNP46A1", "VNP46A2"):
            p_rows = [r for r in selected if r["product"] == product]
            prod_dates = Counter(
                parse_stamp(r["input_production_timestamp"]).isoformat() for r in p_rows
            )
            collections = Counter(r["input_collection"] for r in p_rows)
            by_product[product] = {
                "input_records": len(p_rows),
                "unique_input_dates": len({r["input_date"] for r in p_rows}),
                "unique_tiles_months": len({(r["tile"], r["month"]) for r in p_rows}),
                "production_date_distribution": dict(sorted(prod_dates.items())),
                "collection_distribution": dict(sorted(collections.items())),
                "production_before_2024_10_10_count": sum(
                    parse_stamp(r["input_production_timestamp"]) < date(2024, 10, 10)
                    for r in p_rows
                ),
                "production_on_or_after_2024_10_10_count": sum(
                    parse_stamp(r["input_production_timestamp"]) >= date(2024, 10, 10)
                    for r in p_rows
                ),
                "daily_input_filenames": sorted({r["input_granule"] for r in p_rows}),
            }
        result_events[event_name] = {
            "window": [start.isoformat(), end.isoformat()],
            "inputs": by_product,
            "monthly_composites_referencing_window": sorted(
                {r["monthly_granule"] for r in selected}
            ),
            "interpretation": "InputPointer identifies daily product filenames referenced by the monthly granule. Later daily production timestamps establish later file production, not by themselves corrected LUT lineage or pixel-level impact.",
        }
    result = {
        "audit": "Read-only VNP46A3 InputPointer and daily-input production timestamp lineage",
        "monthly_granules": monthly,
        "monthly_granule_count": len(monthly),
        "all_inputpointer_counts_match_daily_csv": all(
            r["inputpointer_matches_daily_csv"] for r in monthly
        ),
        "all_numberofinputgranules_match_vnp46a2_input_counts": all(
            r["numberofinputgranules_matches_vnp46a2_count"] for r in monthly
        ),
        "event_lineage": result_events,
        "limitations": [
            "Daily input production timestamps do not identify the calibration LUT version used.",
            "No ReprocessingActual or corrected-LUT provenance was inferred from filename timestamps.",
            "InputPointer records product-level lineage, not pixel-level Syria impact.",
            "This audit does not establish whether absent dates represent missing retrievals, unavailable granules, or a product-specific processing rule.",
            "No raw HDF5, monthly production raster, or existing evidence file was modified.",
        ],
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "existing_evidence_overwritten": False,
        "output": str(OUT.relative_to(ROOT)),
    }
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "monthly_granules": len(monthly),
                "inputpointer_counts_match_daily_csv": result[
                    "all_inputpointer_counts_match_daily_csv"
                ],
                "numberofinputgranules_matches_vnp46a2_count": result[
                    "all_numberofinputgranules_match_vnp46a2_input_counts"
                ],
                "events": {
                    k: {p: v["input_records"] for p, v in item["inputs"].items()}
                    for k, item in result_events.items()
                },
                "output": str(OUT),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
