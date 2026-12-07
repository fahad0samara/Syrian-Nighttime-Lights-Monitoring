import importlib.util
from pathlib import Path

import numpy as np
import pytest
from rasterio.io import MemoryFile
from rasterio.transform import from_origin

SPEC = importlib.util.spec_from_file_location(
    "process_pilot_pipeline",
    Path(__file__).resolve().parents[1] / "scripts/process_pilot_pipeline.py",
)
PIPELINE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PIPELINE)


def test_geotiff_band_stack_preserves_fixed_band_order_and_marks_missing_optional_layers():
    rad = np.full((2, 3), 11, dtype=np.float32)
    qa = np.full((2, 3), 22, dtype=np.uint8)
    num = np.full((2, 3), 44, dtype=np.uint8)

    stack, availability = PIPELINE.build_geotiff_band_stack(rad, qa, None, num, None)

    assert stack.shape == (5, 2, 3)
    np.testing.assert_array_equal(stack[0], rad)
    np.testing.assert_array_equal(stack[1], qa)
    assert np.isnan(stack[2]).all()
    np.testing.assert_array_equal(stack[3], num)
    assert np.isnan(stack[4]).all()
    assert availability == {
        "snow_covered_available": "false",
        "land_water_mask_available": "false",
    }


def test_geotiff_band_stack_writes_optional_layers_in_their_fixed_slots():
    layers = [np.full((2, 2), value) for value in (1, 2, 3, 4, 5)]
    stack, availability = PIPELINE.build_geotiff_band_stack(*layers)

    assert [float(stack[i, 0, 0]) for i in range(5)] == [1, 2, 3, 4, 5]
    assert availability == {
        "snow_covered_available": "true",
        "land_water_mask_available": "true",
    }


def test_geotiff_band_stack_rejects_mismatched_optional_layer_shape():
    with pytest.raises(ValueError, match="snow_covered layer shape"):
        PIPELINE.build_geotiff_band_stack(
            np.ones((2, 2)), np.ones((2, 2)), np.ones((1, 2)), np.ones((2, 2)), None
        )


def test_clipped_geotiff_preserves_optional_layer_availability_tags():
    profile = {
        "driver": "GTiff",
        "height": 3,
        "width": 4,
        "count": 5,
        "dtype": "float32",
        "crs": "EPSG:4326",
        "transform": from_origin(30, 40, 1 / 240, 1 / 240),
        "nodata": np.nan,
    }
    with MemoryFile() as source_mem, MemoryFile() as clipped_mem:
        with source_mem.open(**profile) as source:
            source.write(np.ones((5, 3, 4), dtype=np.float32))
            source.update_tags(
                snow_covered_available="false",
                land_water_mask_available="true",
            )
            with clipped_mem.open(**profile) as clipped:
                clipped.write(source.read())
                PIPELINE.copy_geotiff_product_tags(source, clipped)
        with clipped_mem.open() as clipped:
            tags = clipped.tags()
            assert tags["snow_covered_available"] == "false"
            assert tags["land_water_mask_available"] == "true"
            assert clipped.count == 5


def test_boundary_layers_are_reprojected_to_raster_crs():
    import geopandas as gpd
    from shapely.geometry import box

    adm0 = gpd.GeoDataFrame(
        {"id": [1]}, geometry=[box(30, 30, 31, 31)], crs="EPSG:4326"
    )
    adm1 = gpd.GeoDataFrame(
        {"id": [1]}, geometry=[box(30, 30, 31, 31)], crs="EPSG:4326"
    )
    projected0 = adm0.to_crs("EPSG:3857")
    projected1 = adm1.to_crs("EPSG:3857")

    aligned0, aligned1 = PIPELINE.validate_and_align_boundary_layers(
        projected0, projected1, "EPSG:4326"
    )

    assert aligned0.crs.to_epsg() == 4326
    assert aligned1.crs.to_epsg() == 4326
    assert aligned0.geometry.iloc[0].bounds == pytest.approx((30, 30, 31, 31))
    assert aligned1.geometry.iloc[0].bounds == pytest.approx((30, 30, 31, 31))


def test_boundary_validation_rejects_missing_crs_and_empty_geometries():
    import geopandas as gpd
    from shapely.geometry import GeometryCollection, box

    missing_crs = gpd.GeoDataFrame({"id": [1]}, geometry=[box(30, 30, 31, 31)])
    with pytest.raises(ValueError, match="no CRS"):
        PIPELINE.validate_and_align_boundary_layers(
            missing_crs, missing_crs, "EPSG:4326"
        )

    empty = gpd.GeoDataFrame(
        {"id": [1]}, geometry=[GeometryCollection()], crs="EPSG:4326"
    )
    valid = gpd.GeoDataFrame(
        {"id": [1]}, geometry=[box(30, 30, 31, 31)], crs="EPSG:4326"
    )
    with pytest.raises(ValueError, match="empty geometries"):
        PIPELINE.validate_and_align_boundary_layers(empty, valid, "EPSG:4326")


