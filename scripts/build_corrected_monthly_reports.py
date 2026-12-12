from pathlib import Path
import os
import shutil
import re
import hashlib
import json
import datetime

ROOT = Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
trees = ["data/processed/spatial_pilot", "data/processed/viirs"]
out = ROOT / "data/readiness/project_closure_2026_11/corrected_monthly_reports"


def _build_into(output_dir: Path) -> None:
    terms = [
        "High Quality",
        "cloud-free observations",
        "cloud-free Num",
        "cloud-free",
        "strictly requires cloud-free",
        "PROCESSED_AND_VALIDATED",
    ]
    repls = [
        ("Q0 (High Quality, Num > 3)", "Q0 (Good)"),
        ("Q0 (High Quality)", "Q0 (Good)"),
        ("High Quality", "Good"),
        ("retrieved at high quality ($Q=0$)", "classified as QA=0 (Good)"),
        ("retrieved at high quality", "classified as QA=0 (Good)"),
        ("high quality", "Good"),
        (
            "High quality retrieval; strictly requires cloud-free `Num > 3`",
            "QA=0 (Good) is the product quality class; Num is a separate observation-count field.",
        ),
        (
            "Poor quality retrieval; includes `Num 1-3` and degraded `Num > 3`",
            "QA=1 (Poor); Num is a separate observation-count field.",
        ),
        (
            "Gap-filled retrieval; assigned when cloud-free `Num = 0`",
            "QA=2 (Gap-Filled); Num is a separate observation-count field.",
        ),
        ("Q2 (Gap-Filled Climatology)", "Q2 (Gap-Filled)"),
        (
            "**PROCESSED_AND_VALIDATED**",
            "**PROCESSED_AND_VALIDATED** (historical processing/technical status only; not independent scientific or causal validation, and not ministry approval)",
        ),
        (
            "**`PROCESSED_AND_VALIDATED`**",
            "**`PROCESSED_AND_VALIDATED`** (historical processing/technical status only; not independent scientific or causal validation, and not ministry approval)",
        ),
        (
            "**Status**: PROCESSED_AND_VALIDATED",
            "**Status**: PROCESSED_AND_VALIDATED (historical processing/technical status only; not independent scientific or causal validation, and not ministry approval)",
        ),
        (
            "cloud-free observations",
            "observations used in the temporal radiance composite",
        ),
        (
            "cloud-free observation count",
            "observation count used in the temporal radiance composite",
        ),
        ("cloud-free Num", "Num"),
        (
            "strictly requires cloud-free",
            "QA and Num are separate fields; no threshold mapping is assumed",
        ),
    ]
    items = []
    for tree in trees:
        base = ROOT / tree
        for d in sorted(base.iterdir()):
            if not d.is_dir() or not re.fullmatch(r"20\d{2}_\d{2}", d.name):
                continue
            for src in sorted(d.glob("*.md")):
                original = src.read_text(encoding="utf-8", errors="ignore")
                if not any(t.lower() in original.lower() for t in terms):
                    continue
                updated = original
                counts = {}
                for old, new in repls:
                    n = updated.count(old)
                    if n:
                        updated = updated.replace(old, new)
                        counts[old] = n
                if updated == original:
                    continue
                rel = src.relative_to(ROOT)
                dest = output_dir / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                banner = "> CORRECTED COPY â€” Original historical report preserved. QA/Num wording corrected where applicable. Any PROCESSED_AND_VALIDATED status is historical processing/technical status only, not scientific or causal validation and not ministry approval.\n\n"
                dest.write_text(banner + updated, encoding="utf-8")
                items.append(
                    {
                        "source": str(rel).replace("\\", "/"),
                        "source_sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
                        "corrected_copy": str(dest.relative_to(ROOT)).replace(
                            "\\", "/"
                        ),
                        "corrected_sha256": hashlib.sha256(
                            dest.read_bytes()
                        ).hexdigest(),
                        "replacement_counts": counts,
                    }
                )
    manifest = {
        "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "corrected_report_count": len(items),
        "policy": "Corrected copies only. Historical source reports remain untouched. Changes are limited to QA class wording and Num/cloud-free terminology; no numeric values changed.",
        "files": items,
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print("corrected reports", len(items), "outputs", output_dir)
    for x in items:
        print(x["source"], "->", x["corrected_copy"], x["replacement_counts"])


def main() -> None:
    if out.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing corrected-report directory: {out}"
        )
    staging = out.with_name(out.name + ".building")
    if staging.exists():
        raise FileExistsError(
            f"Refusing to reuse existing corrected-report staging directory: {staging}"
        )
    staging.mkdir(parents=False, exist_ok=False)
    try:
        _build_into(staging)
        if out.exists():
            raise FileExistsError(
                f"Refusing to overwrite existing corrected-report directory: {out}"
            )
        os.replace(staging, out)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


if __name__ == "__main__":
    main()
