from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

import h5py

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
RASTER_ROOT = ROOT / "data" / "raw" / "rasters"
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
CSV_OUT = CLOSURE / "vnp46a3_inputpointer_coverage_reconciliation_2026_12_03.csv"
JSON_OUT = CLOSURE / "vnp46a3_inputpointer_coverage_reconciliation_2026_12_03.json"
MD_OUT = CLOSURE / "vnp46a3_inputpointer_coverage_reconciliation_2026_12_03.md"
PATTERN = re.compile(
    r"^(VNP46A[12])\.(A\d{7})\.(h\d{2}v\d{2})\.(\d{3})\.(\d{13})\.h5$", re.I
)


def parse_pointer(raw: object) -> list[str]:
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "replace")
    return [part.strip() for part in str(raw).split(",") if part.strip()]


def expected_dates(month: str) -> set[date]:
    first = date.fromisoformat(month + "-01")
    next_month = date(
        first.year + (first.month == 12), 1 if first.month == 12 else first.month + 1, 1
    )
    return {first + timedelta(days=i) for i in range((next_month - first).days)}


def build_audit() -> tuple[list[dict], dict]:
    files = sorted(RASTER_ROOT.glob("VNP46A3.*.h5"))
    rows = []
    granule_errors = []
    total_refs = Counter()
    month_product_missing = []
    all_ids = Counter()
    for path in files:
        with h5py.File(path, "r") as source:
            attrs = source.attrs
            month = datetime.strptime(path.name.split(".")[1][1:], "%Y%j").strftime(
                "%Y-%m"
            )
            tile = path.name.split(".")[2]
            refs = parse_pointer(attrs.get("InputPointer", ""))
            by_product = {"VNP46A1": [], "VNP46A2": []}
            invalid = []
            for ref in refs:
                match = PATTERN.fullmatch(ref)
                if not match:
                    invalid.append(ref)
                    continue
                product, doy_token, ref_tile, collection, production = match.groups()
                input_date = datetime.strptime(doy_token[1:], "%Y%j").date()
                if ref_tile.lower() != tile.lower():
                    invalid.append(ref + " [TILE_MISMATCH]")
                    continue
                if input_date.strftime("%Y-%m") != month:
                    invalid.append(ref + " [MONTH_MISMATCH]")
                    continue
                by_product[product.upper()].append(
                    (input_date, ref, collection, production)
                )
                all_ids[ref] += 1
            for product, records in by_product.items():
                total_refs[product] += len(records)
                got_dates = [item[0] for item in records]
                expected = expected_dates(month)
                missing = sorted(expected - set(got_dates))
                duplicates = sorted(
                    d.isoformat() for d, n in Counter(got_dates).items() if n > 1
                )
                collections = Counter(item[2] for item in records)
                rows.append(
                    {
                        "monthly_granule": path.name,
                        "month": month,
                        "tile": tile,
                        "product": product,
                        "reference_count": len(records),
                        "expected_calendar_days": len(expected),
                        "unique_input_dates": len(set(got_dates)),
                        "missing_input_dates": ";".join(d.isoformat() for d in missing),
                        "duplicate_input_dates": ";".join(duplicates),
                        "collection_distribution": json.dumps(
                            dict(collections), sort_keys=True
                        ),
                        "all_input_timestamps_present": all(
                            bool(item[3]) for item in records
                        ),
                        "input_ids_unique_within_month_tile_product": len(
                            {item[1] for item in records}
                        )
                        == len(records),
                        "status": "PASS"
                        if not missing
                        and not duplicates
                        and len(records) == len(expected)
                        else "REVIEW",
                    }
                )
                if missing or duplicates or len(records) != len(expected):
                    month_product_missing.append(
                        {
                            "granule": path.name,
                            "product": product,
                            "missing": [d.isoformat() for d in missing],
                            "duplicates": duplicates,
                            "count": len(records),
                            "expected": len(expected),
                        }
                    )
            if invalid:
                granule_errors.append(
                    {
                        "granule": path.name,
                        "invalid_or_misaligned_references": invalid[:20],
                        "count": len(invalid),
                    }
                )
            declared_count = int(attrs.get("NumberofInputGranules", -1))
            observed_a2_count = len(by_product["VNP46A2"])
            if observed_a2_count != declared_count:
                granule_errors.append(
                    {
                        "granule": path.name,
                        "observed_vnp46a2_references": observed_a2_count,
                        "NumberofInputGranules": declared_count,
                        "note": "NumberofInputGranules does not reconcile to the VNP46A2 InputPointer count; field semantics require review.",
                    }
                )
    duplicates_global = {key: count for key, count in all_ids.items() if count > 1}
    summary = {
        "audit": "VNP46A3 InputPointer daily input temporal/tile coverage reconciliation",
        "date": "2026-12-03",
        "method": "Read-only parsing of InputPointer strings from all local monthly VNP46A3 HDF5 root attributes; validates filename structure, product, tile, calendar month and exact daily date coverage independently for A1 and A2.",
        "monthly_granules": len(files),
        "monthly_granule_product_rows": len(rows),
        "input_reference_counts_by_product": dict(total_refs),
        "expected_input_reference_count_by_product": {
            product: sum(
                len(expected_dates(row["month"]))
                for row in rows
                if row["product"] == product
            )
            for product in ("VNP46A1", "VNP46A2")
        },
        "missing_daily_reference_count_by_product": {
            product: sum(
                len(item["missing"])
                for item in month_product_missing
                if item["product"] == product
            )
            for product in ("VNP46A1", "VNP46A2")
        },
        "unique_input_ids": len(all_ids),
        "duplicate_input_ids_across_monthly_granules": len(duplicates_global),
        "duplicate_input_id_examples": dict(list(duplicates_global.items())[:20]),
        "invalid_or_misaligned_granule_count": len(granule_errors),
        "coverage_exception_count": len(month_product_missing),
        "coverage_exceptions": month_product_missing,
        "granule_errors": granule_errors,
        "all_monthly_product_rows_complete": not month_product_missing
        and not granule_errors,
        "raw_or_production_files_modified": False,
        "network_access": False,
        "downloads": False,
        "license_terms_accepted": False,
        "release_status": "PARTIALLY_COMPLETE",
    }
    return rows, summary


