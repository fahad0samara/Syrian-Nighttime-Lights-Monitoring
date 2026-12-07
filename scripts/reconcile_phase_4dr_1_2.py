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

ROOT = r"."
OUT = os.path.join(ROOT, "data", "readiness", "2025_05", "phase_4dr_1_2_recheck")
RAW = os.path.join(ROOT, "data", "raw", "rasters")
PROD = os.path.join(ROOT, "data", "processed", "spatial_pilot", "2025_05")
BND = os.path.join(ROOT, "data", "processed", "boundaries", "syria_adm.gpkg")
H21 = os.path.join(RAW, "VNP46A3.A2025121.h21v05.002.2026064133439.h5")
H22 = os.path.join(RAW, "VNP46A3.A2025121.h22v05.002.2026064133436.h5")
FILL = np.float32(-999.9)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
    return h.hexdigest()


def st(a):
    a = np.asarray(a)
    v = a[np.isfinite(a) & (a != FILL)]
    total = float(v.sum(dtype=np.float64))
    return {
        "valid": int(len(v)),
        "fill": int(len(a) - len(v)),
        "sum": total,
        "mean": total / len(v),
        "median": float(np.percentile(v, 50, method="linear")),
        "p25": float(np.percentile(v, 25, method="linear")),
        "p75": float(np.percentile(v, 75, method="linear")),
        "p95": float(np.percentile(v, 95, method="linear")),
        "p99": float(np.percentile(v, 99, method="linear")),
        "min": float(v.min()),
        "max": float(v.max()),
        "zeros": int((v == 0).sum()),
        "positive": int((v > 0).sum()),
        "pip_gt1": int((v > 1).sum()),
    }


def load(p):
    with h5py.File(p, "r") as f:
        g = f["HDFEOS"]["GRIDS"]["VIIRS_Grid_DNB_2d"]["Data Fields"]
        return {
            k: g[k][:]
            for k in [
                "AllAngle_Composite_Snow_Free",
                "AllAngle_Composite_Snow_Covered",
                "AllAngle_Composite_Snow_Free_Quality",
                "AllAngle_Composite_Snow_Free_Num",
                "Land_Water_Mask",
            ]
        }


def eq(a, b, integer=False):
    return (
        int(a) == int(b)
        if integer
        else bool(np.isclose(float(a), float(b), rtol=0, atol=1e-4))
    )


