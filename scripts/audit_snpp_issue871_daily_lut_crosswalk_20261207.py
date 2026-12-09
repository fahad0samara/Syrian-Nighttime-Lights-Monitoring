from __future__ import annotations
import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from threading import local
import requests

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "data/readiness/project_closure_2026_11"
SOURCE = (
    C
    / "vnp46_lut_cmr_provenance_reconciliation_2026_12_05/vnp46_lut_cmr_provenance_daily_records_2026_12_05.csv"
)
OUT = C / "snpp_issue871_daily_lut_full_crosswalk_2026_12_07"
STAGE = C / "snpp_issue871_daily_lut_full_crosswalk_2026_12_07.staging"
THREAD = local()
DNB_RE = re.compile(r"VNP02DNB\.A\d{7}\.\d{4}\.\d{3}\.\d{13}\.nc")
LUT_RE = re.compile(r"_(v\d+(?:\.\d+)+_\d{8})_vcst\.nc$")


def token():
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            if k.strip() == "EARTHDATA_TOKEN" and v.strip().strip("\"'"):
                return v.strip().strip("\"'")
    raise RuntimeError("EARTHDATA_TOKEN missing")


def get(url, tok):
    if not hasattr(THREAD, "session"):
        THREAD.session = requests.Session()
        THREAD.session.headers.update({"Authorization": f"Bearer {tok}"})
    r = THREAD.session.get(url, timeout=(10, 45))
    r.raise_for_status()
    b = r.content
    if b"Attributes {" not in b:
        raise ValueError("Response is not a DAS document: " + url)
    return b


def attr(text, name):
    m = re.search(r"String\s+" + re.escape(name) + r'\s+"([^"]*)"\s*;', text, re.I)
    return m.group(1) if m else ""


def daypath(granule):
    m = re.search(r"\.A(\d{4})(\d{3})\.", granule)
    if not m:
        raise ValueError("Bad granule date: " + granule)
    return m.group(1), m.group(2)


def url_for(product, granule):
    y, d = daypath(granule)
    return f"https://ladsweb.modaps.eosdis.nasa.gov/opendap/RemoteResources/laads/allData/5200/{product}/{y}/{d}/{granule}.das"


def lut_names(source):
    return [
        x.strip()
        for x in source.split(",")
        if x.strip().startswith("VIIRS_NPP_")
        and "_LUT_" in x.strip()
        and x.strip().endswith(".nc")
    ]


def parse_lut(name):
    m = LUT_RE.search(name)
    if not m:
        raise ValueError("Unrecognized LUT filename: " + name)
    return name.split("_LUT_", 1)[0].removeprefix("VIIRS_NPP_"), m.group(1)


def read_inventory():
    with SOURCE.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    rows = [
        r
        for r in rows
        if r["product"] == "VNP46A1"
        and "2024-08-13" <= r["local_input_date"] <= "2024-09-28"
    ]
    ids = [r["producer_granule_id"] for r in rows]
    dates = {r["local_input_date"] for r in rows}
    if len(rows) != 92 or len(set(ids)) != 92 or len(dates) != 46:
        raise ValueError(
            f"Expected 92 unique A1 producer granules/46 dates; got {len(rows)}/{len(set(ids))}/{len(dates)}"
        )
    return sorted(rows, key=lambda r: (r["local_input_date"], r["producer_granule_id"]))


def fetch_daily(rows, tok, smoke=False):
    selected = rows[:1] if smoke else rows
    out = []
    errors = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {
            pool.submit(get, url_for("VNP46A1", r["producer_granule_id"]), tok): r
            for r in selected
        }
        for fut in as_completed(futures):
            r = futures[fut]
            try:
                b = fut.result()
                t = b.decode("utf-8", "replace")
                refs = sorted(set(DNB_RE.findall(attr(t, "InputPointer"))))
                if not refs:
                    refs = sorted(set(DNB_RE.findall(t)))
                if not refs:
                    raise ValueError("No VNP02DNB refs in daily InputPointer")
                out.append(
                    {
                        "date": r["local_input_date"],
                        "a1_granule": r["producer_granule_id"],
                        "a1_das_sha256": hashlib.sha256(b).hexdigest(),
                        "a1_pge_version": attr(t, "PGEVersion"),
                        "dnb_sdr_refs": refs,
                        "_body": b,
                    }
                )
            except Exception as e:
                errors.append(
                    {
                        "granule": r["producer_granule_id"],
                        "error": f"{type(e).__name__}: {e}",
                    }
                )
    if errors:
        raise RuntimeError(
            json.dumps({"daily_errors": errors[:10], "count": len(errors)})
        )
    return sorted(out, key=lambda r: (r["date"], r["a1_granule"]))


