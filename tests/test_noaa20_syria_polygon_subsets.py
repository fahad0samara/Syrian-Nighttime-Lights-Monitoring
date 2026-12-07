import json
import struct

import numpy as np

from scripts.acquire_noaa20_syria_monthly_polygon_subsets import (
    TILE_WINDOWS,
    build_governorate_masks,
    decode_dods,
)


def test_tile_windows_cover_the_full_syria_adm0_extent():
    assert TILE_WINDOWS == {
        "h21v05": {
            "row_start": 643,
            "row_end": 1843,
            "col_start": 1347,
            "col_end": 2399,
        },
        "h22v05": {
            "row_start": 643,
            "row_end": 1843,
            "col_start": 0,
            "col_end": 571,
        },
    }


def test_governorate_masks_reconcile_to_14_adm1_polygons(tmp_path):
    summary = build_governorate_masks(tmp_path)
    assert summary["adm1_count"] == 14
    assert summary["adm0_adm1_symmetric_difference_area_degrees2"] == 0.0
    assert summary["total_syria_pixel_centers"] == 1_070_304
    assert summary["tiles"]["h21v05"]["inside_syria_pixel_centers"] == 837_282
    assert summary["tiles"]["h22v05"]["inside_syria_pixel_centers"] == 233_022
    for tile in TILE_WINDOWS:
        mask = np.load(tmp_path / f"governorate_mask_{tile}.npy", allow_pickle=False)
        assert set(np.unique(mask)).issubset(set(range(15)))
        assert (
            int(np.count_nonzero(mask))
            == summary["tiles"][tile]["inside_syria_pixel_centers"]
        )
    codebook = json.loads(
        (tmp_path / "governorate_codebook.json").read_text(encoding="utf-8")
    )
    assert len(codebook) == 14


def test_dods_decoder_handles_xdr_byte_padding():
    header = (
        "Dataset {\n"
        "    Byte /HDFEOS/AllAngle_Composite_Snow_Free_Quality[1][3];\n"
        "} sample;\nData:\n"
    ).encode("ascii")
    payload = header + struct.pack(">II", 3, 3) + bytes([1, 0, 1, 0])
    arrays = decode_dods(payload)
    np.testing.assert_array_equal(
        arrays["AllAngle_Composite_Snow_Free_Quality"],
        np.array([[1, 0, 1]], dtype=np.uint8),
    )
