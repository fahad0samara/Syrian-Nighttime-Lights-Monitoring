from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
)
SOURCE_JSON = EVIDENCE / "noaa20_syria_monthly_subsets_2023_01_2025_05.json"
OUT_JSON = EVIDENCE / "noaa20_syria_monthly_subset_qa_lwm_crosswalk.json"
OUT_CSV = EVIDENCE / "noaa20_syria_monthly_subset_qa_lwm_crosswalk.csv"
WINDOWS = {"h21v05": (720, 1919, 1200, 2399), "h22v05": (720, 1919, 0, 719)}
RAD = "AllAngle_Composite_Snow_Free"
QA = RAD + "_Quality"
LWM = "Land_Water_Mask"
NUM = RAD + "_Num"


def main() -> None:
    if OUT_JSON.exists() or OUT_CSV.exists():
        raise FileExistsError("Refusing to overwrite existing QA/LWM crosswalk.")
    source = json.loads(SOURCE_JSON.read_text(encoding="utf-8"))
    qa_pairs = Counter()
    lwm_pairs = Counter()
    qa_lwm = Counter()
    strata = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    fill = Counter()
    num_hist = {"noaa20": Counter(), "snpp": Counter()}
    month_qa = defaultdict(Counter)
    for record in source["acquisition"]["files"]:
        npz = ROOT / record["path"]
        with np.load(npz, allow_pickle=False) as archive:
            a = {name: archive[name] for name in archive.files}
        r0, r1, c0, c1 = WINDOWS[record["tile"]]
        granule = ROOT / "data/raw/rasters" / record["snpp_comparison_granule_id"]
        with h5py.File(granule, "r") as h:
            g = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            b = {name: g[name][r0 : r1 + 1, c0 : c1 + 1] for name in a}
        va, vb = a[RAD], b[RAD]
        valid = np.isfinite(va) & np.isfinite(vb) & (va >= 0) & (vb >= 0)
        qa0, qa1 = a[QA], b[QA]
        la, lb = a[LWM], b[LWM]
        for (x, y), n in zip(
            *np.unique(
                np.stack((qa0.ravel(), qa1.ravel()), axis=1), axis=0, return_counts=True
            )
        ):
            qa_pairs[(int(x), int(y))] += int(n)
            month_qa[record["month"]][f"{int(x)}>{int(y)}"] += int(n)
        for (x, y), n in zip(
            *np.unique(
                np.stack((la.ravel(), lb.ravel()), axis=1), axis=0, return_counts=True
            ),
        ):
            lwm_pairs[(int(x), int(y))] += int(n)
        for (q0, q1, l0), n in zip(
            *np.unique(
                np.stack((qa0.ravel(), qa1.ravel(), la.ravel()), axis=1),
                axis=0,
                return_counts=True,
            )
        ):
            qa_lwm[(int(q0), int(q1), int(l0))] += int(n)
        for name, arr in (("noaa20", a), ("snpp", b)):
            num_hist[name].update(map(int, arr[NUM].ravel()))
            fill[name] += int(np.count_nonzero(arr[RAD] == -999.9))
        for code in (0, 1, 2, 3, 5):
            for qcode in (0, 1, 2):
                mask = valid & (la == code) & (qa0 == qcode) & (qa1 == qcode)
                x = va[mask].astype(np.float64)
                y = vb[mask].astype(np.float64)
                s = strata[(code, qcode)]
                if len(x):
                    s[0] += len(x)
                    s[1] += float(np.sum(x - y))
                    s[2] += float(np.sum(np.abs(x - y)))
                    s[3] += float(np.sum(x))
    rows = []
    for (q0, q1), n in sorted(qa_pairs.items()):
        rows.append(
            {
                "table": "quality_flag_transition",
                "noaa20_code": q0,
                "snpp_code": q1,
                "land_water_code": "",
                "pixel_count": n,
            }
        )
    for (l0, l1), n in sorted(lwm_pairs.items()):
        rows.append(
            {
                "table": "land_water_transition",
                "noaa20_code": l0,
                "snpp_code": l1,
                "land_water_code": "",
                "pixel_count": n,
            }
        )
    for (q0, q1, l0), n in sorted(qa_lwm.items()):
        if q0 != 255 and q1 != 255 and l0 != 255:
            rows.append(
                {
                    "table": "qa_pair_by_noaa20_lwm",
                    "noaa20_code": q0,
                    "snpp_code": q1,
                    "land_water_code": l0,
                    "pixel_count": n,
                }
            )
    for (land, quality), s in sorted(strata.items()):
        n, sdiff, sabs, sx = s
        rows.append(
            {
                "table": "radiance_same_quality_and_lwm",
                "noaa20_code": quality,
                "snpp_code": quality,
                "land_water_code": land,
                "pixel_count": n,
                "bias_noaa20_minus_snpp": sdiff / n if n else None,
                "mae": sabs / n if n else None,
                "noaa20_mean": sx / n if n else None,
            }
        )
    with OUT_CSV.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for row in rows for k in row))
        )
        w.writeheader()
        w.writerows(rows)
    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "All 58 monthly NOAA-20/Suomi-NPP subset pairs; full 66,816,000 pixel-month footprint",
        "quality_flag_transition_counts": {
            f"{a}>{b}": n for (a, b), n in sorted(qa_pairs.items())
        },
        "land_water_transition_counts": {
            f"{a}>{b}": n for (a, b), n in sorted(lwm_pairs.items())
        },
        "land_water_transition_mismatch_total": sum(
            n for (a, b), n in lwm_pairs.items() if a != b
        ),
        "quality_transition_mismatch_total": sum(
            n for (a, b), n in qa_pairs.items() if a != b
        ),
        "radiance_fill_counts": dict(fill),
        "observation_count_histograms": {
            k: {str(a): n for a, n in sorted(v.items())} for k, v in num_hist.items()
        },
        "radiance_by_same_quality_and_noaa20_lwm": {
            f"lwm{land}_qa{quality}": {
                "n": s[0],
                "bias_noaa20_minus_snpp": s[1] / s[0] if s[0] else None,
                "mae": s[2] / s[0] if s[0] else None,
                "noaa20_mean": s[3] / s[0] if s[0] else None,
            }
            for (land, quality), s in sorted(strata.items())
        },
        "month_quality_transition_counts": {
            m: {k: int(v) for k, v in sorted(c.items())}
            for m, c in sorted(month_qa.items())
        },
        "qa_semantics": "0=good quality, 1=poor quality, 2=gap-filled, 255=fill; see NASA Collection 2 Black Marble User Guide.",
        "lwm_semantics": "0=land/desert, 1=land/no desert, 2=inland water, 3=sea water, 5=coastal, 255=fill.",
        "radiance_semantics": "Monthly snow-free radiance is float in Collection 2; retain physical values without an integer 0.1 scale factor.",
        "source_audit": "NOAA-20 vs Suomi-NPP same product family; QA and LWM transitions are separately tabulated; no correction applied.",
        "platform_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
        "production_outputs_modified": False,
    }
    with OUT_JSON.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(
        json.dumps(
            {
                "status": "PASS",
                "qa_mismatch": result["quality_transition_mismatch_total"],
                "lwm_mismatch": result["land_water_transition_mismatch_total"],
                "qa_transitions": result["quality_flag_transition_counts"],
                "lwm_transitions": result["land_water_transition_counts"],
                "radiance_by_lwm_qa": result["radiance_by_same_quality_and_noaa20_lwm"],
                "num_hist": result["observation_count_histograms"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
