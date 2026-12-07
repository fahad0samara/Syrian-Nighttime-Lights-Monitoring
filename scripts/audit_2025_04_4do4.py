import os
import json
import hashlib
import sqlite3
import shutil
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import h5py
import geopandas as gpd
import rasterio.features
from rasterio.transform import from_bounds

R = r"."
OUTPUT_DIR = os.path.join(R, "data", "readiness", "2025_04", "phase_4do_4_recheck")
RAW = os.path.join(R, "data", "raw", "rasters")
P = os.path.join(R, "data", "processed", "spatial_pilot", "2025_04")
B = os.path.join(R, "data", "processed", "boundaries", "syria_adm.gpkg")
H = [
    os.path.join(RAW, "VNP46A3.A2025091.h21v05.002.2026064132713.h5"),
    os.path.join(RAW, "VNP46A3.A2025091.h22v05.002.2026064132703.h5"),
]
EH = [
    "b1048a395e0575a1a6b100631fdc633ad65f40dd00923c1295411ea2b2abcbcb",
    "9ebfd2b4f62aff6702f7b013ed4ffc86859b60cfa1db529132e12689f32cfe4e",
]
EB = "77464f1f0a749c8aba38d5235c201bb643346d6181b8759ed7e7895932423dcd"
TR = [from_bounds(30, 30, 40, 40, 2400, 2400), from_bounds(40, 30, 50, 40, 2400, 2400)]


