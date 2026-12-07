from pathlib import Path
import csv
import collections
import geopandas as gpd

ROOT = Path("C:\\Users\\fahad\\OneDrive\\Desktop\\Syrian Nighttime Lights Monitoring")
A = ROOT / "data/processed/spatial_pilot"
B = ROOT / "data/processed/viirs"
OUT = ROOT / "data/readiness/project_closure_2026_11"


def main():
    output_path = OUT / "viirs_spatial_pilot_semantic_parity.csv"
    from scripts.safe_audit_outputs import ensure_outputs_absent

    ensure_outputs_absent([output_path])
    records = []
    months = sorted((p.name for p in B.iterdir() if p.is_dir()))
    for m in months:
        for stem in [
            "governorate_metrics",
            "governorate_quality",
            "governorate_land_water",
            "national_metrics",
            "national_quality",
            "national_land_water",
        ]:
            fn = f"{stem}_{m}.csv"
            pa = A / m / fn
            pb = B / m / fn
            if not pa.exists() or not pb.exists():
                records.append(
                    {
                        "month": m,
                        "artifact": fn,
                        "status": "MISSING_PAIR",
                        "detail": f"A={pa.exists()} B={pb.exists()}",
                    }
                )
                continue
            with pa.open(encoding="utf-8-sig", newline="") as f:
                ra = list(csv.DictReader(f))
            with pb.open(encoding="utf-8-sig", newline="") as f:
                rb = list(csv.DictReader(f))
            status = "PASS" if ra == rb else "CONTENT_MISMATCH"
            records.append(
                {
                    "month": m,
                    "artifact": fn,
                    "status": status,
                    "detail": f"rows_A={len(ra)} rows_B={len(rb)}",
                }
            )
        fn = f"governorates_{m}.gpkg"
        pa = A / m / fn
        pb = B / m / fn
        if not pa.exists() or not pb.exists():
            records.append(
                {
                    "month": m,
                    "artifact": fn,
                    "status": "MISSING_PAIR",
                    "detail": f"A={pa.exists()} B={pb.exists()}",
                }
            )
        else:
            ga = gpd.read_file(pa).sort_values("adm1_pcode").reset_index(drop=True)
            gb = gpd.read_file(pb).sort_values("adm1_pcode").reset_index(drop=True)
            same_cols = list(ga.columns) == list(gb.columns)
            attrs = (
                ga.drop(columns="geometry").equals(gb.drop(columns="geometry"))
                if same_cols
                else False
            )
            geom = (
                same_cols
                and len(ga) == len(gb)
                and all(
                    (x.equals_exact(y, 0.0) for x, y in zip(ga.geometry, gb.geometry))
                )
            )
            records.append(
                {
                    "month": m,
                    "artifact": fn,
                    "status": "PASS"
                    if same_cols and attrs and geom
                    else "CONTENT_MISMATCH",
                    "detail": f"columns_match={same_cols};attributes_match={attrs};geometry_exact={geom};rows={len(ga)}/{len(gb)}",
                }
            )
    p = OUT / "viirs_spatial_pilot_semantic_parity.csv"
    with p.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["month", "artifact", "status", "detail"])
        w.writeheader()
        w.writerows(records)
    print(
        "months",
        len(months),
        "artifact comparisons",
        len(records),
        "statuses",
        dict(collections.Counter((r["status"] for r in records))),
    )
    for r in records:
        if r["status"] != "PASS":
            print(r)


if __name__ == "__main__":
    main()
