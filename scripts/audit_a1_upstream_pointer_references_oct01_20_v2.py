from __future__ import annotations
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import h5py

ROOT = Path(__file__).resolve().parents[1]
A1 = ROOT / "data/raw/new_study_2026/upstream_a1_daily"
RAW = ROOT / "data/raw/new_study_2026"
OUT = ROOT / "outputs/new_study_2026"
ATTRS = (
    "InputPointer",
    "InputPointer_CM",
    "InputPointer_L2G_PNTR",
    "InputPointer_L2G_DNB",
    "InputPointer_L2G_Ang",
)


def split_pointer_names(attribute: str, value: bytes | str) -> list[str]:
    """Decode A1 provenance attributes using their distinct delimiters."""
    decoded = value.decode(errors="replace") if isinstance(value, bytes) else str(value)
    delimiter = "," if attribute == "InputPointer" else ":"
    return [
        item.strip().split("/")[-1] for item in decoded.split(delimiter) if item.strip()
    ]


def main():
    local = {p.name: p for p in RAW.rglob("*") if p.is_file()}
    rows = []
    for f in sorted(A1.rglob("*.h5")):
        with h5py.File(f, "r") as h:
            for attr in ATTRS:
                raw = h.attrs.get(attr, b"")
                for name in split_pointer_names(attr, raw):
                    if not name:
                        continue
                    path = local.get(name)
                    rows.append(
                        {
                            "a1_file": f.name,
                            "a1_date_doy": f.name.split(".")[1],
                            "attribute": attr,
                            "referenced_file": name,
                            "family": name.split(".")[0],
                            "local_present": bool(path),
                            "local_path": str(path.relative_to(ROOT)) if path else "",
                        }
                    )
    out = OUT / "A1_UPSTREAM_POINTER_REFERENCE_INVENTORY_OCT01_20_V2.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as s:
        w = csv.DictWriter(s, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    summary = []
    groups = defaultdict(list)
    for r in rows:
        groups[(r["attribute"], r["family"])].append(r)
    for (attr, fam), rs in sorted(groups.items()):
        names = {r["referenced_file"] for r in rs}
        summary.append(
            {
                "attribute": attr,
                "family": fam,
                "references": len(rs),
                "unique_files": len(names),
                "unique_local_present": sum(n in local for n in names),
                "unique_missing": sum(n not in local for n in names),
                "a1_days": len({r["a1_date_doy"] for r in rs}),
            }
        )
    payload = {
        "version": 2,
        "parser_note": "InputPointer is comma-delimited; other InputPointer_* attributes are colon-delimited.",
        "a1_files": len(list(A1.rglob("*.h5"))),
        "reference_rows": len(rows),
        "unique_referenced_files": len({r["referenced_file"] for r in rows}),
        "summary": summary,
        "csv_sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
    }
    (OUT / "A1_UPSTREAM_POINTER_REFERENCE_INVENTORY_OCT01_20_V2.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
