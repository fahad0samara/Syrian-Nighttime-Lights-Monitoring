from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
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
OUT_JSON = EVIDENCE / "noaa20_strict_qa0_common_lwm_interior_radiance_audit.json"
OUT_CSV = EVIDENCE / "noaa20_strict_qa0_common_lwm_interior_radiance_by_month_class.csv"
OUT_MD = EVIDENCE / "noaa20_strict_qa0_common_lwm_interior_radiance_audit.md"
WINDOWS = {"h21v05": (720, 1919, 1200, 2399), "h22v05": (720, 1919, 0, 719)}
RAD = "AllAngle_Composite_Snow_Free"
QA = "AllAngle_Composite_Snow_Free_Quality"
LWM = "Land_Water_Mask"
PLATFORM = "DNB_Platform"
VALID_LWM = (0, 1, 2, 3, 5)


class Stats:
    def __init__(self) -> None:
        self.n = 0
        self.sx = self.sy = self.sxx = self.syy = self.sxy = 0.0
        self.diff = self.abs_diff = self.sq_diff = 0.0

    def add(self, x: np.ndarray, y: np.ndarray) -> None:
        if not x.size:
            return
        x = x.astype(np.float64, copy=False)
        y = y.astype(np.float64, copy=False)
        d = x - y
        self.n += int(x.size)
        self.sx += float(x.sum(dtype=np.float64))
        self.sy += float(y.sum(dtype=np.float64))
        self.sxx += float(np.dot(x, x))
        self.syy += float(np.dot(y, y))
        self.sxy += float(np.dot(x, y))
        self.diff += float(d.sum(dtype=np.float64))
        self.abs_diff += float(np.abs(d).sum(dtype=np.float64))
        self.sq_diff += float(np.dot(d, d))

    def result(self) -> dict:
        if not self.n:
            return {
                "n": 0,
                "noaa20_mean": None,
                "snpp_mean": None,
                "bias_noaa20_minus_snpp": None,
                "mae": None,
                "rmse": None,
                "pearson_r": None,
            }
        cov = self.sxy - self.sx * self.sy / self.n
        vx = self.sxx - self.sx * self.sx / self.n
        vy = self.syy - self.sy * self.sy / self.n
        corr = cov / np.sqrt(vx * vy) if vx > 0 and vy > 0 else None
        return {
            "n": self.n,
            "noaa20_mean": self.sx / self.n,
            "snpp_mean": self.sy / self.n,
            "bias_noaa20_minus_snpp": self.diff / self.n,
            "mae": self.abs_diff / self.n,
            "rmse": float(np.sqrt(self.sq_diff / self.n)),
            "pearson_r": float(corr) if corr is not None else None,
        }


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def boundary(mask: np.ndarray) -> np.ndarray:
    valid = np.isin(mask, VALID_LWM)
    edge = np.zeros(mask.shape, dtype=bool)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == dx == 0:
                continue
            shifted = np.roll(mask, (dy, dx), axis=(0, 1))
            shifted_valid = np.roll(valid, (dy, dx), axis=(0, 1))
            if dy == -1:
                shifted[-1, :] = 255
                shifted_valid[-1, :] = False
            if dy == 1:
                shifted[0, :] = 255
                shifted_valid[0, :] = False
            if dx == -1:
                shifted[:, -1] = 255
                shifted_valid[:, -1] = False
            if dx == 1:
                shifted[:, 0] = 255
                shifted_valid[:, 0] = False
            edge |= valid & shifted_valid & (mask != shifted)
    return edge


