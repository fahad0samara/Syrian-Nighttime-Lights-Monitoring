import numpy as np
import pytest

from scripts.audit_noaa_ims_snow_crosscheck_2026_12_05 import (
    parse_filename_date,
    residualized_rank_correlation,
    snow_fraction_from_ims_values,
    valid_date_from_filename_date,
)


def test_ims_geotiff_valid_date_is_day_after_filename_date():
    assert valid_date_from_filename_date("2024-01-03") == "2024-01-04"
    assert valid_date_from_filename_date("2024-02-29") == "2024-03-01"


def test_parse_ims_geotiff_filename_date():
    assert parse_filename_date("ims2024003_4km_GIS_v1.3.tif.gz") == "2024-01-03"


def test_parse_ims_geotiff_rejects_unexpected_filename():
    with pytest.raises(ValueError, match="Unexpected IMS GeoTIFF filename"):
        parse_filename_date("ims2024003_4km_GIS_v1.2.tif.gz")


def test_ims_snow_fraction_excludes_water_ice_and_outside_classes():
    values = np.array([0, 1, 2, 2, 3, 4, 4], dtype=np.uint8)
    snow, land, fraction = snow_fraction_from_ims_values(values)
    assert snow == 2
    assert land == 4
    assert fraction == 0.5


def test_residualized_rank_correlation_returns_finite_value():
    import pandas as pd

    frame = pd.DataFrame(
        {
            "x": [1, 2, 3, 2, 3, 4, 4, 5, 6, 5, 6, 7],
            "y": [2, 3, 4, 3, 4, 5, 5, 6, 7, 6, 7, 8],
            "month": ["a"] * 6 + ["b"] * 6,
            "province": ["p1", "p1", "p2", "p2", "p3", "p3"] * 2,
        }
    )
    n, value = residualized_rank_correlation(frame, "x", "y", ("month", "province"))
    assert n == len(frame)
    assert value is not None
    assert -1.0 <= value <= 1.0
