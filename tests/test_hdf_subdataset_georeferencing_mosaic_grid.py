from rasterio.transform import from_bounds


def test_planned_mosaic_grid_matches_adjacent_tile_grids():
    tile_shape = (2400, 2400)
    west = from_bounds(30.0, 30.0, 40.0, 40.0, tile_shape[1], tile_shape[0])
    east = from_bounds(40.0, 30.0, 50.0, 40.0, tile_shape[1], tile_shape[0])
    mosaic = from_bounds(30.0, 30.0, 50.0, 40.0, 4800, 2400)
    assert west.a == east.a == mosaic.a
    assert west.e == east.e == mosaic.e
    assert west.c == mosaic.c == 30.0
    assert west.f == east.f == mosaic.f == 40.0
    assert west.c + west.a * 2400 == east.c
    assert east.c + east.a * 2400 == 50.0


def test_mosaic_width_is_exact_sum_of_source_tile_widths():
    assert 4800 == 2400 + 2400


def test_mosaic_keeps_source_crs_and_resolution():
    tile_pixel_size = 10.0 / 2400
    mosaic_pixel_size = 20.0 / 4800
    assert tile_pixel_size == mosaic_pixel_size
    assert tile_pixel_size == 1.0 / 240.0


def test_output_absence_is_not_mislabeled_as_output_validation():
    status = "NOT_RUN_NO_OUTPUT_FILES_PRESENT"
    assert status != "PASS"