def main() -> None:
    for p in (OUT_JSON, OUT_CSV, OUT_MD):
        if p.exists():
            raise FileExistsError(f"Refusing to overwrite: {p}")
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    records = source["acquisition"]["files"]
    if len(records) != 58:
        raise ValueError(f"Expected 58 tile-month source records, got {len(records)}")
    overall_base, overall_interior = Stats(), Stats()
    by_class_base = {c: Stats() for c in VALID_LWM}
    by_class_interior = {c: Stats() for c in VALID_LWM}
    by_month_base, by_month_interior = defaultdict(Stats), defaultdict(Stats)
    by_month_class = defaultdict(Stats)
    by_tile_interior = defaultdict(Stats)
    totals = {
        k: 0
        for k in (
            "pixel_months",
            "valid_radiance",
            "qa0_both",
            "same_valid_lwm",
            "qa0_same_lwm",
            "edge_excluded_from_qa0_same_lwm",
            "strict_interior_pairs",
        )
    }
    rows = []
    verified = []
    for rec in records:
        npz = (ROOT / rec["path"]).resolve()
        if ROOT.resolve() not in npz.parents or not npz.is_file():
            raise FileNotFoundError(npz)
        if npz.stat().st_size != rec["bytes"] or sha256(npz) != rec["sha256"]:
            raise ValueError(f"NOAA-20 subset hash/size mismatch: {rec['path']}")
        with np.load(npz, allow_pickle=False) as z:
            a = {k: z[k] for k in (RAD, QA, LWM, PLATFORM)}
        r0, r1, c0, c1 = WINDOWS[rec["tile"]]
        snpp_path = ROOT / "data/raw/rasters" / rec["snpp_comparison_granule_id"]
        if not snpp_path.is_file():
            raise FileNotFoundError(snpp_path)
        with h5py.File(snpp_path, "r") as h:
            g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            b = {k: g[k][r0 : r1 + 1, c0 : c1 + 1] for k in (RAD, QA, LWM, PLATFORM)}
        if any(a[k].shape != b[k].shape for k in a):
            raise ValueError(f"Shape mismatch: {rec['month']} {rec['tile']}")
        if not np.all(a[PLATFORM] == 1) or not np.all(b[PLATFORM] == 0):
            raise ValueError(
                f"Platform identity mismatch: {rec['month']} {rec['tile']}"
            )
        x, y = a[RAD], b[RAD]
        valid_rad = (
            np.isfinite(x)
            & np.isfinite(y)
            & (x >= 0)
            & (y >= 0)
            & (x != -999.9)
            & (y != -999.9)
        )
        qa0 = (a[QA] == 0) & (b[QA] == 0)
        both_lwm_valid = np.isin(a[LWM], VALID_LWM) & np.isin(b[LWM], VALID_LWM)
        same_lwm = a[LWM] == b[LWM]
        common = valid_rad & qa0 & both_lwm_valid & same_lwm
        edge_union = boundary(a[LWM]) | boundary(b[LWM])
        near_edge = binary_dilation(
            edge_union, structure=np.ones((3, 3), dtype=bool), iterations=1
        )
        strict = common & ~near_edge
        overall_base.add(x[common], y[common])
        overall_interior.add(x[strict], y[strict])
        by_month_base[rec["month"]].add(x[common], y[common])
        by_month_interior[rec["month"]].add(x[strict], y[strict])
        by_tile_interior[rec["tile"]].add(x[strict], y[strict])
        for code in VALID_LWM:
            m0 = common & (a[LWM] == code)
            m1 = strict & (a[LWM] == code)
            by_class_base[code].add(x[m0], y[m0])
            by_class_interior[code].add(x[m1], y[m1])
            by_month_class[(rec["month"], code)].add(x[m1], y[m1])
        counts = {
            "pixel_months": int(x.size),
            "valid_radiance": int(valid_rad.sum()),
            "qa0_both": int((valid_rad & qa0).sum()),
            "same_valid_lwm": int((valid_rad & both_lwm_valid & same_lwm).sum()),
            "qa0_same_lwm": int(common.sum()),
            "edge_excluded_from_qa0_same_lwm": int((common & near_edge).sum()),
            "strict_interior_pairs": int(strict.sum()),
        }
        for k, v in counts.items():
            totals[k] += v
        rows.append(
            {
                "month": rec["month"],
                "tile": rec["tile"],
                **counts,
                "base_bias": StatsValue(x[common], y[common], "bias"),
                "strict_bias": StatsValue(x[strict], y[strict], "bias"),
                "strict_mae": StatsValue(x[strict], y[strict], "mae"),
            }
        )
        verified.append(
            {
                "path": rec["path"],
                "sha256": rec["sha256"],
                "bytes": rec["bytes"],
                "month": rec["month"],
                "tile": rec["tile"],
            }
        )
    base, strict = overall_base.result(), overall_interior.result()
    class_results = {
        str(c): {
            "qa0_same_lwm_including_edges": by_class_base[c].result(),
            "qa0_same_lwm_interior_only": by_class_interior[c].result(),
        }
        for c in VALID_LWM
    }
    monthly_results = {
        m: {
            "qa0_same_lwm_including_edges": by_month_base[m].result(),
            "qa0_same_lwm_interior_only": by_month_interior[m].result(),
        }
        for m in sorted(by_month_base)
    }
    tile_results = {t: s.result() for t, s in by_tile_interior.items()}
    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "audit": "Strict paired QA0, identical valid Land/Water class, and exclusion of one-pixel neighborhoods around either platform's class boundaries",
        "scope": {
            "months": 29,
            "tile_month_pairs": len(verified),
            "tiles": sorted({v["tile"] for v in verified}),
            "pixel_grid": "same aligned monthly product grid",
            "valid_lwm_codes": list(VALID_LWM),
            "coastal_class_5_separate": True,
        },
        "filters": {
            "radiance": "finite, nonnegative, and not -999.9 fill on both platforms",
            "quality": "QA flag exactly 0 on both platforms",
            "land_water": "both masks valid (0,1,2,3,5) and exactly equal",
            "interior": "exclude every pixel within one 8-neighbor dilation of any valid class boundary in either platform mask; array edges do not wrap",
        },
        "counts": totals,
        "baseline_qa0_same_lwm": base,
        "strict_interior_qa0_same_lwm": strict,
        "by_common_land_water_class": class_results,
        "by_month": monthly_results,
        "by_tile_strict_interior": tile_results,
        "boundary_method": "Boundary pixel has at least one valid 8-neighbor with a different class. Boundary union is formed across NOAA-20 and SNPP, then dilated by one 8-neighbor pixel. Strict sample excludes the boundary and its immediate 8-neighbor ring.",
        "source_integrity": {
            "verified_noaa20_subset_records": len(verified),
            "expected": 58,
            "records": verified,
        },
        "interpretation": [
            "This paired subset removes QA flag differences, cross-platform LWM class disagreements, and one-pixel neighborhoods around class boundaries.",
            "The result is a sensitivity analysis of radiance consistency, not independent radiometric validation or proof of a calibration cause.",
            "Class 5 (coastal) is retained separately and is not merged into land or water.",
            "No additive, multiplicative, or class-specific correction is estimated or applied.",
        ],
        "platform_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
        "production_outputs_modified": False,
        "raw_inputs_modified": False,
    }
    with OUT_JSON.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write("\n")
    csv_rows = []
    for code in VALID_LWM:
        for population, stats in (
            ("qa0_same_lwm_including_edges", by_class_base[code]),
            ("strict_interior_qa0_same_lwm", by_class_interior[code]),
        ):
            csv_rows.append(
                {
                    "scope": "pooled",
                    "month": "ALL",
                    "tile": "ALL",
                    "lwm_class": code,
                    "population": population,
                    **stats.result(),
                }
            )
    for month in sorted(by_month_base):
        for code in VALID_LWM:
            csv_rows.append(
                {
                    "scope": "month_class",
                    "month": month,
                    "tile": "ALL",
                    "lwm_class": code,
                    "population": "strict_interior_qa0_same_lwm",
                    **by_month_class[(month, code)].result(),
                }
            )
    with OUT_CSV.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for row in csv_rows for k in row))
        )
        w.writeheader()
        w.writerows(csv_rows)
    lines = [
        "# NOAA-20 / Suomi-NPP strict QA0 common-mask interior radiance audit",
        "",
        "## Strict sample definition",
        "",
        "- QA=0 on both platforms.",
        "- Same valid Land/Water class on both platforms; classes 0, 1, 2, 3 and coastal 5 retained separately.",
        "- Exclude class-boundary pixels and their immediate 8-neighbour ring in either platform mask.",
        "- Both radiance values finite, nonnegative and non-fill.",
        "",
        "## Paired population counts",
        "",
        "| Population | Pixel-month pairs |",
        "|---|---:|",
    ]
    for k in (
        "valid_radiance",
        "qa0_both",
        "qa0_same_lwm",
        "edge_excluded_from_qa0_same_lwm",
        "strict_interior_pairs",
    ):
        lines.append(f"| {k} | {totals[k]:,} |")
    lines += [
        "",
        "## Pooled radiance metrics",
        "",
        "| Population | N | NOAA-20 mean | SNPP mean | Bias | MAE | RMSE | Pearson r |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, s in (
        ("QA0 + same LWM (including edges)", base),
        ("Strict interior", strict),
    ):
        lines.append(
            f"| {label} | {s['n']:,} | {s['noaa20_mean']:.6f} | {s['snpp_mean']:.6f} | {s['bias_noaa20_minus_snpp']:.6f} | {s['mae']:.6f} | {s['rmse']:.6f} | {s['pearson_r']:.6f} |"
        )
    lines += [
        "",
        "## Strict interior metrics by Land/Water class",
        "",
        "| Class | N | Bias | MAE | RMSE | Pearson r |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for code in VALID_LWM:
        s = by_class_interior[code].result()
        lines.append(
            f"| {code} | {s['n']:,} | {s['bias_noaa20_minus_snpp'] if s['bias_noaa20_minus_snpp'] is not None else 'NA'} | {s['mae'] if s['mae'] is not None else 'NA'} | {s['rmse'] if s['rmse'] is not None else 'NA'} | {s['pearson_r'] if s['pearson_r'] is not None else 'NA'} |"
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "Compare the strict interior result with the nested QA0 + same-class baseline to quantify sensitivity to boundary exclusion. Persistence of a negative bias indicates that mask-boundary disagreement alone cannot explain the platform difference. This remains a same-family cross-platform consistency audit, not independent calibration validation. No correction, mask substitution, or production update was made; the platform gate remains open.",
        "",
        "## Reproduction",
        "",
        "- Script: `scripts/audit_noaa20_strict_qa0_common_lwm_interior.py`",
        "- JSON: `noaa20_strict_qa0_common_lwm_interior_radiance_audit.json`",
        "- CSV: `noaa20_strict_qa0_common_lwm_interior_radiance_by_month_class.csv`",
        "",
    ]
    with OUT_MD.open("x", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print(
        json.dumps(
            {
                "status": "PASS",
                "counts": totals,
                "baseline": base,
                "strict_interior": strict,
                "by_class": {
                    k: v["qa0_same_lwm_interior_only"] for k, v in class_results.items()
                },
                "platform_gate": result["platform_gate"],
                "production_outputs_modified": False,
            },
            indent=2,
        )
    )


def StatsValue(x: np.ndarray, y: np.ndarray, key: str):
    s = Stats()
    s.add(x, y)
    return s.result()[{"bias": "bias_noaa20_minus_snpp", "mae": "mae"}[key]]


if __name__ == "__main__":
    main()
