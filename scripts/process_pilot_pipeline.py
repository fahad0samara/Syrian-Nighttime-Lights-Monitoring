"""
Controlled Pilot Processing Pipeline (Pre-Acquisition Reviewed)
Project: Syrian Nighttime Lights Monitoring
Scope: 2023 Pilot Processing, Tile Mosaicing, Quality Masking, and Area-Aware Zonal Indicators
"""

import pyproj
from shapely.ops import transform as shapely_transform
from shapely.geometry import box as shapely_box

import os
import glob
import math
import re
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import mapping
import rasterio
from rasterio.mask import mask
from rasterio.transform import from_bounds
from rasterio.features import geometry_mask

EARTH_RADIUS_M = 6371008.8  # WGS84 authalic sphere radius


def require_mosaiced_layer(mosaiced_layers, layer_name):
    """Fail closed when a required VNP46A3 science layer is absent."""
    value = mosaiced_layers.get(layer_name)
    if value is None:
        raise ValueError(f"Required VNP46A3 layer is missing: {layer_name}")
    return value


def prepare_float_product_layer(values):
    """Cast a float science layer without replacing its official FillValue sentinel.

    Collection 2.0 radiance is already expressed in physical units (scale 1, offset 0).
    Keep -999.9 intact so downstream QA can distinguish official fill from NaN/Inf.
    """
    if values is None:
        return None
    return np.asarray(values, dtype=np.float32)


def copy_geotiff_product_tags(source, destination):
    """Preserve dataset-level product provenance/availability tags on derived rasters."""
    tags = source.tags()
    if tags:
        destination.update_tags(**tags)


def build_geotiff_band_stack(rad, qa, snow, num, lwm):
    """Build the fixed five-band product in its documented order.

    Missing optional layers are represented by NaN (the dataset NoData value),
    never by unwritten/zero-initialized storage. Availability is returned
    separately so downstream code does not mistake an all-NoData layer for data.
    """
    required = {
        "radiance": np.asarray(rad, dtype=np.float32),
        "quality": np.asarray(qa, dtype=np.float32),
        "observations": np.asarray(num, dtype=np.float32),
    }
    shape = required["radiance"].shape
    for name, array in required.items():
        if array.shape != shape:
            raise ValueError(
                f"{name} layer shape {array.shape} does not match radiance {shape}"
            )

    optional = {}
    for name, values in (("snow_covered", snow), ("land_water_mask", lwm)):
        if values is None:
            optional[name] = np.full(shape, np.nan, dtype=np.float32)
        else:
            array = np.asarray(values, dtype=np.float32)
            if array.shape != shape:
                raise ValueError(
                    f"{name} layer shape {array.shape} does not match radiance {shape}"
                )
            optional[name] = array

    stack = np.stack(
        [
            required["radiance"],
            required["quality"],
            optional["snow_covered"],
            required["observations"],
            optional["land_water_mask"],
        ]
    )
    availability = {
        "snow_covered_available": str(snow is not None).lower(),
        "land_water_mask_available": str(lwm is not None).lower(),
    }
    return stack, availability


def get_authoritative_tile_bounds(tile_id, metadata_dict=None):
    """
    Retrieves authoritative bounding box (min_lon, min_lat, max_lon, max_lat) in EPSG:4326
    derived from official CMR catalog metadata or NASA Land SIPS standard equal-angle grid:
    - CRS: EPSG:4326 (WGS84 2D Geographic Coordinates)
    - Grid formulation:
        Lon_min = -180.0 + h * 10.0
        Lon_max = -180.0 + (h + 1) * 10.0
        Lat_min = 90.0 - (v + 1) * 10.0
        Lat_max = 90.0 - v * 10.0
    For pilot granules covering Syria:
      h21v05 -> (30.0, 30.0, 40.0, 40.0) in EPSG:4326
      h22v05 -> (40.0, 30.0, 50.0, 40.0) in EPSG:4326
    """
    if metadata_dict and "spatial_extent" in metadata_dict:
        # Extract directly from CMR spatial bounding rectangle
        rect = metadata_dict["spatial_extent"]["horizontal_spatial_domain"]["geometry"][
            "bounding_rectangles"
        ][0]
        return (
            float(rect["west_bounding_coordinate"]),
            float(rect["south_bounding_coordinate"]),
            float(rect["east_bounding_coordinate"]),
            float(rect["north_bounding_coordinate"]),
        )

    # Fallback to standard NASA Land SIPS equal-angle tiling grid
    match = re.search(r"h(\d{2})v(\d{2})", tile_id)
    if not match:
        raise ValueError(f"Invalid tile identifier format: {tile_id}")
    h, v = int(match.group(1)), int(match.group(2))
    lon_min = -180.0 + h * 10.0
    lon_max = -180.0 + (h + 1) * 10.0
    lat_min = 90.0 - (v + 1) * 10.0
    lat_max = 90.0 - v * 10.0
    return (lon_min, lat_min, lon_max, lat_max)


def validate_north_up_geographic_grid(transform, width, height, bounds, tolerance=1e-9):
    """Fail closed unless raster bounds, dimensions, and affine describe one north-up geographic grid."""
    if width <= 0 or height <= 0:
        raise ValueError("Raster grid dimensions must be positive.")
    if abs(transform.b) > tolerance or abs(transform.d) > tolerance:
        raise ValueError(
            "Rotated/sheared geographic grids are not supported for pixel-area calculation."
        )
    if transform.a <= 0 or transform.e >= 0:
        raise ValueError(
            "Expected eastward-positive and north-up (negative y) pixel resolution."
        )
    expected = (
        transform.c,
        transform.f + height * transform.e,
        transform.c + width * transform.a,
        transform.f,
    )
    actual = (bounds.left, bounds.bottom, bounds.right, bounds.top)
    if not np.allclose(actual, expected, rtol=0.0, atol=tolerance):
        raise ValueError(
            f"Raster bounds do not agree with affine transform and dimensions: {actual} != {expected}"
        )
    return float(transform.a), float(abs(transform.e))


def compute_pixel_areas(lat_min, lat_max, num_rows, num_cols, lon_min, lon_max):
    """
    Computes latitude-adjusted authalic surface area (m^2) for each cell in an unprojected geographic grid.
    Area varies strictly with latitude due to meridional convergence:
      A(phi) = R^2 * d_lambda * (sin(phi_north) - sin(phi_south))
    Uses the WGS84 authalic sphere radius R = 6371008.8 m.

    Note on Boundary Intersection Method:
    Governorate zonal statistics use centroid-based binary rasterization (rasterio.features.geometry_mask).
    A 15 arc-second cell (~500m) is assigned to a governorate if and only if its cell center falls within
    the administrative polygon. This is a discrete pixel-center assignment, not fractional polygon clipping.
    """
    if num_rows <= 0 or num_cols <= 0:
        raise ValueError("Pixel-area grid dimensions must be positive.")
    if not all(np.isfinite(v) for v in (lat_min, lat_max, lon_min, lon_max)):
        raise ValueError("Pixel-area bounds must be finite.")
    if not (-90.0 <= lat_min < lat_max <= 90.0):
        raise ValueError("Latitude bounds must satisfy -90 <= min < max <= 90.")
    if not (lon_min < lon_max):
        raise ValueError("Longitude bounds must satisfy min < max.")
    d_lon_rad = math.radians((lon_max - lon_min) / num_cols)
    lat_edges = np.linspace(math.radians(lat_max), math.radians(lat_min), num_rows + 1)

    sin_north = np.sin(lat_edges[:-1])
    sin_south = np.sin(lat_edges[1:])
    row_areas = (EARTH_RADIUS_M**2) * d_lon_rad * (sin_north - sin_south)

    # Broadcast row areas to full 2D array
    areas_2d = np.repeat(row_areas[:, np.newaxis], num_cols, axis=1)
    return areas_2d


