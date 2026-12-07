from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import h5py

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "rasters"
OUT = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "vnp46a3_reprocessing_metadata_inventory_v1.json"
)
FIELDS = (
    "ReprocessingPlanned",
    "ReprocessingActual",
    "PGEVersion",
    "AlgorithmVersion",
    "ProductionTime",
    "PGE_StartTime",
    "PGE_EndTime",
    "NumberofInputGranules",
    "ScienceQualityFlag",
    "ScienceQualityFlagExplanation",
)


def norm(value):
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if hasattr(value, "tolist"):
        value = value.tolist()
    return value


def main():
    if OUT.exists():
        raise SystemExit(f"Refusing to overwrite existing evidence: {OUT}")
    rows = []
    for path in sorted(RAW.glob("VNP46A3.A*.h5")):
        with h5py.File(path, "r") as h:
            row = {"file": path.name}
            for field in FIELDS:
                row[field] = norm(h.attrs[field]) if field in h.attrs else None
            rows.append(row)
    distributions = {}
    for field in FIELDS:
        distributions[field] = dict(Counter(str(row[field]) for row in rows))
    result = {
        "audit": "Read-only inventory of VNP46A3 monthly reprocessing and quality metadata",
        "granules": len(rows),
        "fields": list(FIELDS),
        "distributions": distributions,
        "records": rows,
        "interpretation": (
            "This inventory reports only metadata actually present in the local monthly granules. "
            "Placeholder text or absent reprocessing fields are not evidence of a corrected LUT. "
            "Daily input granules are not locally acquired; their file-level metadata cannot be inspected here."
        ),
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "output": str(OUT.relative_to(ROOT)),
    }
    OUT.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(
        json.dumps(
            {"granules": len(rows), "distributions": distributions, "output": str(OUT)},
            indent=2,
            default=str,
        )
    )


if __name__ == "__main__":
    main()
