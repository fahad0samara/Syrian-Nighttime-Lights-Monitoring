from pathlib import Path
from datetime import datetime
import shutil
import hashlib
import json
import ast

ROOT = Path(r".")
SCRIPTS = ROOT / "scripts"
BACK = (
    ROOT
    / "data/readiness/project_closure_2026_11"
    / ("source_backups_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
)


def main():
    if BACK.exists():
        raise FileExistsError(
            f"Refusing to reuse existing correction backup directory: {BACK}"
        )
    BACK.mkdir(parents=True, exist_ok=False)
    monthly = sorted(SCRIPTS.glob("spatial_pilot_20*.py"))
    if len(monthly) != 29:
        raise SystemExit(f"Expected 29 monthly scripts, found {len(monthly)}")
    targets = monthly + [SCRIPTS / "process_pilot_pipeline.py"]
    repls = [
        (
            "fills = np.isclose(rad_cells, -999.9, atol=1e-3)",
            "fills = (rad_cells == np.float32(-999.9))",
        ),
        (
            "(rad_cells < 0.0) | np.isnan(rad_cells) | np.isinf(rad_cells)",
            "(rad_cells == np.float32(-999.9)) | (~np.isfinite(rad_cells))",
        ),
        (
            "(r_cells < 0.0) | np.isnan(r_cells) | np.isinf(r_cells)",
            "(r_cells == np.float32(-999.9)) | (~np.isfinite(r_cells))",
        ),
        (
            "(nat_rad_all < 0.0) | np.isnan(nat_rad_all) | np.isinf(nat_rad_all)",
            "(nat_rad_all == np.float32(-999.9)) | (~np.isfinite(nat_rad_all))",
        ),
        (
            "(nat_snow_all < 0.0) | np.isnan(nat_snow_all) | np.isinf(nat_snow_all)",
            "(nat_snow_all == np.float32(-999.9)) | (~np.isfinite(nat_snow_all))",
        ),
        (
            "(s_cells < 0.0) | np.isnan(s_cells) | np.isinf(s_cells)",
            "(s_cells == np.float32(-999.9)) | (~np.isfinite(s_cells))",
        ),
        (
            "rad_fill_all = (nat_rad_all < 0.0)",
            "rad_fill_all = (nat_rad_all == np.float32(-999.9)) | (~np.isfinite(nat_rad_all))",
        ),
        (
            '"fill_definition": "value < 0.0 (documented -999.9)"',
            '"fill_definition": "exact float32 Fill value -999.9 or non-finite"',
        ),
        ("Fill (< 0.0)", "Fill (exact -999.9 or non-finite)"),
        (
            "Exclude Fill (< 0.0) from valid-radiance statistics",
            "Exclude exact Fill (-999.9) and non-finite values from valid-radiance statistics",
        ),
        ("$R < 0.0$ or non-finite", "exact Fill (-999.9) or non-finite"),
        ("Q0 (High Quality, Num > 3)", "Q0 (Good)"),
        ("Q0 (High Quality)", "Q0 (Good)"),
        ("High Quality", "Good"),
        (
            "High quality retrieval; strictly requires cloud-free Num > 3",
            "QA=0 (Good) is a product quality class; Num is a separate observation-count field",
        ),
        (
            "All Q0 cells strictly have Num > 3: PASS",
            "QA and Num are independent product fields; no threshold equivalence is assumed",
        ),
        ("retrieved at high quality ($Q=0$)", "classified as QA=0 (Good)"),
        (
            "cloud-free observations",
            "observations used in the temporal radiance composite",
        ),
        ("cloud-free Num", "Num"),
        (
            "assigned when cloud-free Num = 0",
            "observed with Num = 0 in this record; Num does not define QA",
        ),
        ("Deir ez-Zor Industrial Site", "Deir ez-Zor tracking pixel"),
        ("Deir ez-Zor industrial site", "Deir ez-Zor tracking pixel"),
        ("Deir ez-Zor Industrial Flare Site", "Deir ez-Zor tracking pixel"),
        ("Homs Refinery Flare Site", "Homs tracking pixel"),
        ("Homs refinery flare site", "Homs tracking pixel"),
        ("| **Q0** | High Quality |", "| **Q0** | Good |"),
    ]
    log = []
    for p in targets:
        original = p.read_text(encoding="utf-8")
        backup = BACK / p.name
        shutil.copy2(p, backup)
        before = hashlib.sha256(p.read_bytes()).hexdigest()
        updated = original
        counts = {}
        for old, new in repls:
            n = updated.count(old)
            if n:
                updated = updated.replace(old, new)
                counts[old] = n
        if p.name == "process_pilot_pipeline.py":
            updated = updated.replace(
                "Good quality (QA=0, radiance > -900): >3 clear observations used in composite",
                "QA=0 is the product Good class; Num is a separate observation-count field, not a QA threshold.",
            )
            updated = updated.replace(
                "Poor quality (QA=1, radiance > -900): <=3 clear observations used",
                "QA=1 is Poor; Num does not define the QA class.",
            )
            updated = updated.replace(
                "snow_valid = (~np.isnan(snow_sub)) & (snow_sub > -900.0) & (snow_sub > 0)",
                "snow_valid = np.isfinite(snow_sub) & (snow_sub != np.float32(-999.9))",
            )
        if updated != original:
            ast.parse(updated)
            p.write_text(updated, encoding="utf-8")
        after = hashlib.sha256(p.read_bytes()).hexdigest()
        log.append(
            {
                "path": str(p.relative_to(ROOT)),
                "backup": str(backup.relative_to(ROOT)),
                "sha256_before": before,
                "sha256_after": after,
                "changed": updated != original,
                "replacement_counts": counts,
            }
        )
    (BACK / "backup_manifest.json").write_text(
        json.dumps(log, indent=2), encoding="utf-8"
    )
    print("Backup directory:", BACK)
    print(
        "Files backed up:", len(log), "files changed:", sum(x["changed"] for x in log)
    )
    for x in log:
        if x["changed"]:
            print(
                x["path"],
                "replacements",
                sum(x["replacement_counts"].values()),
                "sha256",
                x["sha256_after"],
            )


if __name__ == "__main__":
    main()
