from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np
from scipy.ndimage import binary_dilation

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)
SOURCE = EVIDENCE / "noaa20_syria_monthly_subsets_2023_01_2025_05.json"
OUT_JSON = EVIDENCE / "noaa20_observation_count_sensitivity.json"
OUT_CSV = EVIDENCE / "noaa20_observation_count_sensitivity.csv"
WINDOWS = {"h21v05": (720, 1919, 1200, 2399), "h22v05": (720, 1919, 0, 719)}
RAD = "AllAngle_Composite_Snow_Free"
QA = "AllAngle_Composite_Snow_Free_Quality"
LWM = "Land_Water_Mask"
NUM = "AllAngle_Composite_Snow_Free_Num"
PLATFORM = "DNB_Platform"
VALID = (0, 1, 2, 3, 5)


def sha256(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1024 * 1024), b""):
            h.update(c)
    return h.hexdigest()


def boundary(mask):
    valid = np.isin(mask, VALID)
    edge = np.zeros(mask.shape, dtype=bool)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == dx == 0:
                continue
            sm = np.roll(mask, (dy, dx), axis=(0, 1))
            sv = np.roll(valid, (dy, dx), axis=(0, 1))
            if dy == -1:
                sm[-1, :] = 255
                sv[-1, :] = False
            if dy == 1:
                sm[0, :] = 255
                sv[0, :] = False
            if dx == -1:
                sm[:, -1] = 255
                sv[:, -1] = False
            if dx == 1:
                sm[:, 0] = 255
                sv[:, 0] = False
            edge |= valid & sv & (mask != sm)
    return edge


class Agg:
    def __init__(self):
        self.n = 0
        self.sx = self.sy = self.sd = self.sad = self.sd2 = self.sna = self.snb = (
            self.snd
        ) = self.snd2 = self.sddn = self.sadn = 0.0

    def add(self, x, y, na, nb):
        if not x.size:
            return
        d = x - y
        ad = np.abs(d)
        nd = na.astype(np.float64) - nb.astype(np.float64)
        mean_n = (na.astype(np.float64) + nb.astype(np.float64)) / 2
        self.n += x.size
        self.sx += x.sum(dtype=np.float64)
        self.sy += y.sum(dtype=np.float64)
        self.sd += d.sum(dtype=np.float64)
        self.sad += ad.sum(dtype=np.float64)
        self.sd2 += np.dot(d, d)
        self.sna += na.sum(dtype=np.float64)
        self.snb += nb.sum(dtype=np.float64)
        self.snd += nd.sum(dtype=np.float64)
        self.snd2 += np.dot(nd, nd)
        self.sddn += np.dot(d, nd)
        self.sadn += np.dot(ad, mean_n)

    def result(self):
        if not self.n:
            return {"n": 0}
        cov = self.sddn - self.sd * self.snd / self.n
        vd = self.sd2 - self.sd * self.sd / self.n
        vn = self.snd2 - self.snd * self.snd / self.n
        return {
            "n": self.n,
            "noaa20_mean": self.sx / self.n,
            "snpp_mean": self.sy / self.n,
            "bias": self.sd / self.n,
            "mae": self.sad / self.n,
            "rmse": float(np.sqrt(self.sd2 / self.n)),
            "noaa20_num_mean": self.sna / self.n,
            "snpp_num_mean": self.snb / self.n,
            "mean_num_difference": self.snd / self.n,
            "corr_radiance_difference_vs_num_difference": float(cov / np.sqrt(vd * vn))
            if vd > 0 and vn > 0
            else None,
        }


