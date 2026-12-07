import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_national_raw_summary_29_months.py"
METADATA = (
    ROOT
    / "data"
    / "processed"
    / "release_candidate_2026_11"
    / "national_raw_summary_29_months_metadata.json"
)
EXPECTED = (
    "Source attribute label `Coastal`; extended physical interpretation is "
    "unconfirmed. Retained as a separate mask category; do not infer a universal "
    "land/water assignment or masking rule from the label alone."
)


def test_builder_reproduces_validated_class5_semantics():
    source = BUILDER.read_text(encoding="utf-8")
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))

    assert f'"lwm_class_5": "{EXPECTED}"' in source
    assert metadata["lwm_class_5"] == EXPECTED
    assert "PENDING_REVIEW" not in source
    assert "extended physical interpretation is unconfirmed" in source

    registry = json.loads((ROOT / "data/processed/release_candidate_2026_11/schema_registry.json").read_text(encoding="utf-8"))
    assert "extended physical interpretation is unconfirmed" in registry["land_water_semantics"]["5"]
    assert "universal land/water assignment or masking rule" in registry["land_water_semantics"]["5"]