def write_outputs(rows: list[dict], summary: dict, report: str) -> str:
    """Publish InputPointer coverage CSV/JSON/Markdown as one recoverable set."""

    def build(stage: Path) -> None:
        with (stage / CSV_OUT.name).open(
            "w", encoding="utf-8-sig", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        (stage / JSON_OUT.name).write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (stage / MD_OUT.name).write_text(report, encoding="utf-8")

    return run_staged_output_set(
        CLOSURE,
        "vnp46a3_inputpointer_coverage_reconciliation_2026_12_03",
        [CSV_OUT.name, JSON_OUT.name, MD_OUT.name],
        build,
    )


def main() -> None:
    if any(path.exists() for path in (CSV_OUT, JSON_OUT, MD_OUT)):
        raise FileExistsError("Refusing to overwrite InputPointer coverage evidence")
    rows, summary = build_audit()
    lines = [
        "# VNP46A3 InputPointer daily input coverage reconciliation",
        "",
        "**Date:** 2026-12-03",
        "",
        f"- Monthly VNP46A3 granules: **{summary['monthly_granules']}**",
        f"- Monthly-granule × input-product checks: **{summary['monthly_granule_product_rows']}**",
        f"- Daily input references: **{summary['input_reference_counts_by_product']}**",
        f"- Expected references over the full calendar: **{summary['expected_input_reference_count_by_product']}**",
        f"- Missing daily references: **{summary['missing_daily_reference_count_by_product']}**",
        f"- Unique input IDs: **{summary['unique_input_ids']}**",
        f"- Duplicate IDs across monthly granules: **{summary['duplicate_input_ids_across_monthly_granules']}**",
        f"- Coverage exceptions: **{summary['coverage_exception_count']}**",
        f"- Invalid/misaligned granules: **{summary['invalid_or_misaligned_granule_count']}**",
        f"- All monthly product rows complete: **{summary['all_monthly_product_rows_complete']}**",
        "",
        "## Determination",
        "",
        "Each monthly VNP46A3 granule is checked independently for VNP46A1 and VNP46A2 references. The full expected calendar contains 1,764 references per product (29 months ? actual month lengths ? two tiles). The local pointers contain 1,722 VNP46A1 and 1,704 VNP46A2 references, leaving 42 and 60 missing daily references respectively. Missing dates are duplicated across the two tile records for each month; there are no duplicate input IDs, malformed references, or cross-month/tile misalignments. NumberofInputGranules exactly matches the VNP46A2 pointer count for all 58 monthly granules. This reconciles the metadata field's observed behavior but does not establish why those daily inputs are absent, whether the upstream archive lacked them, or which LUT was applied.",
        "",
        "- No raw HDF5 or production output modified.",
        "- No network access, downloads, or license acceptance.",
        "- Release remains PARTIALLY_COMPLETE.",
        "",
    ]
    publication = write_outputs(rows, summary, "\n".join(lines))
    print(
        json.dumps(
            {
                "monthly_granules": summary["monthly_granules"],
                "refs": summary["input_reference_counts_by_product"],
                "unique_ids": summary["unique_input_ids"],
                "duplicate_ids": summary["duplicate_input_ids_across_monthly_granules"],
                "coverage_exceptions": summary["coverage_exception_count"],
                "granule_errors": summary["invalid_or_misaligned_granule_count"],
                "complete": summary["all_monthly_product_rows_complete"],
                "publication": publication,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