def compute_zonal_indicators(
    radiance_arr,
    quality_arr,
    snow_covered_arr,
    obs_num_arr,
    area_arr,
    poly_mask,
    pcode,
    name_en,
    name_ar,
    month,
    land_water_arr=None,
    vector_geom=None,
    raster_bounds=None,
    raster_footprint_geom=None,
    tile_bounds_list=None,
    vector_area_sqkm=None,
    radiance_fill_val=-999.9,
):
    """
    Computes area-aware zonal candidate indicators for a single governorate polygon mask.
    Orthogonally decouples Land_Water_Mask surface classification from retrieval Quality (QA).

    Independent Dimensions:
    1. Surface Classification (from Land_Water_Mask):
       - Known Land: Classes 0 (Land & Desert), 1 (Land no Desert) - primary terrestrial denominator.
       - Permanent Water: Classes 2 (Inland Water), 3 (Sea Water) - excluded from known land across all QA.
       - Coastal Mixed: Class 5 (Coastal transition) - kept separate from permanent water and known land.
       - Unknown Surface: Class 255 or unrecognized classes - excluded from primary known-land denominator.
    2. Quality Classification (from QA and Radiance):
       - QA=0 is the product Good class; Num is a separate observation-count field, not a QA threshold.
       - QA=1 is Poor; Num does not define the QA class.
       - QA=2 is the Gap-Filled class; this label alone does not establish the algorithm, source period, or whether observations were cloud-free.
       - QA=255 is the Fill class. Radiance Fill is the exact float32 value -999.9; non-finite values are handled separately.

    Footprint vs Discretization Reconciliation:
    - Calculates geometric intersection between vector_geom and raster_bounds.
    - Reports:
      * vector_polygon_area_sqkm: Area of vector polygon.
      * raster_selected_area_sqkm: Area represented by selected pixel centers.
      * boundary_discretization_diff_sqkm: Signed difference (raster - vector).
      * genuine_footprint_gap_sqkm: Area of polygon outside raster mosaic footprint.
    """
    expected_shape = np.shape(radiance_arr)
    required_arrays = {
        "quality_arr": quality_arr,
        "area_arr": area_arr,
        "poly_mask": poly_mask,
    }
    for array_name, array in required_arrays.items():
        if np.shape(array) != expected_shape:
            raise ValueError(
                f"{array_name} shape {np.shape(array)} does not match radiance shape {expected_shape}."
            )
    for array_name, array in (
        ("snow_covered_arr", snow_covered_arr),
        ("obs_num_arr", obs_num_arr),
        ("land_water_arr", land_water_arr),
    ):
        if array is not None and np.shape(array) != expected_shape:
            raise ValueError(
                f"{array_name} shape {np.shape(array)} does not match radiance shape {expected_shape}."
            )
    area_values = np.asarray(area_arr)
    if not np.isfinite(area_values).all() or np.any(area_values <= 0):
        raise ValueError(
            "area_arr must contain only finite, strictly positive cell areas."
        )

    if not np.any(poly_mask):
        return None

    rad_sub = radiance_arr[poly_mask]
    qa_sub = quality_arr[poly_mask]
    snow_sub = (
        snow_covered_arr[poly_mask]
        if snow_covered_arr is not None
        else np.full_like(rad_sub, np.nan)
    )
    # Missing optional Num SDS is unavailable, not an observed zero count.
    num_sub = (
        obs_num_arr[poly_mask]
        if obs_num_arr is not None
        else np.full(rad_sub.shape, np.nan, dtype=np.float64)
    )
    area_sub = area_arr[poly_mask]
    lwm_sub = land_water_arr[poly_mask] if land_water_arr is not None else None

    # 1. Independent Quality Classification (User Guide Col 2.0, Table 12, p. 24)
    # Valid QA values: 0 (Good), 1 (Poor), 2 (Gap-filled), 255 (Fill)
    is_qa_good = qa_sub == 0
    is_qa_poor = qa_sub == 1
    is_qa_gap_filled = qa_sub == 2
    is_qa_fill = qa_sub == 255
    is_qa_unexpected = ~np.isin(qa_sub, [0, 1, 2, 255])

    # 2. Independent Radiance Validity (Exhaustive & Mutually Exclusive Partition)
    # Strict exact equality against float32 FillValue - no relaxed tolerances (np.isclose rejected).
    target_fill = np.float32(radiance_fill_val)
    is_rad_official_fill = rad_sub == target_fill
    is_rad_nan = np.isnan(rad_sub)

    is_rad_neginf = np.isneginf(rad_sub)
    is_rad_posinf = np.isposinf(rad_sub)
    is_rad_other_negative = (rad_sub < 0.0) & (~is_rad_official_fill) & (~is_rad_neginf)
    is_rad_valid = (rad_sub >= 0.0) & np.isfinite(rad_sub)
    is_rad_other_invalid = is_rad_neginf | is_rad_posinf | is_rad_other_negative

    # 3. Independent Surface Classification (User Guide Col 2.0, Table 11, p. 15)
    if lwm_sub is not None:
        has_surface_mask = True
        is_surf_land = np.isin(lwm_sub, [0, 1])
        is_surf_inland_water = lwm_sub == 2
        is_surf_sea_water = lwm_sub == 3
        is_surf_water = is_surf_inland_water | is_surf_sea_water
        is_surf_coastal = lwm_sub == 5
        is_surf_unknown = ~np.isin(lwm_sub, [0, 1, 2, 3, 5])
    else:
        has_surface_mask = False
        # Absence of Land_Water_Mask: DO NOT assume valid radiance is land!
        # Classify 100% of pixels as Unknown Surface.
        is_surf_land = np.zeros_like(rad_sub, dtype=bool)
        is_surf_inland_water = np.zeros_like(rad_sub, dtype=bool)
        is_surf_sea_water = np.zeros_like(rad_sub, dtype=bool)
        is_surf_water = np.zeros_like(rad_sub, dtype=bool)
        is_surf_coastal = np.zeros_like(rad_sub, dtype=bool)
        is_surf_unknown = np.ones_like(rad_sub, dtype=bool)

    # 4. Orthogonal Cross-Tabulation Matrix [Surface x Quality]
    cross_tabulation = {
        "land": {
            "good_count": int(np.sum(is_surf_land & is_qa_good)),
            "good_area_sqkm": float(np.sum(area_sub[is_surf_land & is_qa_good]) / 1e6),
            "poor_count": int(np.sum(is_surf_land & is_qa_poor)),
            "poor_area_sqkm": float(np.sum(area_sub[is_surf_land & is_qa_poor]) / 1e6),
            "gap_filled_count": int(np.sum(is_surf_land & is_qa_gap_filled)),
            "gap_filled_area_sqkm": float(
                np.sum(area_sub[is_surf_land & is_qa_gap_filled]) / 1e6
            ),
            "fill_count": int(np.sum(is_surf_land & is_qa_fill)),
            "fill_area_sqkm": float(np.sum(area_sub[is_surf_land & is_qa_fill]) / 1e6),
            "unexpected_count": int(np.sum(is_surf_land & is_qa_unexpected)),
            "unexpected_area_sqkm": float(
                np.sum(area_sub[is_surf_land & is_qa_unexpected]) / 1e6
            ),
        },
        "permanent_water": {
            "good_count": int(np.sum(is_surf_water & is_qa_good)),
            "good_area_sqkm": float(np.sum(area_sub[is_surf_water & is_qa_good]) / 1e6),
            "poor_count": int(np.sum(is_surf_water & is_qa_poor)),
            "poor_area_sqkm": float(np.sum(area_sub[is_surf_water & is_qa_poor]) / 1e6),
            "gap_filled_count": int(np.sum(is_surf_water & is_qa_gap_filled)),
            "gap_filled_area_sqkm": float(
                np.sum(area_sub[is_surf_water & is_qa_gap_filled]) / 1e6
            ),
            "fill_count": int(np.sum(is_surf_water & is_qa_fill)),
            "fill_area_sqkm": float(np.sum(area_sub[is_surf_water & is_qa_fill]) / 1e6),
            "unexpected_count": int(np.sum(is_surf_water & is_qa_unexpected)),
            "unexpected_area_sqkm": float(
                np.sum(area_sub[is_surf_water & is_qa_unexpected]) / 1e6
            ),
        },
        "coastal_mixed": {
            "good_count": int(np.sum(is_surf_coastal & is_qa_good)),
            "good_area_sqkm": float(
                np.sum(area_sub[is_surf_coastal & is_qa_good]) / 1e6
            ),
            "poor_count": int(np.sum(is_surf_coastal & is_qa_poor)),
            "poor_area_sqkm": float(
                np.sum(area_sub[is_surf_coastal & is_qa_poor]) / 1e6
            ),
            "gap_filled_count": int(np.sum(is_surf_coastal & is_qa_gap_filled)),
            "gap_filled_area_sqkm": float(
                np.sum(area_sub[is_surf_coastal & is_qa_gap_filled]) / 1e6
            ),
            "fill_count": int(np.sum(is_surf_coastal & is_qa_fill)),
            "fill_area_sqkm": float(
                np.sum(area_sub[is_surf_coastal & is_qa_fill]) / 1e6
            ),
            "unexpected_count": int(np.sum(is_surf_coastal & is_qa_unexpected)),
            "unexpected_area_sqkm": float(
                np.sum(area_sub[is_surf_coastal & is_qa_unexpected]) / 1e6
            ),
        },
        "unknown_surface": {
            "good_count": int(np.sum(is_surf_unknown & is_qa_good)),
            "good_area_sqkm": float(
                np.sum(area_sub[is_surf_unknown & is_qa_good]) / 1e6
            ),
            "poor_count": int(np.sum(is_surf_unknown & is_qa_poor)),
            "poor_area_sqkm": float(
                np.sum(area_sub[is_surf_unknown & is_qa_poor]) / 1e6
            ),
            "gap_filled_count": int(np.sum(is_surf_unknown & is_qa_gap_filled)),
            "gap_filled_area_sqkm": float(
                np.sum(area_sub[is_surf_unknown & is_qa_gap_filled]) / 1e6
            ),
            "fill_count": int(np.sum(is_surf_unknown & is_qa_fill)),
            "fill_area_sqkm": float(
                np.sum(area_sub[is_surf_unknown & is_qa_fill]) / 1e6
            ),
            "unexpected_count": int(np.sum(is_surf_unknown & is_qa_unexpected)),
            "unexpected_area_sqkm": float(
                np.sum(area_sub[is_surf_unknown & is_qa_unexpected]) / 1e6
            ),
        },
    }

    total_polygon_pixels = len(rad_sub)
    total_polygon_area_sqkm = float(np.sum(area_sub) / 1e6)

    # QA breakdown across whole polygon
    n_good = int(np.sum(is_qa_good))
    n_poor = int(np.sum(is_qa_poor))
    n_gap_filled = int(np.sum(is_qa_gap_filled))
    qa_fill_pixels_count = int(np.sum(is_qa_fill))
    qa_unexpected_pixels_count = int(np.sum(is_qa_unexpected))
    area_good_sqkm = float(np.sum(area_sub[is_qa_good]) / 1e6)
    area_poor_sqkm = float(np.sum(area_sub[is_qa_poor]) / 1e6)
    area_gap_sqkm = float(np.sum(area_sub[is_qa_gap_filled]) / 1e6)
    qa_fill_area_sqkm = float(np.sum(area_sub[is_qa_fill]) / 1e6)
    qa_unexpected_area_sqkm = float(np.sum(area_sub[is_qa_unexpected]) / 1e6)

    # Radiance Fill vs Valid breakdown (Exhaustive & Mutually Exclusive Partition)
    radiance_official_fill_count = int(np.sum(is_rad_official_fill))
    radiance_official_fill_area_sqkm = float(
        np.sum(area_sub[is_rad_official_fill]) / 1e6
    )
    radiance_nan_count = int(np.sum(is_rad_nan))
    radiance_nan_area_sqkm = float(np.sum(area_sub[is_rad_nan]) / 1e6)
    radiance_neginf_count = int(np.sum(is_rad_neginf))
    radiance_neginf_area_sqkm = float(np.sum(area_sub[is_rad_neginf]) / 1e6)
    radiance_posinf_count = int(np.sum(is_rad_posinf))
    radiance_posinf_area_sqkm = float(np.sum(area_sub[is_rad_posinf]) / 1e6)
    radiance_other_negative_count = int(np.sum(is_rad_other_negative))
    radiance_other_negative_area_sqkm = float(
        np.sum(area_sub[is_rad_other_negative]) / 1e6
    )
    radiance_valid_pixels_count = int(np.sum(is_rad_valid))
    radiance_valid_area_sqkm = float(np.sum(area_sub[is_rad_valid]) / 1e6)

    radiance_other_invalid_count = (
        radiance_neginf_count + radiance_posinf_count + radiance_other_negative_count
    )
    radiance_other_invalid_area_sqkm = float(
        np.sum(area_sub[is_rad_other_invalid]) / 1e6
    )
    radiance_fill_pixels_count = (
        radiance_official_fill_count + radiance_nan_count + radiance_other_invalid_count
    )
    radiance_fill_area_sqkm = float(np.sum(area_sub[~is_rad_valid]) / 1e6)

    # Exhaustiveness verification: sum of all mutually exclusive categories MUST equal total pixels
    total_classified_radiance = (
        radiance_official_fill_count
        + radiance_nan_count
        + radiance_neginf_count
        + radiance_posinf_count
        + radiance_other_negative_count
        + radiance_valid_pixels_count
    )
    if total_classified_radiance != len(rad_sub):
        raise ValueError(
            f"Radiance classification non-exhaustive: {total_classified_radiance} != {len(rad_sub)}"
        )

    # Surface classes (strictly across ALL QA values)
    n_water = int(np.sum(is_surf_water))
    area_water_sqkm = float(np.sum(area_sub[is_surf_water]) / 1e6)
    n_coastal_mixed = int(np.sum(is_surf_coastal))
    area_coastal_mixed_sqkm = float(np.sum(area_sub[is_surf_coastal]) / 1e6)
    unknown_surface_count = int(np.sum(is_surf_unknown))
    unknown_surface_area_sqkm = float(np.sum(area_sub[is_surf_unknown]) / 1e6)

    # 5. Strict Denominators: Known Land vs Broader Terrestrial
    if has_surface_mask:
        known_land_mask = is_surf_land
        known_land_pixels = int(np.sum(known_land_mask))
        known_land_area_sqkm = float(np.sum(area_sub[known_land_mask]) / 1e6)
        n_fill_land = int(np.sum(is_surf_land & is_qa_fill))
        area_fill_land_sqkm = float(np.sum(area_sub[is_surf_land & is_qa_fill]) / 1e6)

        area_land_good_sqkm = cross_tabulation["land"]["good_area_sqkm"]
        area_land_gap_sqkm = cross_tabulation["land"]["gap_filled_area_sqkm"]

        vop_known_land_pct = (
            (area_land_good_sqkm / known_land_area_sqkm * 100.0)
            if known_land_area_sqkm > 0
            else 0.0
        )
        gfp_known_land_pct = (
            (area_land_gap_sqkm / known_land_area_sqkm * 100.0)
            if known_land_area_sqkm > 0
            else 0.0
        )
        fill_known_land_pct = (
            (area_fill_land_sqkm / known_land_area_sqkm * 100.0)
            if known_land_area_sqkm > 0
            else 0.0
        )
    else:
        # Known Land indicators UNAVAILABLE when Land_Water_Mask is absent
        known_land_mask = None
        known_land_pixels = None
        known_land_area_sqkm = None
        n_fill_land = 0
        area_fill_land_sqkm = 0.0
        vop_known_land_pct = None
        gfp_known_land_pct = None
        fill_known_land_pct = None

    # Broader terrestrial denominator (known land + unknown surface, excluding permanent water and coastal)
    broad_terrestrial_mask = is_surf_land | is_surf_unknown
    broad_terrestrial_pixels = int(np.sum(broad_terrestrial_mask))
    broad_terrestrial_area_sqkm = float(np.sum(area_sub[broad_terrestrial_mask]) / 1e6)
    vop_broad_terrestrial_pct = (
        (
            cross_tabulation["land"]["good_area_sqkm"]
            / broad_terrestrial_area_sqkm
            * 100.0
        )
        if (has_surface_mask and broad_terrestrial_area_sqkm > 0)
        else None
    )

    # Total Area Percentages
    vop_total_area_pct = (
        (area_good_sqkm / total_polygon_area_sqkm * 100.0)
        if total_polygon_area_sqkm > 0
        else 0.0
    )
    gfp_total_area_pct = (
        (area_gap_sqkm / total_polygon_area_sqkm * 100.0)
        if total_polygon_area_sqkm > 0
        else 0.0
    )
    water_total_area_pct = (
        (area_water_sqkm / total_polygon_area_sqkm * 100.0)
        if total_polygon_area_sqkm > 0
        else 0.0
    )
    coastal_total_area_pct = (
        (area_coastal_mixed_sqkm / total_polygon_area_sqkm * 100.0)
        if total_polygon_area_sqkm > 0
        else 0.0
    )
    unknown_surface_total_area_pct = (
        (unknown_surface_area_sqkm / total_polygon_area_sqkm * 100.0)
        if total_polygon_area_sqkm > 0
        else 0.0
    )

    # 6. Dynamic Footprint Intersection vs Boundary Discretization
    raster_selected_area_sqkm = total_polygon_area_sqkm
    vector_polygon_area_sqkm = None
    genuine_footprint_gap_sqkm = None
    genuine_footprint_gap_pct = None
    footprint_status = "NOT_COMPUTED"

    # Construct mosaic footprint geometry (unary union of tiles if available)
    effective_fp_geom = None
    if raster_footprint_geom is not None:
        effective_fp_geom = raster_footprint_geom
    elif tile_bounds_list is not None and len(tile_bounds_list) > 0:
        from shapely.ops import unary_union as shapely_unary_union

        tile_boxes = [shapely_box(b[0], b[1], b[2], b[3]) for b in tile_bounds_list]
        effective_fp_geom = shapely_unary_union(tile_boxes)
    elif raster_bounds is not None:
        effective_fp_geom = shapely_box(
            raster_bounds[0], raster_bounds[1], raster_bounds[2], raster_bounds[3]
        )

    if vector_geom is not None:
        try:
            transformer = pyproj.Transformer.from_crs(
                "EPSG:4326", "EPSG:6933", always_xy=True
            ).transform
            geom_eq = shapely_transform(transformer, vector_geom)
            if not geom_eq.is_valid:
                geom_eq = geom_eq.buffer(0)
            vector_polygon_area_sqkm = float(geom_eq.area / 1e6)

            if effective_fp_geom is not None:
                fp_eq = shapely_transform(transformer, effective_fp_geom)
                if not fp_eq.is_valid:
                    fp_eq = fp_eq.buffer(0)
                outside_geom = geom_eq.difference(fp_eq)
                genuine_footprint_gap_sqkm = float(outside_geom.area / 1e6)
                if vector_polygon_area_sqkm > 0:
                    genuine_footprint_gap_pct = float(
                        genuine_footprint_gap_sqkm / vector_polygon_area_sqkm * 100.0
                    )
                footprint_status = "SUCCESS"
            else:
                footprint_status = "FOOTPRINT_GEOM_MISSING"
        except Exception as e:
            genuine_footprint_gap_sqkm = None
            genuine_footprint_gap_pct = None
            footprint_status = f"CALCULATION_ERROR: {str(e)}"
    elif vector_area_sqkm is not None:
        vector_polygon_area_sqkm = float(vector_area_sqkm)
        footprint_status = "VECTOR_GEOM_MISSING"
    else:
        footprint_status = "GEOMETRIES_NOT_PROVIDED"

    if vector_polygon_area_sqkm is not None and vector_polygon_area_sqkm > 0:
        boundary_diff_sqkm = float(raster_selected_area_sqkm - vector_polygon_area_sqkm)
        boundary_diff_pct = float(boundary_diff_sqkm / vector_polygon_area_sqkm * 100.0)
    else:
        boundary_diff_sqkm = None
        boundary_diff_pct = None

    # Coverage Tier Flag
    if vop_known_land_pct is not None:
        if vop_known_land_pct >= 85.0:
            coverage_tier = "TIER_1_HIGH_RELIABILITY"
        elif vop_known_land_pct >= 70.0:
            coverage_tier = "TIER_2_MODERATE_RELIABILITY"
        elif vop_known_land_pct >= 50.0:
            coverage_tier = "TIER_3_LOW_RELIABILITY"
        else:
            coverage_tier = "TIER_4_SEVERELY_DEGRADED"
    else:
        coverage_tier = "UNKNOWN_SURFACE_UNCLASSIFIED"

    # 7. Radiance Statistics:
    # A. General Radiance Statistics (over ALL Good Quality valid pixels in polygon)
    total_good_valid_mask = is_qa_good & is_rad_valid
    n_total_good_valid = int(np.sum(total_good_valid_mask))
    if n_total_good_valid > 0:
        rad_all_good = rad_sub[total_good_valid_mask]
        area_all_good = area_sub[total_good_valid_mask]
        mean_all_surfaces = float(np.mean(rad_all_good))
        median_all_surfaces = float(np.median(rad_all_good))
        area_weighted_all_surfaces = float(
            np.sum(rad_all_good * area_all_good) / np.sum(area_all_good)
        )
    else:
        mean_all_surfaces = median_all_surfaces = area_weighted_all_surfaces = None

    # B. Known Land Radiance Statistics (strictly on Known Land & QA=0 & valid radiance)
    if has_surface_mask:
        land_good_valid_mask = is_surf_land & is_qa_good & is_rad_valid
        n_land_good_valid = int(np.sum(land_good_valid_mask))
        if n_land_good_valid > 0:
            rad_land_good = rad_sub[land_good_valid_mask]
            area_land_good = area_sub[land_good_valid_mask]
            num_land_good = num_sub[land_good_valid_mask]

            mean_known_land = float(np.mean(rad_land_good))
            median_known_land = float(np.median(rad_land_good))
            area_weighted_known_land = float(
                np.sum(rad_land_good * area_land_good) / np.sum(area_land_good)
            )
            # Percentage of Illuminated Pixels (PIP):
            # Defined strictly as an unweighted pixel count proportion (percentage of pixels with radiance > tau):
            #   PIP_tau = (Count of pixels with radiance > tau) / (Total valid good-quality known land pixels) * 100%
            # Note: This is strictly an unweighted pixel count ratio, NOT an area-weighted metric.
            pip_1_0 = float(np.sum(rad_land_good > 1.0) / n_land_good_valid * 100.0)
            pip_0_5 = float(np.sum(rad_land_good > 0.5) / n_land_good_valid * 100.0)
            pip_1_5 = float(np.sum(rad_land_good > 1.5) / n_land_good_valid * 100.0)
            pip_2_0 = float(np.sum(rad_land_good > 2.0) / n_land_good_valid * 100.0)

            valid_num_mask = (
                np.isfinite(num_land_good)
                & (num_land_good >= 0)
                & (num_land_good < 65535)
            )
            if np.any(valid_num_mask):
                num_valid = num_land_good[valid_num_mask]
                mean_num_obs = float(np.mean(num_valid))
                median_num_obs = float(np.median(num_valid))
                min_num_obs = int(np.min(num_valid))
                max_num_obs = int(np.max(num_valid))
                q25_num_obs = float(np.percentile(num_valid, 25))
                q75_num_obs = float(np.percentile(num_valid, 75))
            else:
                mean_num_obs = median_num_obs = min_num_obs = max_num_obs = (
                    q25_num_obs
                ) = q75_num_obs = None
        else:
            mean_known_land = median_known_land = area_weighted_known_land = None
            pip_1_0 = pip_0_5 = pip_1_5 = pip_2_0 = None
            mean_num_obs = median_num_obs = min_num_obs = max_num_obs = q25_num_obs = (
                q75_num_obs
            ) = None
        mean_observed_radiance = mean_known_land
        median_observed_radiance = median_known_land
        area_weighted_mean_radiance = area_weighted_known_land
    else:
        mean_known_land = median_known_land = area_weighted_known_land = None
        pip_1_0 = pip_0_5 = pip_1_5 = pip_2_0 = None
        mean_num_obs = median_num_obs = min_num_obs = max_num_obs = q25_num_obs = (
            q75_num_obs
        ) = None
        mean_observed_radiance = mean_all_surfaces
        median_observed_radiance = median_all_surfaces
        area_weighted_mean_radiance = area_weighted_all_surfaces

    # Snow-Covered Layer Comparison
    snow_valid = (
        np.isfinite(snow_sub) & (snow_sub != np.float32(-999.9)) & (snow_sub >= 0.0)
    )
    snow_negative_nonfill_count = int(
        np.sum(
            np.isfinite(snow_sub) & (snow_sub != np.float32(-999.9)) & (snow_sub < 0.0)
        )
    )
    if np.any(snow_valid):
        mean_snow_covered = float(np.mean(snow_sub[snow_valid]))
        snow_pixel_count = int(np.sum(snow_valid))
    else:
        mean_snow_covered = None
        snow_pixel_count = 0

    return {
        "month": month,
        "adm1_pcode": pcode,
        "name_en": name_en,
        "name_ar": name_ar,
        "indicator_status": "PILOT_CANDIDATE",
        # Area and pixel breakdown
        "total_polygon_pixels": total_polygon_pixels,
        "total_polygon_area_sqkm": round(total_polygon_area_sqkm, 2),
        # Surface Classification Breakdown (Independent of QA)
        "has_surface_mask": has_surface_mask,
        "known_land_pixels": known_land_pixels,
        "known_land_area_sqkm": round(known_land_area_sqkm, 2)
        if known_land_area_sqkm is not None
        else None,
        "eligible_land_pixels": known_land_pixels,
        "eligible_land_area_sqkm": round(known_land_area_sqkm, 2)
        if known_land_area_sqkm is not None
        else None,
        "permanent_water_pixels_count": n_water,
        "permanent_water_area_sqkm": round(area_water_sqkm, 2),
        "coastal_mixed_pixels_count": n_coastal_mixed,
        "coastal_mixed_area_sqkm": round(area_coastal_mixed_sqkm, 2),
        "unknown_surface_count": unknown_surface_count,
        "unknown_surface_area_sqkm": round(unknown_surface_area_sqkm, 2),
        "unknown_surface_total_area_pct": round(unknown_surface_total_area_pct, 2),
        "broad_terrestrial_pixels": broad_terrestrial_pixels,
        "broad_terrestrial_area_sqkm": round(broad_terrestrial_area_sqkm, 2),
        # QA Breakdown (Independent of Surface and Radiance Fill)
        "good_pixels_count": n_good,
        "good_area_sqkm": round(area_good_sqkm, 2),
        "poor_pixels_count": n_poor,
        "poor_area_sqkm": round(area_poor_sqkm, 2),
        "gap_filled_pixels_count": n_gap_filled,
        "gap_filled_area_sqkm": round(area_gap_sqkm, 2),
        "qa_fill_pixels_count": qa_fill_pixels_count,
        "qa_fill_area_sqkm": round(qa_fill_area_sqkm, 2),
        "qa_unexpected_pixels_count": qa_unexpected_pixels_count,
        "qa_unexpected_area_sqkm": round(qa_unexpected_area_sqkm, 2),
        # Radiance Observation Validity Breakdown (Decoupled: Official Fill vs NaN vs Other Invalid vs Valid)
        "radiance_fill_val": float(radiance_fill_val),
        "radiance_official_fill_count": radiance_official_fill_count,
        "radiance_official_fill_area_sqkm": round(radiance_official_fill_area_sqkm, 2),
        "radiance_nan_count": radiance_nan_count,
        "radiance_nan_area_sqkm": round(radiance_nan_area_sqkm, 2),
        "radiance_neginf_count": radiance_neginf_count,
        "radiance_neginf_area_sqkm": round(radiance_neginf_area_sqkm, 2),
        "radiance_posinf_count": radiance_posinf_count,
        "radiance_posinf_area_sqkm": round(radiance_posinf_area_sqkm, 2),
        "radiance_other_negative_count": radiance_other_negative_count,
        "radiance_other_negative_area_sqkm": round(
            radiance_other_negative_area_sqkm, 2
        ),
        "radiance_other_invalid_count": radiance_other_invalid_count,
        "radiance_other_invalid_area_sqkm": round(radiance_other_invalid_area_sqkm, 2),
        "radiance_valid_pixels_count": radiance_valid_pixels_count,
        "radiance_valid_area_sqkm": round(radiance_valid_area_sqkm, 2),
        "radiance_fill_pixels_count": radiance_fill_pixels_count,
        "radiance_fill_area_sqkm": round(radiance_fill_area_sqkm, 2),
        "fill_land_pixels_count": n_fill_land,
        "fill_land_area_sqkm": round(area_fill_land_sqkm, 2),
        # Boundary Discretization vs Genuine Footprint Gaps
        "vector_polygon_area_sqkm": round(vector_polygon_area_sqkm, 2)
        if vector_polygon_area_sqkm is not None
        else None,
        "vector_area_sqkm": round(vector_polygon_area_sqkm, 2)
        if vector_polygon_area_sqkm is not None
        else None,
        "raster_selected_area_sqkm": round(raster_selected_area_sqkm, 2),
        "boundary_discretization_diff_sqkm": round(boundary_diff_sqkm, 2)
        if boundary_diff_sqkm is not None
        else None,
        "boundary_discretization_diff_pct": round(boundary_diff_pct, 2)
        if boundary_diff_pct is not None
        else None,
        "genuine_footprint_gap_sqkm": round(genuine_footprint_gap_sqkm, 2)
        if genuine_footprint_gap_sqkm is not None
        else None,
        "genuine_footprint_gap_pct": round(genuine_footprint_gap_pct, 2)
        if genuine_footprint_gap_pct is not None
        else None,
        "footprint_gap_sqkm": round(genuine_footprint_gap_sqkm, 2)
        if genuine_footprint_gap_sqkm is not None
        else None,
        "footprint_gap_pct": round(genuine_footprint_gap_pct, 2)
        if genuine_footprint_gap_pct is not None
        else None,
        "footprint_status": footprint_status,
        # Orthogonal Cross-Tabulation Matrix
        "cross_tabulation": cross_tabulation,
        # Coverage metrics (Primary on Known Land)
        "vop_known_land_pct": round(vop_known_land_pct, 2)
        if vop_known_land_pct is not None
        else None,
        "vop_land_area_pct": round(vop_known_land_pct, 2)
        if vop_known_land_pct is not None
        else None,
        "gfp_known_land_pct": round(gfp_known_land_pct, 2)
        if gfp_known_land_pct is not None
        else None,
        "gfp_land_area_pct": round(gfp_known_land_pct, 2)
        if gfp_known_land_pct is not None
        else None,
        "fill_known_land_pct": round(fill_known_land_pct, 2)
        if fill_known_land_pct is not None
        else None,
        "fill_land_area_pct": round(fill_known_land_pct, 2)
        if fill_known_land_pct is not None
        else None,
        "vop_broad_terrestrial_pct": round(vop_broad_terrestrial_pct, 2)
        if vop_broad_terrestrial_pct is not None
        else None,
        "vop_total_area_pct": round(vop_total_area_pct, 2),
        "gfp_total_area_pct": round(gfp_total_area_pct, 2),
        "water_total_area_pct": round(water_total_area_pct, 2),
        "coastal_total_area_pct": round(coastal_total_area_pct, 2),
        "coverage_tier": coverage_tier,
        # Observation count distribution (Known Land Good Pixels)
        "mean_num_observations_good_pixels": round(mean_num_obs, 2)
        if mean_num_obs is not None
        else None,
        "median_num_observations_good_pixels": round(median_num_obs, 2)
        if median_num_obs is not None
        else None,
        "min_num_observations_good_pixels": min_num_obs,
        "max_num_observations_good_pixels": max_num_obs,
        "q25_num_observations_good_pixels": round(q25_num_obs, 2)
        if q25_num_obs is not None
        else None,
        "q75_num_observations_good_pixels": round(q75_num_obs, 2)
        if q75_num_obs is not None
        else None,
        # Observed Radiance Statistics
        "mean_observed_radiance_known_land_nW_cm2_sr": round(mean_known_land, 4)
        if mean_known_land is not None
        else None,
        "mean_observed_radiance_all_surfaces_nW_cm2_sr": round(mean_all_surfaces, 4)
        if mean_all_surfaces is not None
        else None,
        "mean_observed_radiance_nW_cm2_sr": round(mean_observed_radiance, 4)
        if mean_observed_radiance is not None
        else None,
        "median_observed_radiance_nW_cm2_sr": round(median_observed_radiance, 4)
        if median_observed_radiance is not None
        else None,
        "area_weighted_mean_radiance_nW_cm2_sr": round(area_weighted_mean_radiance, 4)
        if area_weighted_mean_radiance is not None
        else None,
        # Percentage of Illuminated Pixels (PIP) - Strictly unweighted pixel count percentages
        "pip_1_0_pixel_count_pct": round(pip_1_0, 2) if pip_1_0 is not None else None,
        "pip_1_0_pct": round(pip_1_0, 2) if pip_1_0 is not None else None,
        "pip_0_5_pixel_count_pct": round(pip_0_5, 2) if pip_0_5 is not None else None,
        "pip_0_5_pct": round(pip_0_5, 2) if pip_0_5 is not None else None,
        "pip_1_5_pixel_count_pct": round(pip_1_5, 2) if pip_1_5 is not None else None,
        "pip_1_5_pct": round(pip_1_5, 2) if pip_1_5 is not None else None,
        "pip_2_0_pixel_count_pct": round(pip_2_0, 2) if pip_2_0 is not None else None,
        "pip_2_0_pct": round(pip_2_0, 2) if pip_2_0 is not None else None,
        # Snow comparison
        "mean_snow_covered_radiance_nW_cm2_sr": round(mean_snow_covered, 4)
        if mean_snow_covered is not None
        else None,
        "snow_pixels_count": snow_pixel_count,
        "snow_negative_nonfill_count": snow_negative_nonfill_count,
    }