def fetch_sdr(daily, tok, smoke=False):
    inventory = {}
    for r in daily:
        for granule in r["dnb_sdr_refs"]:
            inventory.setdefault(granule, {"date": r["date"], "a1_granules": []})
            inventory[granule]["a1_granules"].append(r["a1_granule"])
    items = list(sorted(inventory.items()))
    if smoke:
        items = items[:1]
    out = []
    errors = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(get, url_for("VNP02DNB", g), tok): g for g, _ in items}
        for fut in as_completed(futures):
            g = futures[fut]
            try:
                b = fut.result()
                t = b.decode("utf-8", "replace")
                src = attr(t, "source")
                hist = attr(t, "history")
                names = lut_names(src)
                if not src or not hist or not names:
                    raise ValueError("Missing source/history/LUT metadata")
                parsed = [parse_lut(n) for n in names]
                out.append(
                    {
                        "sdr_granule": g,
                        "date": inventory[g]["date"],
                        "a1_granules": ";".join(
                            sorted(set(inventory[g]["a1_granules"]))
                        ),
                        "pge_name": attr(t, "PGE_Name"),
                        "pge_version": attr(t, "PGEVersion"),
                        "algorithm_version": attr(t, "AlgorithmVersion"),
                        "production_time": attr(t, "ProductionTime"),
                        "history": hist,
                        "lut_count": len(names),
                        "lut_filenames": ";".join(names),
                        "lut_families": ";".join(x[0] for x in parsed),
                        "lut_versions": ";".join(x[1] for x in parsed),
                        "das_sha256": hashlib.sha256(b).hexdigest(),
                        "_body": b,
                    }
                )
            except Exception as e:
                errors.append({"granule": g, "error": f"{type(e).__name__}: {e}"})
    if errors:
        raise RuntimeError(
            json.dumps({"sdr_errors": errors[:15], "count": len(errors)})
        )
    return sorted(out, key=lambda r: (r["date"], r["sdr_granule"])), len(inventory)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()
    rows = read_inventory()
    tok = token()
    daily = fetch_daily(rows, tok, args.smoke)
    sdr, total = fetch_sdr(daily, tok, args.smoke)
    if args.smoke:
        print(
            json.dumps(
                {
                    "mode": "SMOKE",
                    "daily_granules_tested": len(daily),
                    "daily_dnb_refs": sum(len(x["dnb_sdr_refs"]) for x in daily),
                    "sdr_granules_tested": len(sdr),
                    "sdr_lut_versions": sorted(
                        {v for r in sdr for v in r["lut_versions"].split(";")}
                    ),
                    "daily_sample": {k: v for k, v in daily[0].items() if k != "_body"},
                    "sdr_sample": {k: v for k, v in sdr[0].items() if k != "_body"},
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    if OUT.exists() or STAGE.exists():
        raise FileExistsError("Output/staging already exists; refusing overwrite")
    if len(daily) != 92:
        raise ValueError(f"Expected 92 daily DAS records, got {len(daily)}")
    if len(sdr) != total:
        raise ValueError(f"SDR reconciliation mismatch: {len(sdr)} vs {total}")
    STAGE.mkdir()
    (STAGE / "daily_das_snapshots").mkdir()
    (STAGE / "sdr_das_snapshots").mkdir()
    daily_rows = []
    for r in daily:
        name = r["a1_granule"] + ".das"
        b = r.pop("_body")
        if hashlib.sha256(b).hexdigest() != r["a1_das_sha256"]:
            raise ValueError("Daily DAS changed between retrievals: " + name)
        (STAGE / "daily_das_snapshots" / name).write_bytes(b)
        daily_rows.append(
            {
                **r,
                "dnb_sdr_refs": ";".join(r["dnb_sdr_refs"]),
                "snapshot": "daily_das_snapshots/" + name,
            }
        )
    sdr_rows = []
    for r in sdr:
        b = r.pop("_body")
        if hashlib.sha256(b).hexdigest() != r["das_sha256"]:
            raise ValueError("SDR DAS changed between retrievals: " + r["sdr_granule"])
        name = r["sdr_granule"] + ".das"
        (STAGE / "sdr_das_snapshots" / name).write_bytes(b)
        sdr_rows.append({**r, "snapshot": "sdr_das_snapshots/" + name})

    def write_csv(name, records):
        with (STAGE / name).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(records[0]))
            w.writeheader()
            w.writerows(records)

    write_csv("daily_a1_inputpointer_crosswalk.csv", daily_rows)
    write_csv("dnb_sdr_lut_crosswalk.csv", sdr_rows)
    versions = Counter()
    families = Counter()
    for r in sdr:
        for f, v in zip(r["lut_families"].split(";"), r["lut_versions"].split(";")):
            versions[v] += 1
            families[f + "|" + v] += 1
    summary = {
        "audit": "Full SNPP daily VNP46A1 to VNP02DNB source-LUT crosswalk for NASA LDOPE issue 871 A1 window",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "a1_window": ["2024-08-13", "2024-09-28"],
        "daily_a1_granules": len(daily),
        "unique_a1_dates": len({r["date"] for r in daily}),
        "daily_dnb_sdr_references": sum(len(r["dnb_sdr_refs"]) for r in daily),
        "unique_dnb_sdr_granules": total,
        "matched_sdr_das_records": len(sdr),
        "lut_file_reference_counts": dict(versions),
        "lut_family_version_counts": dict(families),
        "known_issue_lut_v3_1_0_35_sdr_count": sum(
            "v3.1.0.35_20240809" in r["lut_versions"] for r in sdr
        ),
        "later_lut_v3_1_0_36_sdr_count": sum(
            "v3.1.0.36_20240913" in r["lut_versions"] for r in sdr
        ),
        "daily_a1_pge_versions": dict(Counter(r["a1_pge_version"] for r in daily)),
        "all_daily_and_sdr_das_sha256_verified": True,
        "full_science_granules_downloaded": 0,
        "raw_or_production_data_modified": False,
        "interpretation": "Direct source-LUT filenames from the InputPointer-linked VNP02DNB SDR granules establish the calibration LUTs named by the L1B inputs for these daily VNP46A1 tiles. This does not by itself prove whether LAADS reprocessed the higher-level daily/monthly Black Marble products after the LUT change; A1 granule identity and its InputPointer chain must be paired with processing timestamps and issue reprocessing evidence. The LDOPE issue page still has no public closure confirmation.",
    }
    (STAGE / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (STAGE / "README.md").write_text(
        "# Full SNPP issue-871 daily LUT crosswalk\n\nRead-only metadata-only lineage for all 92 VNP46A1 tile granules across 46 dates in the NASA issue-871 A1 window. Every unique VNP02DNB SDR granule named in the daily InputPointer is matched to its OPeNDAP DAS source and history attributes; exact LUT filenames and snapshot hashes are preserved. No science payloads downloaded and no raw or production data modified.\n\n"
        + json.dumps(summary, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    hashes = []
    for p in sorted(STAGE.rglob("*")):
        if p.is_file():
            hashes.append(
                {
                    "path": p.relative_to(STAGE).as_posix(),
                    "size_bytes": p.stat().st_size,
                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                }
            )
    (STAGE / "artifact_hashes.json").write_text(
        json.dumps({"artifacts": hashes}, indent=2) + "\n", encoding="utf-8"
    )
    STAGE.rename(OUT)
    print(
        json.dumps(
            {
                "mode": "FULL",
                "output": str(OUT),
                "daily_a1_granules": len(daily),
                "unique_dnb_sdr_granules": total,
                "lut_file_reference_counts": dict(versions),
                "known_issue_lut_sdr_count": summary[
                    "known_issue_lut_v3_1_0_35_sdr_count"
                ],
                "later_lut_sdr_count": summary["later_lut_v3_1_0_36_sdr_count"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
