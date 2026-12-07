from pathlib import Path
import csv
import json
import re
import sqlite3

ROOT = Path(r".")
OUT = ROOT / "data/readiness/project_closure_2026_11"


def main():
    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent
    ensure_outputs_absent(
        (
            OUT / "monthly_csv_structural_audit.csv",
            OUT / "monthly_gpkg_integrity_audit.csv",
        )
    )

    base = ROOT / "data/processed/spatial_pilot"
    checks = []
    for d in sorted(base.iterdir()):
        if not d.is_dir() or not re.fullmatch(r"20\d{2}_\d{2}", d.name):
            continue
        m = d.name
        for stem in [
            "governorate_metrics",
            "governorate_quality",
            "governorate_land_water",
            "national_metrics",
            "national_quality",
            "national_land_water",
        ]:
            p = d / f"{stem}_{m}.csv"
            if not p.exists():
                continue
            try:
                with p.open(encoding="utf-8-sig", newline="") as f:
                    reader = csv.DictReader(f)
                    rows = list(reader)
                    cols = reader.fieldnames or []
                keycols = [
                    c
                    for c in cols
                    if c.lower()
                    in (
                        "governorate_code",
                        "adm1_code",
                        "code",
                        "metric",
                        "indicator",
                        "qa_value",
                        "land_water_class",
                    )
                ]
                keys = (
                    [tuple(r.get(c, "") for c in keycols) for r in rows]
                    if keycols
                    else []
                )
                checks.append(
                    {
                        "month": m,
                        "file": p.name,
                        "rows": len(rows),
                        "columns": len(cols),
                        "duplicate_key_rows": len(keys) - len(set(keys))
                        if keys
                        else "",
                        "empty_cells": sum(
                            1
                            for r in rows
                            for v in r.values()
                            if v is None or str(v).strip() == ""
                        ),
                        "parse": "OK",
                    }
                )
            except Exception as e:
                checks.append(
                    {
                        "month": m,
                        "file": p.name,
                        "rows": "",
                        "columns": "",
                        "duplicate_key_rows": "",
                        "empty_cells": "",
                        "parse": f"ERROR:{type(e).__name__}:{e}",
                    }
                )
    # GPKG basic integrity and layer feature count
    gp = []
    for d in sorted(base.iterdir()):
        if not d.is_dir() or not re.fullmatch(r"20\d{2}_\d{2}", d.name):
            continue
        p = d / f"governorates_{d.name}.gpkg"
        if not p.exists():
            continue
        try:
            con = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
            integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
            layers = con.execute(
                "SELECT table_name,data_type,srs_id FROM gpkg_contents"
            ).fetchall()
            counts = []
            for name, typ, srs in layers:
                if typ == "features":
                    n = con.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
                    counts.append({"layer": name, "features": n, "srs_id": srs})
            con.close()
            gp.append(
                {"month": d.name, "integrity": integrity, "layers": json.dumps(counts)}
            )
        except Exception as e:
            gp.append(
                {
                    "month": d.name,
                    "integrity": f"ERROR:{type(e).__name__}:{e}",
                    "layers": "",
                }
            )
    for name, rows in [
        ("monthly_csv_structural_audit.csv", checks),
        ("monthly_gpkg_integrity_audit.csv", gp),
    ]:
        if rows:
            with (OUT / name).open("w", newline="", encoding="utf-8-sig") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
    print(
        "CSV files checked",
        len(checks),
        "parse errors",
        sum(str(x["parse"]).startswith("ERROR") for x in checks),
    )
    print(
        "GPKG checked",
        len(gp),
        "integrity errors",
        sum(x["integrity"] != "ok" for x in gp),
    )
    for x in gp:
        print("GPKG", x["month"], x["integrity"], x["layers"])


if __name__ == "__main__":
    main()