def calculate_temporal_changes(df_indicators):
    """
    Computes Month-over-Month (MoM) changes.
    Returns NULL for percentage changes when reference value is zero, negative, or unavailable.
    YoY and Z-scores are left strictly as NULL for this single-year pilot.
    """
    df_sorted = df_indicators.sort_values(["adm1_pcode", "month"]).copy()

    df_sorted["delta_mom_mean_radiance"] = np.nan
    df_sorted["pct_mom_mean_radiance"] = np.nan
    df_sorted["delta_yoy_mean_radiance"] = np.nan
    df_sorted["pct_yoy_mean_radiance"] = np.nan
    df_sorted["climatological_zscore"] = np.nan

    for pcode, group in df_sorted.groupby("adm1_pcode"):
        indices = group.index.tolist()
        for i in range(1, len(indices)):
            curr_idx = indices[i]
            prev_idx = indices[i - 1]

            curr_val = df_sorted.loc[curr_idx, "mean_observed_radiance_nW_cm2_sr"]
            prev_val = df_sorted.loc[prev_idx, "mean_observed_radiance_nW_cm2_sr"]

            if pd.notna(curr_val) and pd.notna(prev_val):
                delta = curr_val - prev_val
                df_sorted.loc[curr_idx, "delta_mom_mean_radiance"] = round(delta, 4)
                if prev_val > 0.001:
                    pct = (delta / prev_val) * 100.0
                    df_sorted.loc[curr_idx, "pct_mom_mean_radiance"] = round(pct, 2)
                else:
                    df_sorted.loc[curr_idx, "pct_mom_mean_radiance"] = np.nan

    return df_sorted


