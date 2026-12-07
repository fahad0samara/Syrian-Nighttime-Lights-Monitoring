from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/readiness/project_closure_2026_11"
OUT = BASE / "vnp46a3_lut_event_exposure_reconciliation_2026_12_05_v2"


def build() -> dict[str, bytes]:
    daily_path = BASE / "vnp46a3_inputpointer_daily_inputs_v2.csv"
    monthly_path = BASE / "vnp46a3_inputpointer_event_overlap_monthly_v2.csv"
    sample_path = BASE / "vnp46_l1b_lut_lineage_sample_audit_2026_12_05.json"
    rows = list(csv.DictReader(daily_path.open(encoding="utf-8-sig", newline="")))
    monthly = list(csv.DictReader(monthly_path.open(encoding="utf-8-sig", newline="")))
    sample = json.loads(sample_path.read_text(encoding="utf-8-sig"))
    windows = {
        "NASA_LDOPE_871_VNP46A1": ("2024-08-13", "2024-09-28"),
        "NASA_LDOPE_871_VNP46A2": ("2024-08-13", "2024-10-05"),
        "NASA_LDOPE_24269_GEOLOCATION_DEGRADED": ("2024-09-24", "2024-09-27"),
        "NASA_LDOPE_24269_GEOLOCATION_FINAL_OUTAGE": ("2024-09-26", "2024-09-27"),
    }
    a1 = tuple(map(date.fromisoformat, windows["NASA_LDOPE_871_VNP46A1"]))
    a2 = tuple(map(date.fromisoformat, windows["NASA_LDOPE_871_VNP46A2"]))
    geo_degraded = tuple(
        map(date.fromisoformat, windows["NASA_LDOPE_24269_GEOLOCATION_DEGRADED"])
    )
    geo_final = tuple(
        map(date.fromisoformat, windows["NASA_LDOPE_24269_GEOLOCATION_FINAL_OUTAGE"])
    )
    detail = []
    for item in monthly:
        subset = [
            r for r in rows if r["month"] == item["month"] and r["tile"] == item["tile"]
        ]
        record = {
            "month": item["month"],
            "tile": item["tile"],
            "monthly_granule": item["monthly_granule"],
        }
        for product, window in (("VNP46A1", a1), ("VNP46A2", a2)):
            selected = [r for r in subset if r["product"] == product]
            dates = sorted({date.fromisoformat(r["input_date"]) for r in selected})
            overlap = [d for d in dates if window[0] <= d <= window[1]]
            record[f"{product}_input_dates"] = len(dates)
            record[f"{product}_issue_window_input_dates"] = len(overlap)
            record[f"{product}_issue_window_dates"] = ";".join(
                d.isoformat() for d in overlap
            )
            record[f"{product}_input_production_dates"] = ";".join(
                sorted(
                    {
                        r["input_production_date"]
                        for r in selected
                        if r["input_production_date"]
                    }
                )
            )
            degraded_dates = [
                d for d in dates if geo_degraded[0] <= d <= geo_degraded[1]
            ]
            final_dates = [d for d in dates if geo_final[0] <= d <= geo_final[1]]
            record[f"{product}_geolocation_degraded_window_input_dates"] = len(
                degraded_dates
            )
            record[f"{product}_geolocation_degraded_window_dates"] = ";".join(
                d.isoformat() for d in degraded_dates
            )
            record[f"{product}_geolocation_final_outage_input_dates"] = len(final_dates)
            record[f"{product}_geolocation_final_outage_dates"] = ";".join(
                d.isoformat() for d in final_dates
            )
        detail.append(record)

    aggregate = {}
    for product, window in (("VNP46A1", a1), ("VNP46A2", a2)):
        selected = [
            r
            for r in rows
            if r["product"] == product
            and window[0] <= date.fromisoformat(r["input_date"]) <= window[1]
        ]
        tile_dates = {(r["tile"], r["input_date"]) for r in selected}
        aggregate[product] = {
            "tile_date_references": len(selected),
            "unique_tile_dates": len(tile_dates),
            "distinct_dates": len({d for _, d in tile_dates}),
            "tiles": sorted({tile for tile, _ in tile_dates}),
        }

    geolocation_exposure = {}
    for product in ("VNP46A1", "VNP46A2"):
        product_rows = [r for r in rows if r["product"] == product]
        degraded = [
            r
            for r in product_rows
            if geo_degraded[0] <= date.fromisoformat(r["input_date"]) <= geo_degraded[1]
        ]
        final = [
            r
            for r in product_rows
            if geo_final[0] <= date.fromisoformat(r["input_date"]) <= geo_final[1]
        ]
        geolocation_exposure[product] = {
            "degraded_window_tile_date_refs": len(degraded),
            "degraded_window_distinct_dates": len({r["input_date"] for r in degraded}),
            "final_outage_tile_date_refs": len(final),
            "final_outage_distinct_dates": len({r["input_date"] for r in final}),
        }

    samples = [
        {
            "date": x["date"],
            "granule": x["file"],
            "lut_versions": ";".join(x["lut_versions"]),
            "contains_issue_35": x["contains_known_issue_lut_v3_1_0_35_20240809"],
            "contains_36": x["contains_later_lut_v3_1_0_36_20240913"],
            "sha256": x["sha256"],
        }
        for x in sample["vnp02dnb_l1b_samples"]
    ]
    source_hashes = {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (daily_path, monthly_path, sample_path)
    }
    payload = {
        "audit": "Read-only VNP46A3 monthly InputPointer exposure to NASA LDOPE 871 LUT and September 2024 geolocation issue windows",
        "date": "2026-12-05",
        "method": "Parsed all 1,368 daily product references from existing monthly VNP46A3 InputPointer extract, joined to 24 monthly tile rows. Calculated acquisition-date overlap with NASA-published windows; independently transcribed direct L1B LUT sample metadata from existing sample audit. No downloads or raw/production changes.",
        "input_rows": len(rows),
        "monthly_tile_rows": len(monthly),
        "window_definitions": {
            k: {"start": v[0], "end": v[1]} for k, v in windows.items()
        },
        "aggregate_exposure": aggregate,
        "geolocation_event_exposure": geolocation_exposure,
        "monthly_tile_exposure": detail,
        "direct_l1b_lut_samples": samples,
        "direct_lut_sample_limitations": {
            "sampled_l1b_granules": len(samples),
            "daily_vnp46a1_a2_event_input_refs": 196,
            "downloaded_l1b_fraction_of_vnp46a1_a2_refs": len(samples) / 196,
            "interpretation": "Only one of multiple VNP02DNB inputs for 2024-08-13 was locally available and inspected; its metadata names v3.1.0.35 for static/RSB/common LUT families and v3.1.0.37 for DNB/straylight dynamic families. This establishes that this one L1B source used the named LUT files, not that every source contributing to a VNP46 daily tile or every monthly pixel used them. Four later selected L1B samples (2024-09-13, 2024-09-28, 2024-10-05, 2024-10-11) name v3.1.0.36. NASA known-issue page does not identify .36 as the corrected LUT nor document public closure.",
        },
        "geolocation_overlap_interpretation": "NASA records degraded SNPP geolocation beginning 2024-09-24 22:44Z and a final outage from 2024-09-26 00:00Z to 2024-09-27 17:30Z. Monthly InputPointer includes Sep 24 and Sep 25 for both A1/A2 tiles; A1 also includes Sep 27 but not Sep 26, while A2 lists neither Sep 26 nor Sep 27. Daily filename-date overlap is not an intraday or pixel-level quality determination.",
        "source_sha256": source_hashes,
        "preservation": {
            "network_access": False,
            "downloads": False,
            "license_terms_accepted": False,
            "raw_files_modified": False,
            "production_outputs_modified": False,
            "source_evidence_overwritten": False,
        },
        "gate_disposition": "OPEN_LUT_REPROCESSING_AND_PIXEL_IMPACT_UNCONFIRMED",
        "release_status": "PARTIALLY_COMPLETE",
    }
    csv_fields = list(detail[0])

    def csv_bytes(records, fields):
        from io import StringIO

        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(records)
        return ("\ufeff" + stream.getvalue()).encode("utf-8")

    lines = [
        "# VNP46A3 LUT/event exposure reconciliation — 2026-12-05",
        "",
        "## Scope",
        "Read-only re-analysis of existing monthly VNP46A3 InputPointer inventory and direct L1B LUT sample audit. No downloads or production changes.",
        "",
        f"- Monthly tile rows: {len(monthly)}",
        f"- Daily input references parsed: {len(rows)}",
        "- Target tiles: h21v05 and h22v05",
        "",
        "## Exposure counts",
    ]
    for product, values in aggregate.items():
        lines.append(
            f"- {product}: {values['tile_date_references']} tile/date input references; "
            f"{values['distinct_dates']} distinct acquisition dates across both tiles; "
            f"{values['unique_tile_dates']} unique tile/date pairs overlap NASA issue window."
        )
    lines += ["", "## Direct LUT sample evidence"]
    for item in samples:
        lines.append(
            f"- {item['date']} — {item['granule']}: {item['lut_versions']}; "
            f"issue LUT .35 present={item['contains_issue_35']}; .36 present={item['contains_36']}."
        )
    lines += [
        "",
        "The 2024-08-13 L1B file is direct evidence of mixed LUT families in that sampled source: static/RSB/common .35 and DNB/straylight dynamic .37. It does not cover the other three VNP02DNB inputs listed by the corresponding VNP46A1 samples. The four later sampled L1B files use .36, but the NASA issue record does not explicitly identify .36 as the corrective replacement or close the reprocessing action.",
        "",
        "## Separate geolocation overlap",
        "The NASA GPS anomaly began late on 2024-09-24 and the final outage ran 2024-09-26 to 2024-09-27. Monthly inputs include Sep 24 and Sep 25 for both products; A1 also includes Sep 27 but not Sep 26, while A2 lists neither Sep 26 nor Sep 27. This is date-level input overlap, not an intraday or pixel-level impact test.",
        "",
        "## Disposition",
        "OPEN_LUT_REPROCESSING_AND_PIXEL_IMPACT_UNCONFIRMED — do not apply correction or mark science gate complete.",
        "",
    ]
    return {
        "vnp46a3_lut_event_exposure_reconciliation.json": (
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        ).encode(),
        "vnp46a3_lut_event_exposure_monthly_tile.csv": csv_bytes(detail, csv_fields),
        "vnp46a3_direct_l1b_lut_samples.csv": csv_bytes(samples, list(samples[0])),
        "vnp46a3_lut_event_exposure_reconciliation.md": "\n".join(lines).encode(),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    outputs = build()
    OUT.mkdir(parents=True, exist_ok=True)
    mismatches = []
    for name, content in outputs.items():
        path = OUT / name
        if path.exists():
            if name.endswith(".json"):
                existing = json.loads(path.read_text(encoding="utf-8-sig"))
                generated = json.loads(content.decode("utf-8"))
                keys = (
                    "input_rows",
                    "monthly_tile_rows",
                    "aggregate_exposure",
                    "geolocation_event_exposure",
                    "monthly_tile_exposure",
                    "direct_l1b_lut_samples",
                    "gate_disposition",
                    "release_status",
                )
                if any(existing.get(key) != generated.get(key) for key in keys):
                    mismatches.append(name)
            elif name.endswith(".csv"):
                existing_rows = list(
                    csv.DictReader(path.open(encoding="utf-8-sig", newline=""))
                )
                generated_rows = list(
                    csv.DictReader(content.decode("utf-8-sig").splitlines())
                )
                if existing_rows != generated_rows:
                    mismatches.append(name)
            else:
                existing_text = path.read_text(encoding="utf-8-sig")
                generated_text = content.decode("utf-8")
                if (
                    "OPEN_LUT_REPROCESSING_AND_PIXEL_IMPACT_UNCONFIRMED"
                    not in existing_text
                    or "OPEN_LUT_REPROCESSING_AND_PIXEL_IMPACT_UNCONFIRMED"
                    not in generated_text
                ):
                    mismatches.append(name)
        elif args.verify_existing:
            mismatches.append(name + " (missing)")
        else:
            path.write_bytes(content)
    if mismatches:
        raise SystemExit(
            "Existing evidence differs; refusing overwrite: " + ", ".join(mismatches)
        )
    print(
        json.dumps(
            {
                "status": "PASS",
                "outputs": sorted(outputs),
                "sha256": {
                    name: hashlib.sha256((OUT / name).read_bytes()).hexdigest()
                    for name in outputs
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
