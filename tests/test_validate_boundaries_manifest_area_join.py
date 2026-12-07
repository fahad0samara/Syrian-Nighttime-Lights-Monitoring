import geopandas as gpd
from shapely.geometry import box
import pytest

from scripts.validate_boundaries import build_governorate_manifest_rows


def test_manifest_projected_area_is_joined_by_pcode_not_row_position():
    native = gpd.GeoDataFrame(
        {
            "adm1_pcode": ["SY01", "SY02"],
            "adm1_name": ["Damascus", "Aleppo"],
            "adm1_name1": ["????", "???"],
            "area_sqkm": [1.0, 2.0],
        },
        geometry=[box(0, 0, 1, 1), box(0, 0, 2, 2)],
        crs="EPSG:4326",
    )
    projected = gpd.GeoDataFrame(
        {"adm1_pcode": ["SY02", "SY01"]},
        geometry=[box(0, 0, 2000, 2000), box(0, 0, 1000, 1000)],
        crs="EPSG:6933",
    )
    rows = build_governorate_manifest_rows(native, projected)
    assert [row["adm1_pcode"] for row in rows] == ["SY01", "SY02"]
    assert [row["equal_area_epsg6933_sqkm"] for row in rows] == [1.0, 4.0]


def test_manifest_area_join_rejects_duplicate_projected_pcodes():
    native = gpd.GeoDataFrame(
        {
            "adm1_pcode": ["SY01"],
            "adm1_name": ["Damascus"],
            "adm1_name1": ["????"],
            "area_sqkm": [1.0],
        },
        geometry=[box(0, 0, 1, 1)],
        crs="EPSG:4326",
    )
    projected = gpd.GeoDataFrame(
        {"adm1_pcode": ["SY01", "SY01"]},
        geometry=[box(0, 0, 1000, 1000), box(0, 0, 2000, 2000)],
        crs="EPSG:6933",
    )
    with pytest.raises(ValueError, match="duplicate P-codes"):
        build_governorate_manifest_rows(native, projected)


def test_manifest_area_join_rejects_missing_or_extra_pcodes():
    native = gpd.GeoDataFrame(
        {
            "adm1_pcode": ["SY01"],
            "adm1_name": ["Damascus"],
            "adm1_name1": ["????"],
            "area_sqkm": [1.0],
        },
        geometry=[box(0, 0, 1, 1)],
        crs="EPSG:4326",
    )
    projected = gpd.GeoDataFrame(
        {"adm1_pcode": ["SY02"]}, geometry=[box(0, 0, 1000, 1000)], crs="EPSG:6933"
    )
    with pytest.raises(ValueError, match="P-code sets do not match"):
        build_governorate_manifest_rows(native, projected)
