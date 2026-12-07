from rasterio.transform import from_bounds
import numpy as np

SHAPE = (2400, 2400)
TILES = {"h21v05": (30.0, 30.0, 40.0, 40.0), "h22v05": (40.0, 30.0, 50.0, 40.0)}


def test_tiles_share_exact_meridian_without_overlap_or_gap():
    west = TILES["h21v05"]
    east = TILES["h22v05"]
    assert west[2] == east[0] == 40.0
    assert west[1] == east[1]
    assert west[3] == east[3]
    assert west[2] - west[0] == 10.0
    assert east[2] - east[0] == 10.0


def test_adjacent_tile_pixel_centers_are_distinct_and_ordered():
    west = TILES["h21v05"]
    east = TILES["h22v05"]
    west_dx = (west[2] - west[0]) / SHAPE[1]
    east_dx = (east[2] - east[0]) / SHAPE[1]
    west_last_center = west[0] + (SHAPE[1] - 0.5) * west_dx
    east_first_center = east[0] + 0.5 * east_dx
    assert west_last_center < 40.0 < east_first_center
    assert np.isclose(east_first_center - west_last_center, west_dx)


def test_tile_transforms_are_contiguous_at_shared_edge():
    west_transform = from_bounds(*TILES["h21v05"], SHAPE[1], SHAPE[0])
    east_transform = from_bounds(*TILES["h22v05"], SHAPE[1], SHAPE[0])
    assert west_transform.a == east_transform.a
    assert west_transform.e == east_transform.e
    assert west_transform.c + west_transform.a * SHAPE[1] == east_transform.c