def find_subdataset(subdatasets, target_name):
    for sds in subdatasets:
        if target_name in sds:
            return sds
    return None


def validate_and_align_boundary_layers(gdf_admin0, gdf_admin1, raster_crs):
    """Validate polygon inputs and align copies to the raster CRS before masking."""

    for label, frame in (("ADM0", gdf_admin0), ("ADM1", gdf_admin1)):
        if frame is None or frame.empty:
            raise ValueError(f"{label} boundary layer is empty.")
        if frame.crs is None:
            raise ValueError(f"{label} boundary layer has no CRS.")
        if frame.geometry.isna().any() or frame.geometry.is_empty.any():
            raise ValueError(
                f"{label} boundary layer contains null or empty geometries."
            )
        if not frame.geometry.is_valid.all():
            raise ValueError(f"{label} boundary layer contains invalid geometries.")

    target_crs = raster_crs
    if target_crs is None:
        raise ValueError("Raster CRS is missing; boundary alignment is unsafe.")

    aligned_admin0 = gdf_admin0.to_crs(target_crs)
    aligned_admin1 = gdf_admin1.to_crs(target_crs)
    return aligned_admin0, aligned_admin1


def validate_governorate_result_completeness(results, expected_codes):
    """Fail closed unless every expected governorate produced exactly one result."""
    expected = list(expected_codes)
    actual = [row.get("adm1_pcode") for row in results]
    if len(expected) != len(set(expected)):
        raise ValueError("Expected governorate codes contain duplicates.")
    if len(actual) != len(set(actual)):
        raise ValueError("Zonal processing produced duplicate governorate rows.")
    missing = sorted(set(expected) - set(actual))
    unexpected = sorted(set(actual) - set(expected))
    if missing or unexpected or len(actual) != len(expected):
        raise RuntimeError(
            "Governorate zonal result coverage failed: "
            f"missing={missing}, unexpected={unexpected}, "
            f"expected={len(expected)}, actual={len(actual)}"
        )
    return True


