import csv
import json
from pathlib import Path

ROOT = Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
OUT = ROOT / "data/processed/release_candidate_2026_11"


def test_release_candidate_registry_headers_and_row_counts_match_outputs():
    registry = json.loads(
        (OUT / "schema_registry.json").read_text(encoding="utf-8-sig")
    )
    for stem, meta in registry["tables"].items():
        with (ROOT / meta["output"]).open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            rows = list(reader)
            assert reader.fieldnames == meta["columns"]
        assert len(rows) == meta["rows"]


def test_release_candidate_rows_resolve_to_exact_source_rows_and_schemas():
    registry = json.loads(
        (OUT / "schema_registry.json").read_text(encoding="utf-8-sig")
    )
    for stem, meta in registry["tables"].items():
        schemas = {item["schema_id"]: item for item in meta["schemas"]}
        source_cache = {}
        with (ROOT / meta["output"]).open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        for row in rows:
            schema = schemas[row["source_schema_id"]]
            assert row["month"].replace("-", "_") in schema["months"]
            source_path = ROOT / row["source_file"]
            assert source_path.is_file()
            if source_path not in source_cache:
                with source_path.open(encoding="utf-8-sig", newline="") as handle:
                    reader = csv.DictReader(handle)
                    source_cache[source_path] = (reader.fieldnames, list(reader))
            header, source_rows = source_cache[source_path]
            assert header == schema["columns"]
            if "adm1_pcode" in row:
                matches = [
                    item
                    for item in source_rows
                    if item.get("adm1_pcode") == row["adm1_pcode"]
                ]
            else:
                matches = source_rows[:1]
            assert len(matches) == 1
            assert all(row.get(key, "") == value for key, value in matches[0].items())


def test_release_candidate_keys_are_unique_and_coverage_matches_registry():
    registry = json.loads(
        (OUT / "schema_registry.json").read_text(encoding="utf-8-sig")
    )
    for stem, meta in registry["tables"].items():
        with (ROOT / meta["output"]).open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        keys = [(row["month"], row.get("adm1_pcode", "")) for row in rows]
        assert len(keys) == len(set(keys))
        assert len({row["month"] for row in rows}) == len(
            {
                month.replace("_", "-")
                for schema in meta["schemas"]
                for month in schema["months"]
            }
        )


def test_delivery_inventory_contains_no_unreviewed_external_workbook_or_report():
    extensions = {
        ".pbix",
        ".pbit",
        ".twb",
        ".twbx",
        ".xlsx",
        ".xlsm",
        ".pdf",
        ".pptx",
        ".html",
        ".htm",
    }
    excluded = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache"}
    allowed_source_reference_files = {
        ROOT
        / "data/raw/new_study_2026/ghsl_built_s_2020/GHSL_Data_Package_2023_light.pdf"
    }
    found = [
        path
        for path in ROOT.rglob("*")
        if path.is_file()
        and path.suffix.lower() in extensions
        and not any(part in excluded for part in path.parts)
        and path not in allowed_source_reference_files
    ]
    assert found == []
    assert all(path.is_file() for path in allowed_source_reference_files)