def sh(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for z in iter(lambda: f.read(1048576), b""):
            h.update(z)
    return h.hexdigest()


def st(a):
    m = (~np.isfinite(a)) | (a < 0)
    v = a[~m]
    return {
        "total": int(a.size),
        "valid": len(v),
        "fill": int(m.sum()),
        "sum": float(v.sum(dtype=np.float64)),
        "mean": float(v.mean(dtype=np.float64)),
        "median": float(np.median(v)),
        "p25": float(np.percentile(v, 25, method="linear")),
        "p75": float(np.percentile(v, 75, method="linear")),
        "p95": float(np.percentile(v, 95, method="linear")),
        "p99": float(np.percentile(v, 99, method="linear")),
        "min": float(v.min()),
        "max": float(v.max()),
        "zeros": int((v == 0).sum()),
        "positive": int((v > 0).sum()),
        "zero_pct": float((v == 0).sum() / len(v) * 100),
        "pip": int((v > 1).sum()),
        "pip_pct": float((v > 1).sum() / len(v) * 100),
    }


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=False)
    if shutil.disk_usage(R).free < 1.5 * 1024**3:
        raise RuntimeError("Disk safety floor")
    src = []
    for p, e in zip(H, EH):
        h = sh(p)
        src.append(
            {
                "file": os.path.basename(p),
                "sha256": h,
                "bytes": os.path.getsize(p),
                "status": "PASS" if h == e else "FAIL",
            }
        )
        if h != e:
            raise RuntimeError("Raw SHA mismatch")
    bh = sh(B)
    if bh != EB:
        raise RuntimeError("Boundary SHA mismatch")
    with sqlite3.connect(f"file:{os.path.abspath(B)}?mode=ro", uri=True) as c:
        integ = c.execute("PRAGMA integrity_check").fetchone()[0]
    if integ != "ok":
        raise RuntimeError("Boundary integrity")
    adm0 = gpd.read_file(B, layer="adm0_national")
    adm1 = gpd.read_file(B, layer="adm1_governorates").sort_values("adm1_pcode")
    keys = [
        "AllAngle_Composite_Snow_Free",
        "AllAngle_Composite_Snow_Covered",
        "AllAngle_Composite_Snow_Free_Quality",
        "AllAngle_Composite_Snow_Free_Num",
    ]
    data = []
    for p, tr in zip(H, TR):
        with h5py.File(p, "r") as f:
            g = f["HDFEOS"]["GRIDS"]["VIIRS_Grid_DNB_2d"]["Data Fields"]
            z = {k: g[k][:] for k in keys}
        mask = rasterio.features.rasterize(
            [(x, 1) for x in adm0.geometry],
            out_shape=(2400, 2400),
            transform=tr,
            all_touched=False,
            fill=0,
        ).astype(bool)
        data.append({"mask": mask, **z})
    nat = {k: np.concatenate([d[k][d["mask"]] for d in data]) for k in keys}
    rad = nat[keys[0]]
    snow = nat[keys[1]]
    qa = nat[keys[2]]
    num = nat[keys[3]]
    ns = st(rad)
    ss = st(snow)
    prod = pd.read_csv(os.path.join(P, "national_metrics_2025_04.csv")).iloc[0]
    pq = pd.read_csv(os.path.join(P, "national_quality_2025_04.csv")).iloc[0]
    fmap = {
        "total_pixels": "total",
        "valid_pixels": "valid",
        "fill_pixels": "fill",
        "radiance_sum_float64": "sum",
        "mean_radiance": "mean",
        "median_radiance": "median",
        "p25_radiance": "p25",
        "p75_radiance": "p75",
        "p95_radiance": "p95",
        "p99_radiance": "p99",
        "min_radiance": "min",
        "max_radiance": "max",
        "zero_radiance_count": "zeros",
        "positive_radiance_count": "positive",
        "zero_radiance_pct": "zero_pct",
        "pip_lit_gt1_count": "pip",
        "pip_lit_gt1_pct": "pip_pct",
    }

    def comp(source, actual, scope):
        out = []
        for f, k in fmap.items():
            pv = float(source[f])
            av = float(actual[k])
            tol = 1e-8 if k == "sum" else 1e-4 if ("pct" in f or "radiance" in f) else 0
            out.append(
                {
                    "scope": scope,
                    "metric": f,
                    "production": pv,
                    "raw": av,
                    "difference": av - pv,
                    "status": "PASS" if abs(av - pv) <= tol else "FAIL",
                }
            )
        return out

    nr = comp(prod, ns, "National")
    gp = pd.read_csv(os.path.join(P, "governorate_metrics_2025_04.csv")).set_index(
        "adm1_pcode"
    )
    gr = []
    for _, r in adm1.iterrows():
        parts = []
        for i, d in enumerate(data):
            m = (
                rasterio.features.rasterize(
                    [(r.geometry, 1)],
                    out_shape=(2400, 2400),
                    transform=TR[i],
                    all_touched=False,
                    fill=0,
                ).astype(bool)
                & d["mask"]
            )
            parts.append(d[keys[0]][m])
        a = np.concatenate(parts)
        gr += comp(gp.loc[r.adm1_pcode], st(a), str(r.adm1_pcode))
    pd.DataFrame(nr).to_csv(
        os.path.join(OUTPUT_DIR, "national_radiance_reconciliation.csv"), index=False
    )
    pd.DataFrame(gr).to_csv(
        os.path.join(OUTPUT_DIR, "governorate_radiance_reconciliation.csv"), index=False
    )
    qrows = []
    for q, label in [(0, "Good"), (1, "Poor"), (2, "Gap-Filled"), (255, "Fill")]:
        m = qa == q
        qrows.append(
            {
                "qa": q,
                "label": label,
                "count": int(m.sum()),
                "num0": int((m & (num == 0)).sum()),
                "num1_3": int((m & (num >= 1) & (num <= 3)).sum()),
                "num_gt3": int((m & (num > 3) & (num != 65535)).sum()),
                "num_fill": int((m & (num == 65535)).sum()),
            }
        )
    pd.DataFrame(qrows).to_csv(
        os.path.join(OUTPUT_DIR, "qa_num_cross_tab.csv"), index=False
    )
    qcalc = {
        "q0_count": int((qa == 0).sum()),
        "q1_count": int((qa == 1).sum()),
        "q2_count": int((qa == 2).sum()),
        "q255_count": int((qa == 255).sum()),
        "num_valid_pixels": int((rad >= 0).sum()),
        "num_sum": int(num[rad >= 0].sum()),
        "num_mean": float(num[rad >= 0].mean(dtype=np.float64)),
        "num_median": float(np.median(num[rad >= 0])),
        "num_min": int(num[rad >= 0].min()),
        "num_max": int(num[rad >= 0].max()),
        "num_zero_count": int((num[rad >= 0] == 0).sum()),
    }
    qcomp = []
    for f, av in qcalc.items():
        pv = float(pq[f])
        tol = 1e-4 if f == "num_mean" else 0
        qcomp.append(
            {
                "metric": f,
                "production": pv,
                "raw": av,
                "difference": av - pv,
                "status": "PASS" if abs(av - pv) <= tol else "FAIL",
            }
        )
    pd.DataFrame(qcomp).to_csv(
        os.path.join(OUTPUT_DIR, "national_qa_num_reconciliation.csv"), index=False
    )
    t = pd.read_csv(os.path.join(P, "tracking_pixels_2025_04.csv"))
    trrows = []
    for _, r in t.iterrows():
        i = 0 if r.tile == "h21v05" else 1
        rr = int(r.row)
        cc = int(r.col)
        d = data[i]
        a = d[keys[0]]
        v = float(a[rr, cc])
        qv = int(d[keys[2]][rr, cc])
        nv = int(d[keys[3]][rr, cc])
        w = a[max(0, rr - 1) : min(2400, rr + 2), max(0, cc - 1) : min(2400, cc + 2)]
        good = w[(w >= 0) & np.isfinite(w)]
        lm = bool(len(good) and v == good.max())
        lon = ([30, 40][i]) + (cc + 0.5) * 10 / 2400
        lat = 40 - (rr + 0.5) * 10 / 2400
        ok = (
            abs(float(r.radiance) - v) <= 5.1e-5
            and int(r.qa) == qv
            and int(r.num) == nv
            and round(lon, 6) == round(float(r.longitude), 6)
            and round(lat, 6) == round(float(r.latitude), 6)
            and lm == bool(r.is_strict_local_max_3x3)
        )
        trrows.append(
            {
                "pixel_id": r.pixel_id,
                "tile": r.tile,
                "row": rr,
                "col": cc,
                "stored_lon": r.longitude,
                "raw_lon": round(lon, 6),
                "stored_lat": r.latitude,
                "raw_lat": round(lat, 6),
                "csv_radiance": r.radiance,
                "raw_radiance": v,
                "qa": qv,
                "num": nv,
                "local_max_3x3": lm,
                "status": "PASS" if ok else "FAIL",
            }
        )
    pd.DataFrame(trrows).to_csv(
        os.path.join(OUTPUT_DIR, "tracking_pixel_reconciliation.csv"), index=False
    )
    limitations = [
        {
            "id": "L1",
            "finding": "Tracking pixels must use neutral geographic identifiers. Radiance does not identify a refinery, flare, power station, or causal source.",
        },
        {
            "id": "L2",
            "finding": "QA Q0 is Good, not High Quality. Num counts observations used in the temporal composite, not cloud-free observations.",
        },
        {
            "id": "L3",
            "finding": "PIP >1.0 nW cm^-2 sr^-1 is an analytical threshold, not a validated settlement or electrification class.",
        },
        {
            "id": "L4",
            "finding": "Monthly radiance is a spatial proxy, not a direct measure of GDP, electricity consumption, population return, reconstruction, or damage.",
        },
        {
            "id": "L5",
            "finding": "Snow-Covered is a separate layer and must not be conflated with primary Snow-Free metrics.",
        },
    ]
    pd.DataFrame(limitations).to_csv(
        os.path.join(OUTPUT_DIR, "interpretation_limitations.csv"), index=False
    )
    summary = {
        "phase": "Phase4DO.4",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Read-only raw HDF5 reconciliation of April national/governorate radiance, QA/Num, and tracking pixels",
        "national_radiance_failures": sum(x["status"] != "PASS" for x in nr),
        "governorate_radiance_rows": len(gr),
        "governorate_radiance_failures": sum(x["status"] != "PASS" for x in gr),
        "qa_num_failures": sum(x["status"] != "PASS" for x in qcomp),
        "tracking_failures": sum(x["status"] != "PASS" for x in trrows),
        "national_stats": ns,
        "snow_covered_stats": ss,
        "qa_num": qrows,
        "tracking": trrows,
        "raw_sources": src,
        "boundary_sha256": bh,
        "sqlite_integrity": integ,
        "limitations": limitations,
    }
    with open(
        os.path.join(OUTPUT_DIR, "phase_4do_4_summary.json"), "w", encoding="utf8"
    ) as f:
        json.dump(summary, f, indent=2)
    report = (
        "# Phase4DO.4 — April 2025 Radiance, QA/Num and Tracking Reconciliation\n\n"
    )
    report += f"Executed UTC: {summary['timestamp_utc']}\n\nScope: read-only raw HDF5 recalculation. No production or prior audit files modified.\n\n"
    report += f"National radiance failures: {summary['national_radiance_failures']}; governorate metric rows: {len(gr)}, failures: {summary['governorate_radiance_failures']}; QA/Num failures: {summary['qa_num_failures']}; tracking failures: {summary['tracking_failures']}.\n\n"
    report += (
        "## National Snow-Free metrics\n\n"
        + pd.DataFrame([ns]).to_markdown(index=False)
        + "\n\n## National Snow-Covered metrics (separate layer)\n\n"
        + pd.DataFrame([ss]).to_markdown(index=False)
        + "\n\n## QA/Num cross-tab\n\n"
        + pd.DataFrame(qrows).to_markdown(index=False)
        + "\n\n## Tracking pixel checks\n\n"
        + pd.DataFrame(trrows).to_markdown(index=False)
        + "\n\n## Interpretation limitations\n\n"
        + pd.DataFrame(limitations).to_markdown(index=False)
        + "\n"
    )
    with open(
        os.path.join(OUTPUT_DIR, "phase_4do_4_audit_report.md"), "w", encoding="utf8"
    ) as f:
        f.write(report)
    with open(os.path.join(OUTPUT_DIR, "execution_log.txt"), "w", encoding="utf8") as f:
        f.write(
            "Read-only Phase4DO.4; no source/production/prior audit files modified.\n"
            + summary["timestamp_utc"]
            + "\n"
        )
    manifest = {
        "phase": "Phase4DO.4",
        "sources": src,
        "boundary_sha256": bh,
        "outputs": {},
    }
    for fn in sorted(os.listdir(OUTPUT_DIR)):
        if fn not in ["manifest.json", "sha256_manifest.txt"]:
            p = os.path.join(OUTPUT_DIR, fn)
            manifest["outputs"][fn] = {"bytes": os.path.getsize(p), "sha256": sh(p)}
    with open(os.path.join(OUTPUT_DIR, "manifest.json"), "w", encoding="utf8") as f:
        json.dump(manifest, f, indent=2)
    with open(
        os.path.join(OUTPUT_DIR, "sha256_manifest.txt"), "w", encoding="utf8"
    ) as f:
        for fn in sorted(os.listdir(OUTPUT_DIR)):
            if fn != "sha256_manifest.txt":
                f.write(f"{sh(os.path.join(OUTPUT_DIR, fn))}  {fn}\n")
    print(
        json.dumps(
            {
                "national_stats": ns,
                "snow_covered_stats": ss,
                "national_failures": summary["national_radiance_failures"],
                "governorate_failures": summary["governorate_radiance_failures"],
                "qa_num_failures": summary["qa_num_failures"],
                "tracking_failures": summary["tracking_failures"],
                "qa_num": qrows,
                "tracking": trrows,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