def main():
    for p in (OUT_JSON, OUT_CSV):
        if p.exists():
            raise FileExistsError(p)
    recs = json.loads(SOURCE.read_text(encoding="utf-8"))["acquisition"]["files"]
    if len(recs) != 58:
        raise ValueError(f"Expected 58 records, got {len(recs)}")
    bins = {
        "min_num_0_5": lambda n: (n <= 5),
        "min_num_6_10": lambda n: (n >= 6) & (n <= 10),
        "min_num_11_15": lambda n: (n >= 11) & (n <= 15),
        "min_num_16_20": lambda n: (n >= 16) & (n <= 20),
        "min_num_21_25": lambda n: (n >= 21) & (n <= 25),
        "min_num_26_30": lambda n: (n >= 26),
    }
    delta_bins = {
        "num_delta_le_m10": lambda d: d <= -10,
        "num_delta_m9_m5": lambda d: (d >= -9) & (d <= -5),
        "num_delta_m4_m1": lambda d: (d >= -4) & (d <= -1),
        "num_delta_0": lambda d: d == 0,
        "num_delta_p1_p4": lambda d: (d >= 1) & (d <= 4),
        "num_delta_p5_p9": lambda d: (d >= 5) & (d <= 9),
        "num_delta_ge_p10": lambda d: d >= 10,
    }
    aggs = {k: Agg() for k in [*bins, *delta_bins]}
    classes = {c: {k: Agg() for k in bins} for c in VALID}
    pooled = Agg()
    records = []
    for rec in recs:
        npz = (ROOT / rec["path"]).resolve()
        if ROOT.resolve() not in npz.parents or not npz.is_file():
            raise FileNotFoundError(npz)
        if npz.stat().st_size != rec["bytes"] or sha256(npz) != rec["sha256"]:
            raise ValueError("Subset SHA/size mismatch " + rec["path"])
        with np.load(npz, allow_pickle=False) as z:
            a = {k: z[k] for k in (RAD, QA, LWM, NUM, PLATFORM)}
        r0, r1, c0, c1 = WINDOWS[rec["tile"]]
        sp = ROOT / "data/raw/rasters" / rec["snpp_comparison_granule_id"]
        with h5py.File(sp, "r") as h:
            g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            b = {
                k: g[k][r0 : r1 + 1, c0 : c1 + 1] for k in (RAD, QA, LWM, NUM, PLATFORM)
            }
        if not np.all(a[PLATFORM] == 1) or not np.all(b[PLATFORM] == 0):
            raise ValueError(
                "Platform code mismatch " + rec["month"] + " " + rec["tile"]
            )
        x = a[RAD].astype(np.float64)
        y = b[RAD].astype(np.float64)
        na = a[NUM]
        nb = b[NUM]
        valid = (
            np.isfinite(x)
            & np.isfinite(y)
            & (x >= 0)
            & (y >= 0)
            & (x != -999.9)
            & (y != -999.9)
        )
        strict = (
            valid
            & (a[QA] == 0)
            & (b[QA] == 0)
            & np.isin(a[LWM], VALID)
            & np.isin(b[LWM], VALID)
            & (a[LWM] == b[LWM])
        )
        strict &= ~binary_dilation(
            boundary(a[LWM]) | boundary(b[LWM]),
            structure=np.ones((3, 3), dtype=bool),
            iterations=1,
        )
        xx = x[strict]
        yy = y[strict]
        n1 = na[strict]
        n2 = nb[strict]
        lwm = a[LWM][strict]
        min_n = np.minimum(n1, n2)
        nd = n1.astype(np.int16) - n2.astype(np.int16)
        pooled.add(xx, yy, n1, n2)
        for key, fn in bins.items():
            mask = fn(min_n)
            aggs[key].add(xx[mask], yy[mask], n1[mask], n2[mask])
            for c in VALID:
                cm = mask & (lwm == c)
                if cm.any():
                    classes[c][key].add(xx[cm], yy[cm], n1[cm], n2[cm])
        for key, fn in delta_bins.items():
            mask = fn(nd)
            aggs[key].add(xx[mask], yy[mask], n1[mask], n2[mask])
        records.append(
            {
                "month": rec["month"],
                "tile": rec["tile"],
                "strict_pairs": int(strict.sum()),
                "mean_noaa20_num": float(n1.mean()),
                "mean_snpp_num": float(n2.mean()),
                "num_equal_share": float((n1 == n2).mean()),
            }
        )
    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "population": "same strict paired QA0/common-LWM/interior sample as radiance tail audit",
        "strict_pairs": pooled.n,
        "pooled": pooled.result(),
        "by_minimum_platform_observation_count": {
            k: v.result() for k, v in aggs.items() if k.startswith("min_num")
        },
        "by_platform_observation_count_difference": {
            k: v.result() for k, v in aggs.items() if k.startswith("num_delta")
        },
        "by_lwm_class_and_minimum_observation_count": {
            str(c): {k: v.result() for k, v in d.items()} for c, d in classes.items()
        },
        "records": records,
        "interpretation": {
            "Num_definition": "AllAngle_Composite_Snow_Free_Num observation count; not itself the QA flag.",
            "filters": "QA=0 on both platforms, identical valid LWM class, and one-pixel boundary-neighborhood exclusion.",
            "no_correction_applied": True,
            "raw_inputs_modified": False,
            "production_outputs_modified": False,
            "platform_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
        },
    }
    with OUT_JSON.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write("\n")
    rows = []
    for scope, group in [
        ("minimum_count", result["by_minimum_platform_observation_count"]),
        ("count_difference", result["by_platform_observation_count_difference"]),
    ]:
        for key, v in group.items():
            rows.append({"scope": scope, "stratum": key, **v})
    with OUT_CSV.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(
        json.dumps(
            {
                "status": "PASS",
                "strict_pairs": pooled.n,
                "pooled": pooled.result(),
                "by_minimum_count": result["by_minimum_platform_observation_count"],
                "by_num_difference": result["by_platform_observation_count_difference"],
                "by_class": result["by_lwm_class_and_minimum_observation_count"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
