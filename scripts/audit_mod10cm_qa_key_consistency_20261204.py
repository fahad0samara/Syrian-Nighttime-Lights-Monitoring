from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
from pyhdf.SD import SD, SDC

try:
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution
    from staged_output_set import run_staged_output_set


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"
ACQUISITION = BASE / "mod10cm_monthly_series_acquisition.json"
JSON_OUT = BASE / "mod10cm_qa_key_consistency_audit_2026_12_04.json"
MD_OUT = BASE / "mod10cm_qa_key_consistency_audit_2026_12_04.md"
EXPECTED_KEY = (
    "0=good quality, 1=other quality, 252=Antarctica mask, 254=water mask, 255=fill"
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode(value) -> str:
    return (
        value.decode("utf-8", errors="replace")
        if isinstance(value, bytes)
        else str(value)
    )


def parse_pvl_value(core: str, name: str) -> str | None:
    match = re.search(
        rf"OBJECT\s*=\s*{re.escape(name)}.*?VALUE\s*=\s*([^\r\n]+)",
        core,
        flags=re.DOTALL,
    )
    return match.group(1).strip().strip('"') if match else None


def interpret_qa_key(key: str) -> dict[int, str]:
    """Return the MOD10CM C6.1 Snow_Spatial_QA meanings documented by NSIDC."""
    if key.strip() != EXPECTED_KEY:
        raise ValueError(f"Unexpected MOD10CM Snow_Spatial_QA Key attribute: {key!r}")
    return {
        0: "good_quality",
        1: "other_quality",
        252: "antarctica_mask",
        254: "water_mask",
        255: "fill",
    }


def audit() -> dict:
    acquisition = json.loads(ACQUISITION.read_text(encoding="utf-8-sig"))
    records = acquisition["granules"]
    if len(records) != 29 or acquisition["present_month_count"] != 29:
        raise AssertionError("Expected the complete 29-month acquisition manifest")

    code_totals: Counter[int] = Counter()
    key_counts: Counter[str] = Counter()
    valid_ranges: Counter[str] = Counter()
    fill_values: Counter[str] = Counter()
    science_flags: Counter[str] = Counter()
    automatic_flags: Counter[str] = Counter()
    granule_results = []
    errors = []

    for record in records:
        path = ROOT / record["file"].replace("\\", "/")
        if not path.is_file():
            errors.append(f"missing:{record['month']}:{path}")
            continue
        actual_hash = sha256_file(path)
        if (
            path.stat().st_size != record["size_bytes"]
            or actual_hash != record["sha256"]
        ):
            errors.append(
                f"acquisition_manifest_hash_mismatch:{record['month']}:{path.name}"
            )
        hdf = SD(str(path), SDC.READ)
        try:
            qa = hdf.select("Snow_Spatial_QA")
            attrs = qa.attributes()
            key = decode(attrs.get("Key", "")).strip()
            meanings = interpret_qa_key(key)
            valid_range = [int(x) for x in attrs.get("valid_range", [])]
            fill = int(attrs.get("_FillValue", -1))
            if valid_range != [0, 1] or fill != 255:
                errors.append(
                    f"unexpected_qa_range_or_fill:{record['month']}:{valid_range}:{fill}"
                )
            values, counts = np.unique(qa.get(), return_counts=True)
            local_counts = {int(v): int(n) for v, n in zip(values, counts)}
            code_totals.update(local_counts)
            unknown = sorted(set(local_counts) - set(meanings))
            if unknown:
                errors.append(f"unexpected_qa_codes:{record['month']}:{unknown}")
            core = decode(hdf.attributes().get("CoreMetadata.0", ""))
            science = parse_pvl_value(core, "SCIENCEQUALITYFLAG") or "MISSING"
            automatic = parse_pvl_value(core, "AUTOMATICQUALITYFLAG") or "MISSING"
            science_flags[science] += 1
            automatic_flags[automatic] += 1
            key_counts[key] += 1
            valid_ranges[str(valid_range)] += 1
            fill_values[str(fill)] += 1
            granule_results.append(
                {
                    "month": record["month"],
                    "path": record["file"].replace("\\", "/"),
                    "size_bytes": path.stat().st_size,
                    "sha256_matches_acquisition_manifest": actual_hash
                    == record["sha256"],
                    "qa_key": key,
                    "qa_valid_range": valid_range,
                    "qa_fill": fill,
                    "qa_pixel_codes": local_counts,
                    "unknown_qa_codes": unknown,
                    "science_quality_flag": science,
                    "automatic_quality_flag": automatic,
                }
            )
        finally:
            hdf.end()

    if len(granule_results) != 29:
        errors.append(f"granule_count:{len(granule_results)}:expected:29")
    if len(key_counts) != 1 or next(iter(key_counts), None) != EXPECTED_KEY:
        errors.append("inconsistent_or_unexpected_QA_Key_across_granules")

    return {
        "audit": "MOD10CM Collection 6.1 Snow_Spatial_QA key and local-code consistency audit",
        "date": "2026-12-04",
        "dataset": "NASA MODIS/Terra Snow Cover Monthly L3 Global 0.05Deg CMG, Collection 6.1",
        "references": {
            "primary_user_guide": "https://nsidc.org/sites/default/files/mod10cm-v061-userguide_0.pdf",
            "primary_user_guide_interpretation": "Snow_Spatial_QA: 0 good quality; 1 other quality; 252 Antarctica mask; 254 water mask; 255 fill. Snow_Cover_Monthly_CMG: 0-100 percent snow in cell; 211 night; 250 cloud; 253 no decision; 254 water mask; 255 fill.",
            "conflicting_legacy_file_spec": "https://ladsweb.modaps.eosdis.nasa.gov/filespec/MODIS/61/MOD10CM_c61",
            "legacy_file_spec_conflict": "The LAADS file-spec page currently displays a reversed QA key (0 other, 1 good). The C6.1 NSIDC User Guide and the Key attribute embedded in every local C6.1 granule agree on 0 good, 1 other. Per-granule metadata and the C6.1 User Guide are used as controlling definitions for this archive.",
        },
        "expected_months": 29,
        "granules_inspected": len(granule_results),
        "qa_key_values": dict(key_counts),
        "qa_valid_ranges": dict(valid_ranges),
        "qa_fill_values": dict(fill_values),
        "global_pixel_code_counts_across_granules": {
            str(k): int(v) for k, v in sorted(code_totals.items())
        },
        "science_quality_flags": dict(science_flags),
        "automatic_quality_flags": dict(automatic_flags),
        "checks": {
            "all_29_acquisition_manifest_hashes_match": len(granule_results) == 29
            and all(x["sha256_matches_acquisition_manifest"] for x in granule_results),
            "all_29_keys_match_nsidc_guide_and_expected_key": len(key_counts) == 1
            and next(iter(key_counts), None) == EXPECTED_KEY,
            "all_29_valid_ranges_are_0_1": valid_ranges == {"[0, 1]": 29},
            "all_29_fill_values_are_255": fill_values == {"255": 29},
            "no_unexpected_qa_codes": not errors,
            "all_science_flags_preserved_not_interpreted_as_pass": science_flags
            == {"Not Investigated": 29},
            "all_automatic_flags_preserved_separately": automatic_flags
            == {"Passed": 29},
        },
        "errors": errors,
        "granules": granule_results,
        "determination": "LOCAL_QA_SEMANTICS_CONFIRMED; NO_REVERSED_MAPPING_BUG_FOUND; LAADS_FILE_SPEC_PAGE_CONTRADICTS_C6_1_USER_GUIDE_AND_GRANULE_ATTRIBUTES",
        "processing_disposition": "No change to the established QA mapping. QA=0 remains the primary good-quality population; QA=0+1 remains a separately labelled sensitivity population. Do not silently reverse the mapping based on the conflicting LAADS file-spec page; seek NASA/NSIDC clarification for the documentation inconsistency.",
        "safeguards": {
            "raw_hdf5_modified": False,
            "existing_snow_csv_modified": False,
            "existing_snow_summary_modified": False,
            "production_outputs_modified": False,
            "network_access": False,
            "downloads": False,
            "license_terms_accepted": False,
        },
    }


def render_markdown(data: dict) -> str:
    checks = "\n".join(
        f"- {'PASS' if ok else 'FAIL'} ? `{name}`"
        for name, ok in data["checks"].items()
    )
    lines = [
        "# MOD10CM Collection 6.1 QA-key consistency audit ? 4 December 2026",
        "",
        f"**Determination:** `{data['determination']}`  ",
        f"**Granules inspected:** {data['granules_inspected']}/{data['expected_months']}",
        "",
        "## Authoritative interpretation",
        "",
        "The NSIDC MOD10CM Collection 6.1 User Guide defines `Snow_Spatial_QA=0` as good quality and `1` as other quality. Every one of the 29 local granules embeds the same `Key` attribute, with `valid_range=[0,1]` and `_FillValue=255`. The established local code mapping is therefore correct; no QA reversal or recomputation is warranted.",
        "",
        "A conflicting current LAADS file-spec page displays the inverse mapping (`0=other`, `1=good`). This is a documentation inconsistency: it conflicts with both the C6.1 NSIDC User Guide and the `Key` attribute stored in every local granule. The local archive's processing rule follows the dataset-specific User Guide and each granule's own metadata. NASA/NSIDC clarification remains advisable.",
        "",
        "## Raw archive verification",
        "",
        f"- Acquisition manifest records: {data['expected_months']}",
        f"- HDF granules inspected: {data['granules_inspected']}",
        f"- QA Key attribute occurrences: {json.dumps(data['qa_key_values'], ensure_ascii=False)}",
        f"- QA valid-range attributes: {json.dumps(data['qa_valid_ranges'], ensure_ascii=False)}",
        f"- QA fill attributes: {json.dumps(data['qa_fill_values'], ensure_ascii=False)}",
        f"- QA code totals across all granules: {json.dumps(data['global_pixel_code_counts_across_granules'], ensure_ascii=False)}",
        f"- ScienceQualityFlag: {json.dumps(data['science_quality_flags'], ensure_ascii=False)}",
        f"- AutomaticQualityFlag: {json.dumps(data['automatic_quality_flags'], ensure_ascii=False)}",
        "",
        "## Checks",
        "",
        checks,
        "",
        "## Processing decision",
        "",
        data["processing_disposition"],
        "",
        "No raw HDF5, existing snow CSV/summary, or production output was changed. No downloads, network access, or license acceptance occurred.",
        "",
        "## Sources",
        "",
        f"- NSIDC C6.1 MOD10CM User Guide: {data['references']['primary_user_guide']}",
        f"- LAADS MOD10CM C6.1 file specification (conflicting QA key): {data['references']['conflicting_legacy_file_spec']}",
        "",
    ]
    return "\n".join(lines)


def write_outputs(data: dict) -> str:
    """Publish the MOD10CM QA-key JSON/Markdown pair transactionally."""

    def build(stage: Path) -> None:
        (stage / JSON_OUT.name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (stage / MD_OUT.name).write_text(render_markdown(data), encoding="utf-8")

    return run_staged_output_set(
        BASE,
        "mod10cm_qa_key_consistency_audit_2026_12_04",
        [JSON_OUT.name, MD_OUT.name],
        build,
    )


def main() -> None:
    if JSON_OUT.exists() or MD_OUT.exists():
        raise FileExistsError("Refusing to overwrite MOD10CM QA-key audit evidence")
    data = audit()
    if data["errors"] or not all(data["checks"].values()):
        raise SystemExit(
            json.dumps({"errors": data["errors"], "checks": data["checks"]}, indent=2)
        )
    publication = write_outputs(data)
    print(
        json.dumps(
            {
                "granules": data["granules_inspected"],
                "checks": data["checks"],
                "qa_code_totals": data["global_pixel_code_counts_across_granules"],
                "json": str(JSON_OUT),
                "markdown": str(MD_OUT),
                "publication": publication,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