def main():
    if os.listdir(OUT):
        raise RuntimeError("Output directory not empty; refusing overwrite")
    if shutil.disk_usage(ROOT).free < 1.5 * 1024**3:
        raise RuntimeError("Disk floor breach")
    sources = []
    expected = [
        (
            H21,
            "da009162ad5060db1da6e6673ef8c152b52e8999703cacff35c07f912fafe590",
            117056821,
        ),
        (
            H22,
            "ac80e7be2544233c81e31495c3e9bc8c04f91bb521a67f1e539acbb0a4315429",
            136552137,
        ),
    ]
    for p, h, n in expected:
        actual = sha(p)
        size = os.path.getsize(p)
        ok = actual == h and size == n
        sources.append(
            {
                "file": os.path.basename(p),
                "sha256": actual,
                "bytes": size,
                "status": "PASS" if ok else "FAIL",
            }
        )
        if not ok:
            raise RuntimeError("Source hash or size mismatch: " + p)
    bh = sha(BND)
    if bh != "77464f1f0a749c8aba38d5235c201bb643346d6181b8759ed7e7895932423dcd":
        raise RuntimeError("Boundary hash mismatch")
    with sqlite3.connect(f"file:{os.path.abspath(BND)}?mode=ro", uri=True) as c:
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not c.execute("PRAGMA foreign_key_check").fetchall()
    b = (
        gpd.read_file(BND, layer="adm1_governorates")
        .sort_values("adm1_pcode")
        .reset_index(drop=True)
    )
    assert len(b) == 14
    n = gpd.read_file(BND, layer="adm0_national")
    d1, d2 = load(H21), load(H22)
    m1 = rasterio.features.rasterize(
        [(x, 1) for x in n.geometry],
        out_shape=(2400, 2400),
        transform=from_bounds(30, 30, 40, 40, 2400, 2400),
        fill=0,
    ).astype(bool)
    m2 = rasterio.features.rasterize(
        [(x, 1) for x in n.geometry],
        out_shape=(2400, 2400),
        transform=from_bounds(40, 30, 50, 40, 2400, 2400),
        fill=0,
    ).astype(bool)

    def pair(key):
        return np.concatenate([d1[key][m1], d2[key][m2]])

    rad = pair("AllAngle_Composite_Snow_Free")
    snow = pair("AllAngle_Composite_Snow_Covered")
    nat = st(rad)
    sn = st(snow)
    prod = pd.read_csv(os.path.join(PROD, "national_metrics_2025_05.csv")).iloc[0]
    keymap = {
        "valid": "valid_pixels",
        "fill": "fill_pixels",
        "sum": "radiance_sum_float64",
        "mean": "mean_radiance",
        "median": "median_radiance",
        "p25": "p25_radiance",
        "p75": "p75_radiance",
        "p95": "p95_radiance",
        "p99": "p99_radiance",
        "min": "min_radiance",
        "max": "max_radiance",
        "zeros": "zero_radiance_count",
        "positive": "positive_radiance_count",
        "pip_gt1": "pip_lit_gt1_count",
    }
    nr = []
    for k, p in keymap.items():
        ok = eq(nat[k], prod[p], k in ("valid", "fill", "zeros", "positive", "pip_gt1"))
        nr.append(
            {
                "metric": k,
                "independent": nat[k],
                "production": prod[p],
                "difference": abs(float(nat[k]) - float(prod[p])),
                "status": "PASS" if ok else "FAIL",
            }
        )
    pd.DataFrame(nr).to_csv(
        os.path.join(OUT, "national_reconciliation.csv"), index=False
    )
    snowprod = pd.read_csv(
        os.path.join(
            ROOT,
            "data",
            "readiness",
            "2025_05",
            "phase_4dr",
            "phase_4dr_snow_covered_statistics.csv",
        )
    ).iloc[0]
    sr = []
    for k, p in {
        "valid": "valid_pixels",
        "fill": "fill_pixels",
        "sum": "radiance_sum",
        "mean": "mean_radiance",
        "median": "median_radiance",
        "p25": "p25_radiance",
        "p75": "p75_radiance",
        "p95": "p95_radiance",
        "p99": "p99_radiance",
        "min": "min_radiance",
        "max": "max_radiance",
    }.items():
        ok = eq(sn[k], snowprod[p], k in ("valid", "fill"))
        sr.append(
            {
                "metric": k,
                "independent": sn[k],
                "production_source_csv": snowprod[p],
                "difference": abs(float(sn[k]) - float(snowprod[p])),
                "status": "PASS" if ok else "FAIL",
            }
        )
    pd.DataFrame(sr).to_csv(
        os.path.join(OUT, "snow_covered_reconciliation.csv"), index=False
    )
    gp = pd.read_csv(os.path.join(PROD, "governorate_metrics_2025_05.csv")).set_index(
        "adm1_pcode"
    )
    fields = {
        "total_pixels": "total_pixels",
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
        "pip_lit_gt1_count": "pip_gt1",
    }
    gr = []
    mr = []
    for _, r in b.iterrows():
        code = str(r.adm1_pcode)
        name = str(r.get("adm1_name", r.get("name", "")))
        a = []
        for dat, mask, trans in [
            (d1, m1, from_bounds(30, 30, 40, 40, 2400, 2400)),
            (d2, m2, from_bounds(40, 30, 50, 40, 2400, 2400)),
        ]:
            gm = (
                rasterio.features.rasterize(
                    [(r.geometry, 1)], out_shape=(2400, 2400), transform=trans, fill=0
                ).astype(bool)
                & mask
            )
            a.append(dat["AllAngle_Composite_Snow_Free"][gm])
        x = np.concatenate(a)
        s = st(x)
        pr = gp.loc[code]
        fails = []
        for f, k in fields.items():
            av = len(x) if k == "total_pixels" else s[k]
            pv = pr[f]
            ok = eq(
                av,
                pv,
                f in ("total_pixels", "valid", "fill", "zeros", "positive", "pip_gt1"),
            )
            gr.append(
                {
                    "pcode": code,
                    "boundary_name": name,
                    "metric": f,
                    "independent": av,
                    "production": pv,
                    "status": "PASS" if ok else "FAIL",
                }
            )
            if not ok:
                fails.append(f)
        mr.append(
            {
                "pcode": code,
                "boundary_name": name,
                "production_name": str(pr.governorate_en),
                "name_match": name == str(pr.governorate_en),
                "all_metrics_match": not fails,
                "failed_fields": ";".join(fails),
            }
        )
    pd.DataFrame(gr).to_csv(
        os.path.join(OUT, "governorate_full_metric_reconciliation.csv"), index=False
    )
    pd.DataFrame(mr).to_csv(
        os.path.join(OUT, "governorate_mapping_reconciliation.csv"), index=False
    )
    q = pair("AllAngle_Composite_Snow_Free_Quality")
    num = pair("AllAngle_Composite_Snow_Free_Num")
    lwm = pair("Land_Water_Mask")
    qr = []
    for v, label in [(0, "Good"), (1, "Poor"), (2, "Gap-Filled"), (255, "Fill")]:
        z = q == v
        qr.append(
            {
                "qa": v,
                "label": label,
                "num0": int((z & (num == 0)).sum()),
                "num1_3": int((z & (num >= 1) & (num <= 3)).sum()),
                "num_gt3": int((z & (num > 3) & (num != 65535)).sum()),
                "num_fill": int((z & (num == 65535)).sum()),
                "total": int(z.sum()),
            }
        )
    pd.DataFrame(qr).to_csv(os.path.join(OUT, "qa_num_reconciliation.csv"), index=False)
    pd.DataFrame(
        [
            {"lwm": v, "label": lab, "count": int((lwm == v).sum())}
            for v, lab in [
                (0, "Land & Desert"),
                (1, "Land no Desert"),
                (2, "Inland Water"),
                (3, "Sea Water"),
                (5, "Coastal - PENDING_REVIEW"),
                (255, "Fill"),
            ]
        ]
    ).to_csv(os.path.join(OUT, "lwm_reconciliation.csv"), index=False)
    rf = (~np.isfinite(rad)) | (rad == FILL)
    lf = lwm == 255
    cross = [
        {"radiance": "Fill", "lwm": "Fill", "count": int((rf & lf).sum())},
        {"radiance": "Fill", "lwm": "Valid", "count": int((rf & ~lf).sum())},
        {"radiance": "Valid", "lwm": "Fill", "count": int((~rf & lf).sum())},
        {"radiance": "Valid", "lwm": "Valid", "count": int((~rf & ~lf).sum())},
    ]
    pd.DataFrame(cross).to_csv(
        os.path.join(OUT, "radiance_lwm_crossmask.csv"), index=False
    )
    fails = [r for r in nr + sr if r["status"] != "PASS"] + [
        r for r in gr if r["status"] != "PASS"
    ]
    status = "REJECTED_AS_WRITTEN" if fails else "CORRECTED_WITH_LIMITATIONS"
    findings = [
        {
            "id": "F1",
            "severity": "MAJOR"
            if any(x["metric"] in ("p95", "p99") for x in sr if x["status"] != "PASS")
            else "PASS",
            "finding": "Snow-Covered P95/P99 comparison",
            "evidence": "Compared independently calculated values directly with Phase4DR production source CSV, not hard-coded constants.",
        },
        {
            "id": "F2",
            "severity": "MAJOR"
            if any(x["metric"] == "p75" for x in nr if x["status"] != "PASS")
            else "PASS",
            "finding": "Snow-Free national P75 report narrative",
            "evidence": "Production and independent recalculation both compared field-by-field.",
        },
        {
            "id": "F3",
            "severity": "MAJOR" if any(x["status"] != "PASS" for x in gr) else "PASS",
            "finding": "All governorate numeric fields",
            "evidence": "15 numeric fields compared for each of 14 governorates.",
        },
        {
            "id": "F4",
            "severity": "MINOR",
            "finding": "QA terminology",
            "evidence": "Q0 is labelled Good.",
        },
        {
            "id": "F5",
            "severity": "WARN",
            "finding": "April cross-mask historical statement",
            "evidence": "Not inferred from May; requires separate April source audit.",
        },
    ]
    pd.DataFrame(findings).to_csv(
        os.path.join(OUT, "findings_register.csv"), index=False
    )
    report = {
        "phase": "Phase4DR.1.2",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "boundary_sha256": bh,
        "sources": sources,
        "snow_free_national": nat,
        "snow_covered_national": sn,
        "national_mismatches": fails,
        "governorate_mismatch_count": sum(x["status"] != "PASS" for x in gr),
        "governorate_name_mismatch_count": sum(not x["name_match"] for x in mr),
        "qa_labels": ["Good", "Poor", "Gap-Filled", "Fill"],
        "limitations": [
            "LWM Class 5 remains PENDING_REVIEW",
            "April cross-mask statement not re-audited in this phase",
        ],
        "disk_free_gb": shutil.disk_usage(ROOT).free / 1024**3,
    }
    with open(os.path.join(OUT, "correction_report.json"), "w", encoding="utf8") as f:
        json.dump(report, f, indent=2)
    with open(
        os.path.join(OUT, "phase_4dr_1_2_correction_report.md"), "w", encoding="utf8"
    ) as f:
        f.write("# Phase4DR.1.2 — Evidence Correction & Reconciliation\n\n")
        f.write(f"Status: **{status}**\n\n")
        f.write(
            "Read-only supplement. Original production and Phase4DR.1 evidence were not modified.\n\n"
        )
        f.write(
            f"Snow-Free national P75: **{nat['p75']:.4f}**. Snow-Covered P95/P99: **{sn['p95']:.4f} / {sn['p99']:.4f}**.\n\n"
        )
        f.write(
            "The original audit hard-coded PASS for Snow-Covered P95/P99 while comparing against values different from the production source CSV. This supplement compares against that source CSV directly.\n\n"
        )
        f.write(
            "All governorate metric fields are compared in governorate_full_metric_reconciliation.csv. QA Q0 terminology is Good. LWM Class 5 remains PENDING_REVIEW. April cross-mask narrative is not accepted without a separate source audit.\n\n"
        )
        f.write("See accompanying CSVs and manifest for evidence.\n")
    with open(os.path.join(OUT, "execution_log.txt"), "w", encoding="utf8") as f:
        f.write(
            f"UTC {datetime.now(timezone.utc).isoformat()}\nStatus {status}\nNo production files modified.\n"
        )
    manifest = {
        "phase": "Phase4DR.1.2",
        "status": status,
        "outputs": {},
        "sources": sources,
        "boundary_sha256": bh,
    }
    for fn in sorted(os.listdir(OUT)):
        if fn not in ("manifest.json", "sha256_manifest.txt"):
            p = os.path.join(OUT, fn)
            manifest["outputs"][fn] = {"bytes": os.path.getsize(p), "sha256": sha(p)}
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf8") as f:
        json.dump(manifest, f, indent=2)
    with open(os.path.join(OUT, "sha256_manifest.txt"), "w", encoding="utf8") as f:
        for fn in sorted(os.listdir(OUT)):
            if fn != "sha256_manifest.txt":
                f.write(f"{sha(os.path.join(OUT, fn))}  {fn}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
