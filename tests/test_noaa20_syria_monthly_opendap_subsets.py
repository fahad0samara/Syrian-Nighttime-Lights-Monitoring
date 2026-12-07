import struct

import numpy as np
import pytest

from scripts.acquire_noaa20_syria_monthly_opendap_subsets import (
    TILE_WINDOWS,
    decode_dods,
    expected_months,
)


def _dods_payload():
    header = (
        "Dataset {\n"
        "    UInt16 /HDFEOS/AllAngle_Composite_Snow_Free_Num[2][2];\n"
        "    Float32 /HDFEOS/AllAngle_Composite_Snow_Free[2][2];\n"
        "    Byte /HDFEOS/AllAngle_Composite_Snow_Free_Quality[2][2];\n"
        "} sample;\nData:\n"
    ).encode("ascii")
    data = b"".join(
        [
            struct.pack(">II", 4, 4),
            np.asarray([1, 2, 3, 4], dtype=">u4").tobytes(),
            struct.pack(">II", 4, 4),
            np.asarray([0.25, 0.5, 1.0, 2.0], dtype=">f4").tobytes(),
            struct.pack(">II", 4, 4),
            bytes([0, 1, 0, 1]),
        ]
    )
    return header + data


def test_expected_month_range_is_29_contiguous_months():
    months = expected_months()
    assert len(months) == 29
    assert months[0] == "2023-01"
    assert months[-1] == "2025-05"
    assert len(set(months)) == 29


def test_syria_tile_windows_cover_h21_and_h22_not_h20():
    assert set(TILE_WINDOWS) == {"h21v05", "h22v05"}
    h21 = TILE_WINDOWS["h21v05"]
    h22 = TILE_WINDOWS["h22v05"]
    assert (h21["row_start"], h21["row_end"]) == (720, 1919)
    assert (h22["row_start"], h22["row_end"]) == (720, 1919)
    assert (h21["col_start"], h21["col_end"]) == (1200, 2399)
    assert (h22["col_start"], h22["col_end"]) == (0, 719)


def test_dods_binary_decoder_reconstructs_uint16_float32_and_byte_arrays():
    arrays = decode_dods(_dods_payload())
    np.testing.assert_array_equal(
        arrays["AllAngle_Composite_Snow_Free_Num"],
        np.array([[1, 2], [3, 4]], dtype=np.uint16),
    )
    np.testing.assert_array_equal(
        arrays["AllAngle_Composite_Snow_Free"],
        np.array([[0.25, 0.5], [1.0, 2.0]], dtype=np.float32),
    )
    np.testing.assert_array_equal(
        arrays["AllAngle_Composite_Snow_Free_Quality"],
        np.array([[0, 1], [0, 1]], dtype=np.uint8),
    )


def test_dods_decoder_rejects_missing_data_section():
    with pytest.raises(ValueError, match="no Data section"):
        decode_dods(
            b"Dataset { UInt16 /HDFEOS/AllAngle_Composite_Snow_Free_Num[2][2]; }"
        )


def test_dods_decoder_rejects_truncated_array_payload():
    payload = _dods_payload()[:-2]
    with pytest.raises(ValueError):
        decode_dods(payload)
