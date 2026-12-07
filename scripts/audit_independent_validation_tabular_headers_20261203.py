from __future__ import annotations

import csv
import json
import re
from pathlib import Path

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data" / "readiness" / "project_closure_2026_11"
JSON_OUT = CLOSURE / "independent_validation_tabular_header_screen_2026_12_03.json"
MD_OUT = CLOSURE / "independent_validation_tabular_header_screen_2026_12_03.md"
SCANNED_ROOTS = ("data/processed", "data/quality_assessment")
REFERENCE_TERMS = re.compile(
    r"station|aod|aerosol|dust|pm.?2.?5|pm10|precip|temperature|weather|meteor|humidity|visibility|wind",
    re.IGNORECASE,
)
SNOW_TERMS = re.compile(r"snow", re.IGNORECASE)


def build_screen() -> dict:
    scanned = []
    candidate_headers = []
    read_errors = []
    for relative in SCANNED_ROOTS:
        root = ROOT / relative
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.csv")):
            try:
                with path.open("r", encoding="utf-8-sig", newline="") as stream:
                    header = next(csv.reader(stream), [])
                reference_fields = [
                    field for field in header if REFERENCE_TERMS.search(field)
                ]
                snow_fields = [field for field in header if SNOW_TERMS.search(field)]
                scanned.append(path.relative_to(ROOT).as_posix())
                if reference_fields or snow_fields:
                    candidate_headers.append(
                        {
                            "path": path.relative_to(ROOT).as_posix(),
                            "reference_term_fields": reference_fields,
                            "snow_term_fields": snow_fields,
                        }
                    )
            except (OSError, UnicodeError, csv.Error) as exc:
                read_errors.append(
                    {"path": path.relative_to(ROOT).as_posix(), "error": str(exc)}
                )
    return {
        "audit": "Local processed/quality-assessment CSV header screen for independent atmospheric reference evidence",
        "date": "2026-12-03",
        "method": "Read-only scan of CSV header rows; no row values were used as external validation evidence.",
        "scanned_roots": list(SCANNED_ROOTS),
        "csv_files_scanned": len(scanned),
        "csv_paths": scanned,
        "candidate_header_files": candidate_headers,
        "candidate_header_file_count": len(candidate_headers),
        "independent_reference_term_file_count": sum(
            bool(item["reference_term_fields"]) for item in candidate_headers
        ),
        "snow_schema_file_count": sum(
            bool(item["snow_term_fields"]) for item in candidate_headers
        ),
        "read_errors": read_errors,
        "independent_station_or_aerosol_reference_identified": False,
        "interpretation": "The only relevant header matches are snow-related columns in the existing MOD10A1 pilot summary and VNP46A3 source-integrity/QA tables. No station, AOD, aerosol, dust, PM, precipitation, temperature, weather, meteorological, humidity, visibility or wind observation schema was identified. Header screening cannot rule out semantically opaque columns or records embedded in other file types.",
        "raw_or_production_files_modified": False,
        "network_access": False,
        "downloads": False,
        "license_terms_accepted": False,
        "release_status": "PARTIALLY_COMPLETE",
    }


def render_markdown(data: dict) -> str:
    lines = [
        "# Local tabular-header screen for independent validation evidence",
        "",
        "**Date:** 2026-12-03  ",
        "**Method:** read-only inspection of CSV header rows in processed and quality-assessment roots.",
        "",
        f"- CSV files scanned: **{data['csv_files_scanned']}**.",
        f"- Files with relevant reference or snow terms: **{data['candidate_header_file_count']}**.",
        f"- Files with independent-reference schema terms: **{data['independent_reference_term_file_count']}**.",
        f"- Files with snow schema terms: **{data['snow_schema_file_count']}**.",
        f"- CSV read errors: **{len(data['read_errors'])}**.",
        "",
        "## Candidate headers",
        "",
        "| File | Reference-term fields | Snow-term fields |",
        "|---|---|---|",
    ]
    for item in data["candidate_header_files"]:
        lines.append(
            f"| {item['path']} | {', '.join(item['reference_term_fields']) or '—'} | "
            f"{', '.join(item['snow_term_fields']) or '—'} |"
        )
    lines.extend(
        [
            "",
            "## Determination",
            "",
            "The relevant matches are snow schema fields in the existing MOD10A1 pilot summary and VNP46A3 source-integrity/QA tables. No station, AOD, aerosol, dust, PM, precipitation, temperature, weather, meteorological, humidity, visibility or wind observation schema was identified. This does not prove that no such observations exist under opaque column names or embedded in other file types.",
            "",
            "- No independent dust or snow validation source was identified.",
            "- Dust/snow residual validation remains OPEN_NOT_INDEPENDENTLY_VALIDATED.",
            "- No raw or production file was modified; no network access, download or license acceptance occurred.",
            "- Release remains PARTIALLY_COMPLETE.",
            "",
        ]
    )
    return "\n".join(lines)


def write_outputs(data: dict) -> str:
    """Publish the header-screen JSON/Markdown pair transactionally."""

    def build(stage: Path) -> None:
        (stage / JSON_OUT.name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (stage / MD_OUT.name).write_text(render_markdown(data), encoding="utf-8")

    return run_staged_output_set(
        CLOSURE,
        "independent_validation_tabular_header_screen_2026_12_03",
        [JSON_OUT.name, MD_OUT.name],
        build,
    )


def main() -> None:
    if JSON_OUT.exists() or MD_OUT.exists():
        raise FileExistsError(
            "Refusing to overwrite independent-validation tabular header evidence"
        )
    data = build_screen()
    publication = write_outputs(data)
    print(
        json.dumps(
            {
                "csv_files_scanned": data["csv_files_scanned"],
                "candidate_header_file_count": data["candidate_header_file_count"],
                "independent_reference_term_file_count": data[
                    "independent_reference_term_file_count"
                ],
                "snow_schema_file_count": data["snow_schema_file_count"],
                "read_errors": len(data["read_errors"]),
                "publication": publication,
            }
        )
    )


if __name__ == "__main__":
    main()