def process_monthly_pair(file_h21, file_h22, month, gdf_admin1, gdf_admin0):
    print(f"\nProcessing month {month}...")
    print(f"  h21v05: {os.path.basename(file_h21)}")
    print(f"  h22v05: {os.path.basename(file_h22)}")

    with rasterio.open(file_h21) as src21, rasterio.open(file_h22) as src22:
        sds21 = src21.subdatasets
        sds22 = src22.subdatasets

        target_layers = [
            ("AllAngle_Composite_Snow_Free", "radiance"),
            ("AllAngle_Composite_Snow_Free_Quality", "quality"),
            ("AllAngle_Composite_Snow_Covered", "snow_covered"),
            ("AllAngle_Composite_Snow_Free_Num", "obs_num"),
            ("Land_Water_Mask", "land_water_mask"),
        ]

        mosaiced_layers = {}
        tile_bounds_metadata = []
        for layer_name, key in target_layers:
            p21 = find_subdataset(sds21, layer_name)
            p22 = find_subdataset(sds22, layer_name)

            if not p21 or not p22:
                print(
                    f"  [INFO] Layer {layer_name} not found in both granules (optional or missing)."
                )
                continue

            with rasterio.open(p21) as s1, rasterio.open(p22) as s2:
                expected_crs = rasterio.crs.CRS.from_string("EPSG:4326")
                if s1.crs != expected_crs or s2.crs != expected_crs:
                    raise ValueError(
                        f"{layer_name} tile CRS must be EPSG:4326; "
                        f"h21={s1.crs}, h22={s2.crs}"
                    )
                if s1.crs != s2.crs:
                    raise ValueError(
                        f"{layer_name} tile CRS mismatch: h21={s1.crs}, h22={s2.crs}"
                    )
                arr1 = s1.read(1)
                arr2 = s2.read(1)
                # Lossless horizontal concatenate along 40E meridian (h21 on west [30-40E], h22 on east [40-50E])
                # Exact same 15 arc-sec grid spacing; zero resampling
                if not tile_bounds_metadata:
                    tile_bounds_metadata = [
                        (
                            s1.bounds.left,
                            s1.bounds.bottom,
                            s1.bounds.right,
                            s1.bounds.top,
                        ),
                        (
                            s2.bounds.left,
                            s2.bounds.bottom,
                            s2.bounds.right,
                            s2.bounds.top,
                        ),
                    ]
                mosaiced = np.hstack([arr1, arr2])
                mosaiced_layers[key] = mosaiced

    mosaic_transform = from_bounds(30.0, 30.0, 50.0, 40.0, 4800, 2400)
    mosaic_crs = "EPSG:4326"
    gdf_admin0, gdf_admin1 = validate_and_align_boundary_layers(
        gdf_admin0, gdf_admin1, mosaic_crs
    )

    # Preserve the official -999.9 FillValue; compute_zonal_indicators separates it
    # from NaN/Inf and other invalid values. Collection 2.0 scale/offset are 1/0.
    rad_scaled = prepare_float_product_layer(mosaiced_layers["radiance"])
    qa_raw = require_mosaiced_layer(mosaiced_layers, "quality")

    snow_raw = mosaiced_layers.get("snow_covered")
    snow_scaled = prepare_float_product_layer(snow_raw)
    num_obs = require_mosaiced_layer(mosaiced_layers, "obs_num")
    if qa_raw.shape != rad_scaled.shape:
        raise ValueError(
            f"QA layer shape {qa_raw.shape} does not match radiance shape {rad_scaled.shape}"
        )
    if num_obs.shape != rad_scaled.shape:
        raise ValueError(
            f"Num layer shape {num_obs.shape} does not match radiance shape {rad_scaled.shape}"
        )
    lwm_raw = mosaiced_layers.get("land_water_mask")

    out_tif = (
        f"data/processed/rasters/syr_ntl_vnp46a3_{month.replace('-', '')}_pilot.tif"
    )
    os.makedirs(os.path.dirname(out_tif), exist_ok=True)

    band_stack, optional_layer_availability = build_geotiff_band_stack(
        rad_scaled, qa_raw, snow_scaled, num_obs, lwm_raw
    )
    band_count = 5
    with rasterio.io.MemoryFile() as memfile:
        with memfile.open(
            driver="GTiff",
            height=2400,
            width=4800,
            count=band_count,
            dtype=rasterio.float32,
            crs=mosaic_crs,
            transform=mosaic_transform,
            nodata=np.nan,
        ) as dataset:
            dataset.write(band_stack)
            dataset.update_tags(**optional_layer_availability)

            shapes = [mapping(geom) for geom in gdf_admin0.geometry]
            if not shapes:
                raise ValueError("ADM0 boundary layer contains no polygon geometries.")
            clipped_img, clipped_transform = mask(
                dataset,
                shapes,
                crop=True,
                nodata=np.nan,
                all_touched=False,
            )

            out_meta = dataset.meta.copy()
            out_meta.update(
                {
                    "driver": "GTiff",
                    "height": clipped_img.shape[1],
                    "width": clipped_img.shape[2],
                    "transform": clipped_transform,
                    "compress": "deflate",
                }
            )
            with rasterio.open(out_tif, "w", **out_meta) as dest:
                dest.write(clipped_img)
                copy_geotiff_product_tags(dataset, dest)
                dest.set_band_description(
                    1, "AllAngle_Composite_Snow_Free_Radiance_nW_cm2_sr"
                )
                dest.set_band_description(
                    2, "Quality_Assessment_0Good_1Poor_2GapFilled_255Fill"
                )
                dest.set_band_description(
                    3,
                    (
                        "AllAngle_Composite_Snow_Covered_Radiance_nW_cm2_sr"
                        if optional_layer_availability["snow_covered_available"]
                        == "true"
                        else "Snow_Covered_Radiance_UNAVAILABLE"
                    ),
                )
                dest.set_band_description(
                    4, "AllAngle_Composite_Snow_Free_Num_Observations"
                )
                dest.set_band_description(
                    5,
                    (
                        "Land_Water_Mask_0LandDesert_1Land_2InlandWater_3SeaWater_5Coast"
                        if optional_layer_availability["land_water_mask_available"]
                        == "true"
                        else "Land_Water_Mask_UNAVAILABLE"
                    ),
                )

    gov_results = []
    with rasterio.open(out_tif) as clipped_ds:
        c_rad = clipped_ds.read(1)
        c_qa = clipped_ds.read(2)
        c_snow = clipped_ds.read(3)
        c_num = clipped_ds.read(4)
        layer_tags = clipped_ds.tags()
        c_lwm = (
            clipped_ds.read(5)
            if layer_tags.get("land_water_mask_available") == "true"
            else None
        )
        c_bounds = clipped_ds.bounds
        validate_north_up_geographic_grid(
            clipped_ds.transform, clipped_ds.width, clipped_ds.height, c_bounds
        )

        c_areas = compute_pixel_areas(
            c_bounds.bottom,
            c_bounds.top,
            clipped_ds.height,
            clipped_ds.width,
            c_bounds.left,
            c_bounds.right,
        )

        mosaic_bounds = (c_bounds.left, c_bounds.bottom, c_bounds.right, c_bounds.top)
        for idx, row in gdf_admin1.iterrows():
            pcode = row["adm1_pcode"]
            name_en = row["adm1_name"]
            name_ar = row["adm1_name1"]
            gov_geom = row.geometry

            gov_shapes = [mapping(row.geometry)]
            poly_mask = geometry_mask(
                gov_shapes,
                transform=clipped_ds.transform,
                invert=True,
                out_shape=(clipped_ds.height, clipped_ds.width),
            )
            if not np.any(poly_mask):
                raise RuntimeError(
                    f"Governorate {pcode} has no pixel centers in the clipped raster."
                )
            indicators = compute_zonal_indicators(
                c_rad,
                c_qa,
                c_snow,
                c_num,
                c_areas,
                poly_mask,
                pcode,
                name_en,
                name_ar,
                month,
                land_water_arr=c_lwm,
                vector_geom=gov_geom,
                raster_bounds=mosaic_bounds,
                tile_bounds_list=tile_bounds_metadata,
            )
            if indicators is None:
                raise RuntimeError(f"Governorate {pcode} returned no zonal indicators.")
            gov_results.append(indicators)

        validate_governorate_result_completeness(
            gov_results, gdf_admin1["adm1_pcode"].tolist()
        )

    return gov_results


def run_pilot():
    print("=== STARTING PHASE 2 PILOT EXECUTION (PRE-ACQUISITION VERIFICATION) ===")
    gpkg_path = "data/processed/boundaries/syria_adm.gpkg"
    if not os.path.exists(gpkg_path):
        raise FileNotFoundError(
            f"Boundary file not found at {gpkg_path}. Run validate_boundaries.py first."
        )

    gdf_adm1 = gpd.read_file(gpkg_path, layer="adm1_governorates")
    print(f"Validated boundaries loaded: {len(gdf_adm1)} governorates.")

    raw_dir = "data/raw/rasters"
    h5_files = glob.glob(os.path.join(raw_dir, "*.h5"))
    print(f"HDF5 granules downloaded on disk: {len(h5_files)}")

    if len(h5_files) == 0:
        print("\n[STATUS: NOT YET ACQUIRED]")
        print(
            "Raster granules have not been downloaded. Download is paused awaiting user authorization."
        )
        print(
            "Empirical statistics cannot be computed until authorized granules are acquired.\n"
        )
        return


if __name__ == "__main__":
    run_pilot()
