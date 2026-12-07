import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "readiness" / "project_closure_2026_11"


def test_maiac_dust_pixel_forensics_reconstructs_six_records_from_one_orbit():
    audit = json.loads(
        (BASE / "mcd19a2_dust_best_quality_pixel_forensics_2024_08_13.json").read_text(
            encoding="utf-8"
        )
    )
    table = pd.read_csv(
        BASE / "mcd19a2_dust_best_quality_pixel_forensics_2024_08_13.csv"
    )
    assert audit["record_count"] == 6
    assert len(table) == 6
    assert set(table["governorate"]) == {"Rural Damascus", "Homs", "Dar'a"}
    assert set(table["tile"]) == {"h21v05"}
    assert set(table["orbit_index"]) == {1}
    assert set(table["orbit_timestamp"]) == {"20242260800T"}
    assert set(table["aod_qa_raw"]) == {16385}
    assert set(table["aerosol_model_bits_13_14"]) == {2}
    assert set(table["aod_quality_bits_8_11"]) == {0}
    assert set(table["cloud_mask_bits_0_2"]) == {1}
    assert set(table["surface_mask_bits_3_4"]) == {0}
    assert set(table["adjacency_mask_bits_5_7"]) == {0}
    assert set(table["glint_bit_12"]) == {0}
    assert set(table["science_quality_flag"]) == {"Not Investigated"}
    assert (
        audit["conclusion"]
        == "SIX_STRICT_DUST_MODEL_PIXELS_CONFIRMED_AS_QA_CODED_RECORDS_ONLY_NOT_INDEPENDENT_DUST_OBSERVATIONS"
    )
