from pathlib import Path
from datetime import datetime
import re
import csv
import json
import collections

ROOT = Path(r".")
RAW = ROOT / "data/raw/rasters"
OUT = ROOT / "data/readiness/project_closure_2026_11"
TILES = {"h21v05": (30, 30, 40, 40), "h22v05": (40, 30, 50, 40)}
SHAPE = (2400, 2400)


def main():
    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent
    ensure_outputs_absent(
        (
            OUT / "qa_num_metadata_and_distribution_29_months.csv",
            OUT / "qa_num_metadata_and_distribution_29_months.json",
        )
    )

    import numpy as np
    import h5py
    import geopandas as gpd
    import rasterio.features
    from rasterio.transform import from_bounds

    gdf = gpd.read_file(
        ROOT / "data/processed/boundaries/syria_adm.gpkg", layer="adm1_governorates"
    ).to_crs("EPSG:4326")
    masks = {
        tile: rasterio.features.rasterize(
            [(g, 1) for g in gdf.geometry],
            out_shape=SHAPE,
            transform=from_bounds(*bounds, 2400, 2400),
            all_touched=False,
        ).astype(bool)
        for tile, bounds in TILES.items()
    }
    files = collections.defaultdict(dict)
    for p in RAW.glob("VNP46A3.A*.h5"):
        m = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", p.name)
        if m:
            month = datetime.strptime(m.group(1) + m.group(2), "%Y%j").strftime("%Y-%m")
            files[month][m.group(3)] = p
    rows = []
    metadata_records = []
    for month, pair in sorted(files.items()):
        if set(pair) != set(TILES):
            continue
        for tile, path in sorted(pair.items()):
            with h5py.File(path, "r") as h:
                ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
                qds = ds["AllAngle_Composite_Snow_Free_Quality"]
                nds = ds["AllAngle_Composite_Snow_Free_Num"]
                q = qds[:]
                n = nds[:]
                mask = masks[tile]
                qa_attr = {
                    k: (
                        np.asarray(qds.attrs[k]).tolist()
                        if np.asarray(qds.attrs[k]).ndim
                        else str(qds.attrs[k])
                    )
                    for k in [
                        "_FillValue",
                        "valid_range",
                        "long_name",
                        "units",
                        "Description",
                    ]
                }
                num_attr = {
                    k: (
                        np.asarray(nds.attrs[k]).tolist()
                        if np.asarray(nds.attrs[k]).ndim
                        else str(nds.attrs[k])
                    )
                    for k in ["_FillValue", "valid_range", "long_name", "units"]
                }
                metadata_records.append(
                    {
                        "month": month,
                        "tile": tile,
                        "file": path.name,
                        "qa": qa_attr,
                        "num": num_attr,
                    }
                )
            qv = q[mask]
            nv = n[mask]
            np.isin(qv, [0, 1, 2])
            nvalid = nv != np.uint16(65535)
            rec = {
                "month": month,
                "tile": tile,
                "file": path.name,
                "syria_footprint_pixels": int(mask.sum()),
                "qa0_good": int((qv == 0).sum()),
                "qa1_poor": int((qv == 1).sum()),
                "qa2_gap_filled": int((qv == 2).sum()),
                "qa255_fill": int((qv == 255).sum()),
                "qa_other": int((~np.isin(qv, [0, 1, 2, 255])).sum()),
                "num_valid": int(nvalid.sum()),
                "num_fill_65535": int((~nvalid).sum()),
                "qa_num_fill_both": int(((qv == 255) & (~nvalid)).sum()),
                "qa_fill_num_valid": int(((qv == 255) & nvalid).sum()),
                "qa_nonfill_num_fill": int(((qv != 255) & (~nvalid)).sum()),
                "num_valid_min": int(nv[nvalid].min()) if nvalid.any() else None,
                "num_valid_median": float(np.median(nv[nvalid]))
                if nvalid.any()
                else None,
                "num_valid_p95": float(np.percentile(nv[nvalid], 95, method="linear"))
                if nvalid.any()
                else None,
                "num_valid_max": int(nv[nvalid].max()) if nvalid.any() else None,
            }
            for code in [0, 1, 2]:
                v = nv[(qv == code) & nvalid]
                rec[f"qa{code}_num_valid_count"] = int(v.size)
                rec[f"qa{code}_num_median"] = float(np.median(v)) if v.size else None
                rec[f"qa{code}_num_p95"] = (
                    float(np.percentile(v, 95, method="linear")) if v.size else None
                )
                rec[f"qa{code}_num_gt3_count"] = int((v > 3).sum())
            rec["qa_partition_reconciles"] = (
                rec["qa0_good"]
                + rec["qa1_poor"]
                + rec["qa2_gap_filled"]
                + rec["qa255_fill"]
                + rec["qa_other"]
                == rec["syria_footprint_pixels"]
            )
            rec["num_partition_reconciles"] = (
                rec["num_valid"] + rec["num_fill_65535"]
                == rec["syria_footprint_pixels"]
            )
            rows.append(rec)
    if len(rows) != 58:
        raise RuntimeError(f"Expected 58 granules, got {len(rows)}")
    # Compare full attribute signatures across all granules, preserving values.
    qa_sigs = {
        json.dumps(x["qa"], sort_keys=True, default=str) for x in metadata_records
    }
    num_sigs = {
        json.dumps(x["num"], sort_keys=True, default=str) for x in metadata_records
    }
    fields = list(rows[0])
    csv_path = OUT / "qa_num_metadata_and_distribution_29_months.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    summary = {
        "audit": "VNP46A3 Snow-Free QA and Num metadata stability and Syria pixel distribution",
        "granules_checked": len(rows),
        "months": len(files),
        "month_tile_rows": len(rows),
        "qa_metadata_signature_count": len(qa_sigs),
        "num_metadata_signature_count": len(num_sigs),
        "qa_metadata_identical_all_granules": len(qa_sigs) == 1,
        "num_metadata_identical_all_granules": len(num_sigs) == 1,
        "qa_metadata_reference": metadata_records[0]["qa"],
        "num_metadata_reference": metadata_records[0]["num"],
        "qa_classes_partition_all_syria_footprints": all(
            r["qa_partition_reconciles"] for r in rows
        ),
        "num_valid_fill_partition_all_syria_footprints": all(
            r["num_partition_reconciles"] for r in rows
        ),
        "fill_disagreement_pixels_syria_total": sum(
            r["qa_fill_num_valid"] + r["qa_nonfill_num_fill"] for r in rows
        ),
        "qa_fill_num_valid_pixels_syria_total": sum(
            r["qa_fill_num_valid"] for r in rows
        ),
        "qa_nonfill_num_fill_pixels_syria_total": sum(
            r["qa_nonfill_num_fill"] for r in rows
        ),
        "num_valid_value_min_global": min(
            r["num_valid_min"] for r in rows if r["num_valid_min"] is not None
        ),
        "num_valid_value_max_global": max(
            r["num_valid_max"] for r in rows if r["num_valid_max"] is not None
        ),
        "all_rows_reconcile": all(
            r["qa_partition_reconciles"] and r["num_partition_reconciles"] for r in rows
        ),
        "interpretation": "Metadata constancy and descriptive distributions only. Num means number of observations, not cloud-free nights. QA and Num are separate SDS fields; their Fill masks are not assumed equal. Differences across months are not automatically anomalies.",
        "raw_hdf5_modified": False,
        "production_outputs_modified": False,
        "outputs": [
            "qa_num_metadata_and_distribution_29_months.csv",
            "qa_num_metadata_and_distribution_29_months.json",
        ],
    }
    (OUT / "qa_num_metadata_and_distribution_29_months.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("Largest fill disagreements by month/tile:")
    for r in sorted(
        rows,
        key=lambda x: x["qa_fill_num_valid"] + x["qa_nonfill_num_fill"],
        reverse=True,
    )[:12]:
        print(
            r["month"],
            r["tile"],
            "QAfill/Numvalid",
            r["qa_fill_num_valid"],
            "QAnonfill/Numfill",
            r["qa_nonfill_num_fill"],
            "Num median",
            r["num_valid_median"],
            "P95",
            r["num_valid_p95"],
        )


if __name__ == "__main__":
    main()
