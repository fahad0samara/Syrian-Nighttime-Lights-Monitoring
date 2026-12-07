from pathlib import Path
from datetime import datetime
import re
import csv

R = Path(r".")
raw = R / "data/raw/rasters"
out = R / "data/processed/release_candidate_2026_11"


def main():
    try:
        from .safe_audit_outputs import ensure_outputs_absent
    except ImportError:  # Direct execution
        from safe_audit_outputs import ensure_outputs_absent
    ensure_outputs_absent((out / "radiance_raw_value_domain_audit.csv",))

    import h5py
    import numpy as np

    rows = []
    for p in sorted(raw.glob("VNP46A3.A*.h5")):
        m = re.search(r"VNP46A3\.A(\d{4})(\d{3})\.(h2[12]v05)\.002\.", p.name)
        if not m:
            continue
        mo = datetime.strptime(m.group(1) + m.group(2), "%Y%j").strftime("%Y_%m")
        with h5py.File(p, "r") as h:
            ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            for key in [
                "AllAngle_Composite_Snow_Free",
                "AllAngle_Composite_Snow_Covered",
            ]:
                a = ds[key][:]
                fill = a == np.float32(-999.9)
                finite = np.isfinite(a)
                valid = finite & ~fill
                rows.append(
                    {
                        "month": mo,
                        "tile": m.group(3),
                        "layer": key,
                        "fill_exact": int(fill.sum()),
                        "nonfinite": int((~finite).sum()),
                        "finite_nonfill_negative": int((valid & (a < 0)).sum()),
                        "finite_nonfill_below_minus900": int(
                            (valid & (a < -900)).sum()
                        ),
                        "min_finite_nonfill": float(a[valid].min())
                        if valid.any()
                        else None,
                        "max_finite_nonfill": float(a[valid].max())
                        if valid.any()
                        else None,
                    }
                )
    with (out / "radiance_raw_value_domain_audit.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(
        "records",
        len(rows),
        "negative nonfill",
        sum(x["finite_nonfill_negative"] for x in rows),
        "below -900",
        sum(x["finite_nonfill_below_minus900"] for x in rows),
    )


if __name__ == "__main__":
    main()