def test_administrative_crop_uses_pixel_center_rule_and_preserves_valid_zero():
    from rasterio.mask import mask
    from shapely.geometry import box

    profile = {
        "driver": "GTiff",
        "height": 4,
        "width": 4,
        "count": 1,
        "dtype": "float32",
        "crs": "EPSG:4326",
        "transform": from_origin(30, 34, 1, 1),
        "nodata": np.nan,
    }
    values = np.zeros((1, 4, 4), dtype=np.float32)
    values[0, 0, 0] = 7.0
    polygon = box(31.1, 31.1, 32.9, 32.9)
    with MemoryFile() as memfile:
        with memfile.open(**profile) as src:
            src.write(values)
            clipped, transform = mask(
                src,
                [polygon.__geo_interface__],
                crop=True,
                nodata=np.nan,
                all_touched=False,
            )
    assert clipped.shape == (1, 2, 2)
    assert transform.c == pytest.approx(31.0)
    assert transform.f == pytest.approx(33.0)
    assert np.isfinite(clipped).all()
    assert np.equal(clipped, 0).all()


def test_governorate_result_completeness_accepts_exactly_one_row_per_code():
    results = [{"adm1_pcode": "SY01"}, {"adm1_pcode": "SY02"}]
    assert PIPELINE.validate_governorate_result_completeness(results, ["SY01", "SY02"])


@pytest.mark.parametrize(
    ("results", "expected", "message"),
    [
        ([{"adm1_pcode": "SY01"}], ["SY01", "SY02"], "missing"),
        (
            [{"adm1_pcode": "SY01"}, {"adm1_pcode": "SY01"}],
            ["SY01"],
            "duplicate",
        ),
        (
            [{"adm1_pcode": "SY01"}, {"adm1_pcode": "SY03"}],
            ["SY01", "SY02"],
            "missing",
        ),
    ],
)
def test_governorate_result_completeness_rejects_missing_or_duplicate_rows(
    results, expected, message
):
    with pytest.raises((RuntimeError, ValueError), match=message):
        PIPELINE.validate_governorate_result_completeness(results, expected)


def test_pixel_areas_match_affine_grid_rows_and_spherical_rectangle_total():
    from rasterio.coords import BoundingBox

    rows, cols = 240, 480
    transform = from_origin(30.0, 40.0, 1 / 240, 1 / 240)
    bounds = BoundingBox(30.0, 39.0, 32.0, 40.0)
    dx, dy = PIPELINE.validate_north_up_geographic_grid(transform, cols, rows, bounds)
    assert dx == pytest.approx(1 / 240)
    assert dy == pytest.approx(1 / 240)

    areas = PIPELINE.compute_pixel_areas(
        bounds.bottom, bounds.top, rows, cols, bounds.left, bounds.right
    )
    assert areas.shape == (rows, cols)
    assert np.isfinite(areas).all()
    assert (areas > 0).all()
    np.testing.assert_allclose(areas[:, 0], areas[:, -1], rtol=0, atol=0)
    assert areas[0, 0] < areas[-1, 0]  # larger cells toward the equator

    lat0, lat1 = np.radians([bounds.bottom, bounds.top])
    expected_total = (
        PIPELINE.EARTH_RADIUS_M**2
        * np.radians(bounds.right - bounds.left)
        * (np.sin(lat1) - np.sin(lat0))
    )
    assert areas.sum() == pytest.approx(expected_total, rel=1e-12)


def test_grid_validation_rejects_rotated_affine_and_inconsistent_bounds():
    from rasterio.coords import BoundingBox
    from affine import Affine

    bounds = BoundingBox(30.0, 39.0, 32.0, 40.0)
    with pytest.raises(ValueError, match="Rotated/sheared"):
        PIPELINE.validate_north_up_geographic_grid(
            Affine(1 / 240, 0.001, 30, 0, -1 / 240, 40),
            480,
            240,
            bounds,
        )
    with pytest.raises(ValueError, match="bounds do not agree"):
        PIPELINE.validate_north_up_geographic_grid(
            from_origin(30.0, 40.0, 1 / 240, 1 / 240),
            480,
            240,
            BoundingBox(30.0, 39.0, 31.9, 40.0),
        )


@pytest.mark.parametrize(
    "args",
    [
        (0, 0, 1, 1, 0, 1),
        (91, 92, 1, 1, 0, 1),
        (0, 1, 0, 1, 0, 1),
        (0, 1, 1, 1, 2, 1),
    ],
)
def test_pixel_area_calculation_rejects_invalid_grid_parameters(args):
    with pytest.raises(ValueError):
        PIPELINE.compute_pixel_areas(*args)
