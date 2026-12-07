"""
Unit Test Suite: Indicator Semantics, Collection 2.0 Specifications & Area Classification
Project: Syrian Nighttime Lights Monitoring
"""

from shapely.geometry import box
import os
import unittest
import numpy as np
from process_pilot_pipeline import (
    compute_zonal_indicators,
    compute_pixel_areas,
    get_authoritative_tile_bounds,
    require_mosaiced_layer,
    prepare_float_product_layer,
)


class TestIndicatorsSemantics(unittest.TestCase):
    def test_required_science_layers_fail_closed(self):
        """Missing QA/Num layers must never be silently replaced by all-Good/all-zero arrays."""
        self.assertTrue(
            np.array_equal(
                require_mosaiced_layer({"quality": np.array([0, 1])}, "quality"),
                np.array([0, 1]),
            )
        )
        with self.assertRaisesRegex(
            ValueError, "Required VNP46A3 layer is missing: quality"
        ):
            require_mosaiced_layer({"radiance": np.array([1.0])}, "quality")
        with self.assertRaisesRegex(
            ValueError, "Required VNP46A3 layer is missing: obs_num"
        ):
            require_mosaiced_layer({"quality": np.array([0])}, "obs_num")

    def test_float_layer_preparation_preserves_official_fill_for_classification(self):
        """Preprocessing must not collapse the official FillValue into NaN."""
        raw = np.array([[0.0, -999.9, np.nan]], dtype=np.float64)
        prepared = prepare_float_product_layer(raw)
        self.assertEqual(prepared.dtype, np.float32)
        self.assertEqual(prepared[0, 1], np.float32(-999.9))
        self.assertTrue(np.isnan(prepared[0, 2]))
        self.assertIsNone(prepare_float_product_layer(None))

        result = compute_zonal_indicators(
            radiance_arr=prepared,
            quality_arr=np.zeros((1, 3), dtype=np.uint8),
            snow_covered_arr=None,
            obs_num_arr=np.ones((1, 3), dtype=np.uint16),
            area_arr=np.ones((1, 3), dtype=np.float64) * 1_000_000.0,
            poly_mask=np.ones((1, 3), dtype=bool),
            pcode="SY01",
            name_en="Damascus",
            name_ar="????",
            month="2025-05",
            land_water_arr=np.zeros((1, 3), dtype=np.uint8),
        )
        self.assertEqual(result["radiance_official_fill_count"], 1)
        self.assertEqual(result["radiance_nan_count"], 1)
        self.assertEqual(result["radiance_valid_pixels_count"], 1)

    def test_collection2_radiance_and_qa_semantics(self):
        """
        Tests official Collection 2.0 specifications:
        - Radiance: float32, FillValue -999.9, scale_factor 1.0, offset 0.0
        - _Num: uint16, FillValue 65535, valid range 0-65534
        - QA: 0 (Good), 1 (Poor), 2 (Gap-Filled), 255 (Fill); QA and Num are independent fields
        - Land_Water_Mask: 0/1 (land), 2/3 (water), 5 (coastal mixed), 255 (missing)
        """
        # 100 pixels total, each with 1 km^2 authalic area
        area_arr = np.full((10, 10), 1_000_000.0)

        # Radiance array in float32 directly in nW*cm^-2*sr^-1
        radiance_arr = np.full((10, 10), 4.5, dtype=np.float32)
        radiance_arr[9, :] = -999.9  # Collection 2.0 FillValue

        # Quality array:
        # Rows 0-4: QA=0 (Good); Num values 11..20
        # Rows 5-6: QA=1 (Poor); Num values are deliberately >3
        # Rows 7-8: QA=2 (Gap-Filled); Num is deliberately 0
        # Row 9:    QA=255 (Fill value)
        quality_arr = np.zeros((10, 10), dtype=np.uint8)
        quality_arr[5:7, :] = 1
        quality_arr[7:9, :] = 2
        quality_arr[9, :] = 255

        # Authoritative Land_Water_Mask for Row 9 (the 10 fill pixels):
        # Pixels 0-1: Class 2 (Inland Water) -> Permanent Water
        # Pixels 2-3: Class 3 (Sea Water)    -> Permanent Water
        # Pixels 4-5: Class 5 (Coastal)      -> Coastal Mixed (SEPARATE from permanent water!)
        # Pixels 6-7: Class 0 (Land & Desert)-> Fill / Uncalibrated Land
        # Pixel 8:    Class 1 (Land no Desert)-> Fill / Uncalibrated Land
        # Pixel 9:    Class 255 (Fill/Missing)-> Missing / Unknown
        land_water_arr = np.zeros((10, 10), dtype=np.uint8)
        land_water_arr[9, 0:2] = 2  # Inland Water
        land_water_arr[9, 2:4] = 3  # Sea Water
        land_water_arr[9, 4:6] = 5  # Coastal (Mixed)
        land_water_arr[9, 6:8] = 0  # Land & Desert
        land_water_arr[9, 8:9] = 1  # Land no Desert
        land_water_arr[9, 9:10] = 255  # Missing

        # Observations: uint16 in valid range 0-65534
        # Rows 0-4 have valid values 10..20
        obs_num_arr = np.full((10, 10), 65535, dtype=np.uint16)
        obs_num_arr[:5, :] = np.tile(np.arange(11, 21, dtype=np.uint16), (5, 1))
        obs_num_arr[5:7, :] = 9  # QA=1 with Num > 3 proves Num does not define QA
        obs_num_arr[7:9, :] = 0  # QA=2 with Num=0 is a separate observed combination

        poly_mask = np.ones((10, 10), dtype=bool)

        res = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=obs_num_arr,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY01",
            name_en="Damascus",
            name_ar="دمشق",
            month="2023-01",
            land_water_arr=land_water_arr,
        )

        # 1. Total area and pixel counts
        self.assertEqual(res["total_polygon_pixels"], 100)
        self.assertEqual(res["total_polygon_area_sqkm"], 100.0)

        # 2. Quality breakdown
        self.assertEqual(res["good_pixels_count"], 50)
        self.assertEqual(res["good_area_sqkm"], 50.0)
        self.assertEqual(res["poor_pixels_count"], 20)
        self.assertEqual(res["poor_area_sqkm"], 20.0)
        self.assertEqual(res["gap_filled_pixels_count"], 20)
        self.assertEqual(res["gap_filled_area_sqkm"], 20.0)
        # QA class remains authoritative even when Num values do not match old threshold assumptions.
        self.assertEqual(res["poor_pixels_count"], 20)  # QA=1 with Num=9
        self.assertEqual(res["gap_filled_pixels_count"], 20)  # QA=2 with Num=0

        # 3. Disaggregation of Fill values (Row 9)
        # Permanent water: pixels 0..3 (2 inland + 2 sea = 4 km^2)
        self.assertEqual(res["permanent_water_pixels_count"], 4)
        self.assertEqual(res["permanent_water_area_sqkm"], 4.0)

        # Coastal Mixed: pixels 4..5 (2 km^2) - KEPT STRICTLY SEPARATE!
        self.assertEqual(res["coastal_mixed_pixels_count"], 2)
        self.assertEqual(res["coastal_mixed_area_sqkm"], 2.0)
        self.assertEqual(res["coastal_total_area_pct"], 2.0)

        # Uncalibrated Land: pixels 6..8 (3 km^2)
        self.assertEqual(res["fill_land_pixels_count"], 3)
        self.assertEqual(res["fill_land_area_sqkm"], 3.0)

        # Unknown Surface: pixel 9 (1 km^2) - reported independently from missing observations
        self.assertEqual(res["unknown_surface_count"], 1)
        self.assertEqual(res["unknown_surface_area_sqkm"], 1.0)

        # Radiance Fill / Missing Observations: row 9 has 10 fill pixels (-999.9)
        self.assertEqual(res["radiance_fill_pixels_count"], 10)
        self.assertEqual(res["radiance_fill_area_sqkm"], 10.0)

        # 4. Strict Denominator Verification: Known Land vs Broader Terrestrial
        # Total Polygon Area = 50 (good) + 20 (poor) + 20 (gap) + 4 (water) + 2 (coastal) + 3 (uncalibrated land) + 1 (unknown) = 100 km^2
        # Known Land Area = 50 + 20 + 20 + 3 (uncalibrated land) = 93 km^2 (EXCLUDES unknown surface!)
        self.assertEqual(res["known_land_area_sqkm"], 93.0)
        self.assertEqual(res["known_land_pixels"], 93)
        self.assertEqual(res["eligible_land_area_sqkm"], 93.0)

        # Unknown Surface reported separately
        self.assertEqual(res["unknown_surface_count"], 1)
        self.assertEqual(res["unknown_surface_area_sqkm"], 1.0)
        self.assertEqual(res["unknown_surface_total_area_pct"], 1.0)

        # Broader terrestrial denominator (known land + unknown surface = 94 km^2)
        self.assertEqual(res["broad_terrestrial_area_sqkm"], 94.0)
        self.assertEqual(res["broad_terrestrial_pixels"], 94)

        # 5. Coverage percentages on Known Land (Primary Indicators)
        self.assertAlmostEqual(res["vop_known_land_pct"], 50.0 / 93.0 * 100.0, places=2)
        self.assertAlmostEqual(res["vop_land_area_pct"], 50.0 / 93.0 * 100.0, places=2)
        self.assertAlmostEqual(res["gfp_known_land_pct"], 20.0 / 93.0 * 100.0, places=2)
        self.assertAlmostEqual(res["fill_known_land_pct"], 3.0 / 93.0 * 100.0, places=2)
        self.assertAlmostEqual(res["water_total_area_pct"], 4.0, places=2)
        self.assertAlmostEqual(
            res["vop_broad_terrestrial_pct"], 50.0 / 94.0 * 100.0, places=2
        )

        # 6. Radiance verification (float32, scale 1.0, offset 0.0)
        self.assertAlmostEqual(res["mean_observed_radiance_nW_cm2_sr"], 4.5, places=3)
        self.assertAlmostEqual(res["median_observed_radiance_nW_cm2_sr"], 4.5, places=3)

        # 7. Observation count distribution (excluding FillValue 65535)
        self.assertEqual(res["mean_num_observations_good_pixels"], 15.5)
        self.assertEqual(res["median_num_observations_good_pixels"], 15.5)
        self.assertEqual(res["min_num_observations_good_pixels"], 11)
        self.assertEqual(res["max_num_observations_good_pixels"], 20)
        self.assertEqual(res["q25_num_observations_good_pixels"], 13.0)
        self.assertEqual(res["q75_num_observations_good_pixels"], 18.0)

    def test_snow_covered_valid_zero_is_retained(self):
        """A valid zero in Snow-Covered radiance is data, not Fill/NoData."""
        radiance = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32)
        snow = np.array([[0.0, 10.0], [-999.9, np.nan]], dtype=np.float32)
        quality = np.zeros((2, 2), dtype=np.uint8)
        area = np.full((2, 2), 1_000_000.0)
        result = compute_zonal_indicators(
            radiance_arr=radiance,
            quality_arr=quality,
            snow_covered_arr=snow,
            obs_num_arr=np.full((2, 2), 10, dtype=np.uint16),
            area_arr=area,
            poly_mask=np.ones((2, 2), dtype=bool),
            pcode="SY01",
            name_en="Damascus",
            name_ar="????",
            month="2025-01",
            land_water_arr=None,
        )
        self.assertEqual(result["snow_pixels_count"], 2)
        self.assertEqual(result["mean_snow_covered_radiance_nW_cm2_sr"], 5.0)

    def test_snow_covered_negative_nonfill_is_not_valid(self):
        """Negative non-Fill Snow-Covered values are flagged, not averaged as radiance."""
        radiance = np.array([[1.0, 2.0, 3.0]], dtype=np.float32)
        snow = np.array([[0.0, -1.0, -999.9]], dtype=np.float32)
        quality = np.zeros((1, 3), dtype=np.uint8)
        area = np.full((1, 3), 1_000_000.0)
        result = compute_zonal_indicators(
            radiance_arr=radiance,
            quality_arr=quality,
            snow_covered_arr=snow,
            obs_num_arr=np.full((1, 3), 10, dtype=np.uint16),
            area_arr=area,
            poly_mask=np.ones((1, 3), dtype=bool),
            pcode="SY01",
            name_en="Damascus",
            name_ar="دمشق",
            month="2025-01",
            land_water_arr=None,
        )
        self.assertEqual(result["snow_pixels_count"], 1)
        self.assertEqual(result["mean_snow_covered_radiance_nW_cm2_sr"], 0.0)
        self.assertEqual(result["snow_negative_nonfill_count"], 1)

    def test_zonal_indicators_fallback_without_mask(self):
        """
        Requirement 1: When Land_Water_Mask is absent, do NOT assume valid radiance is land.
        Classify 100% of the surface as Unknown Surface.
        Known land metrics must be None (unavailable).
        General polygon-wide radiance statistics remain available and separate.
        """
        area_arr = np.full((10, 10), 1_000_000.0)
        radiance_arr = np.full((10, 10), 5.0, dtype=np.float32)
        quality_arr = np.zeros((10, 10), dtype=np.uint8)
        quality_arr[9, :] = 255  # 10 QA fill pixels
        obs_num_arr = np.ones((10, 10), dtype=np.uint16) * 10
        poly_mask = np.ones((10, 10), dtype=bool)

        res = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=obs_num_arr,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY02",
            name_en="Aleppo",
            name_ar="حلب",
            month="2023-01",
            land_water_arr=None,
        )
        # 1. Surface classification: 100% Unknown Surface
        self.assertFalse(res["has_surface_mask"])
        self.assertEqual(res["unknown_surface_count"], 100)
        self.assertEqual(res["unknown_surface_area_sqkm"], 100.0)
        self.assertEqual(res["unknown_surface_total_area_pct"], 100.0)
        self.assertEqual(res["permanent_water_pixels_count"], 0)
        self.assertEqual(res["coastal_mixed_pixels_count"], 0)

        # 2. Known land metrics must be None (unavailable)
        self.assertIsNone(res["known_land_pixels"])
        self.assertIsNone(res["known_land_area_sqkm"])
        self.assertIsNone(res["vop_known_land_pct"])
        self.assertIsNone(res["gfp_known_land_pct"])
        self.assertIsNone(res["mean_observed_radiance_known_land_nW_cm2_sr"])
        self.assertEqual(res["coverage_tier"], "UNKNOWN_SURFACE_UNCLASSIFIED")

        # 3. General polygon-wide radiance statistics remain available and separate
        self.assertAlmostEqual(
            res["mean_observed_radiance_all_surfaces_nW_cm2_sr"], 5.0, places=3
        )
        self.assertAlmostEqual(res["mean_observed_radiance_nW_cm2_sr"], 5.0, places=3)

        # 4. QA breakdown is preserved
        self.assertEqual(res["good_pixels_count"], 90)
        self.assertEqual(res["qa_fill_pixels_count"], 10)

    def test_pixel_area_calculation_representative_latitudes(self):
        """
        Tests pixel area calculations at representative Syrian latitudes:
        - 37°N: ~0.171 - 0.172 km² (northern Syrian border)
        - 32.5°N: ~0.181 - 0.184 km² (southern Syrian border)
        Formula: A(phi) = R^2 * d_lambda * (sin(phi_north) - sin(phi_south))
        Using WGS84 authalic sphere radius R = 6371008.8 m and 15 arc-second resolution.
        """
        # Syria latitude span: 32.0 to 38.0 degrees (covering Syrian domain)
        # 15 arc-seconds = 1/240 degree per pixel -> 6 degrees = 1440 rows
        lat_min = 32.0
        lat_max = 38.0
        num_rows = 1440
        num_cols = 10
        lon_min = 35.0
        lon_max = 35.0 + (10 * 15.0 / 3600.0)

        areas = compute_pixel_areas(
            lat_min, lat_max, num_rows, num_cols, lon_min, lon_max
        )
        self.assertEqual(areas.shape, (1440, 10))

        # Row corresponding to latitude 37.0°N
        # lat(row) = lat_max - (row + 0.5) * (1/240)
        # row = (lat_max - 37.0) * 240 = (38.0 - 37.0) * 240 = 240
        row_37 = 240
        area_37_km2 = areas[row_37, 0] / 1e6
        self.assertGreaterEqual(area_37_km2, 0.171)
        self.assertLessEqual(area_37_km2, 0.172)

        # Row corresponding to latitude 32.5°N
        # row = (38.0 - 32.5) * 240 = 5.5 * 240 = 1320
        row_32_5 = 1320
        area_32_5_km2 = areas[row_32_5, 0] / 1e6
        self.assertGreaterEqual(area_32_5_km2, 0.181)
        self.assertLessEqual(area_32_5_km2, 0.184)

    def test_water_and_coastal_pixels_across_all_qa_classes(self):
        """
        Tests complete decoupling of Land_Water_Mask and QA classes:
        - Water pixels with QA=0, QA=1, QA=2, and QA=255 are ALL classified as permanent water
        - Water pixels with QA=0 MUST be excluded from eligible land and from observed radiance
        - Coastal (Class 5) pixels across all QA values are kept strictly separate as transitional
        - Cross-tabulation table accurately captures all (surface, QA) combinations
        """
        # 4x4 grid (16 pixels total, each 1 km^2)
        area_arr = np.full((4, 4), 1_000_000.0)

        # Surface types by row:
        # Row 0: Land (Class 0)
        # Row 1: Inland Water (Class 2)
        # Row 2: Sea Water (Class 3)
        # Row 3: Coastal Mixed (Class 5)
        land_water_arr = np.zeros((4, 4), dtype=np.uint8)
        land_water_arr[0, :] = 0  # Land
        land_water_arr[1, :] = 2  # Inland Water
        land_water_arr[2, :] = 3  # Sea Water
        land_water_arr[3, :] = 5  # Coastal Mixed

        # QA classes by column:
        # Col 0: QA=0 (Good quality)
        # Col 1: QA=1 (Poor quality)
        # Col 2: QA=2 (Gap-filled)
        # Col 3: QA=255 (Fill value)
        quality_arr = np.zeros((4, 4), dtype=np.uint8)
        quality_arr[:, 0] = 0
        quality_arr[:, 1] = 1
        quality_arr[:, 2] = 2
        quality_arr[:, 3] = 255

        # Radiance:
        # Valid pixels have radiance:
        # Row 0 (Land): 10.0 nW/cm^2/sr
        # Row 1 (Inland Water): 100.0 nW/cm^2/sr (e.g. intense flare or boat on lake)
        # Row 2 (Sea Water): 200.0 nW/cm^2/sr (e.g. offshore platform)
        # Row 3 (Coastal): 50.0 nW/cm^2/sr
        # Col 3 (Fill): -999.9 FillValue
        radiance_arr = np.array(
            [
                [10.0, 10.0, 10.0, -999.9],
                [100.0, 100.0, 100.0, -999.9],
                [200.0, 200.0, 200.0, -999.9],
                [50.0, 50.0, 50.0, -999.9],
            ],
            dtype=np.float32,
        )

        obs_num_arr = np.full((4, 4), 10, dtype=np.uint16)
        poly_mask = np.ones((4, 4), dtype=bool)

        res = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=obs_num_arr,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY05",
            name_en="Lattakia",
            name_ar="اللاذقية",
            month="2023-01",
            land_water_arr=land_water_arr,
            vector_area_sqkm=15.8,
        )

        # 1. Total Polygon
        self.assertEqual(res["total_polygon_pixels"], 16)
        self.assertEqual(res["total_polygon_area_sqkm"], 16.0)

        # 2. Permanent Water Accounting:
        # Row 1 (Inland Water: 4 pixels) + Row 2 (Sea Water: 4 pixels) = 8 pixels
        # Even though Col 0 has QA=0 (good), Col 1 has QA=1 (poor), Col 2 has QA=2 (gap-filled)!
        self.assertEqual(res["permanent_water_pixels_count"], 8)
        self.assertEqual(res["permanent_water_area_sqkm"], 8.0)
        self.assertEqual(res["water_total_area_pct"], 50.0)

        # 3. Coastal Mixed Accounting:
        # Row 3 (Coastal: 4 pixels) - strictly separate from water!
        self.assertEqual(res["coastal_mixed_pixels_count"], 4)
        self.assertEqual(res["coastal_mixed_area_sqkm"], 4.0)
        self.assertEqual(res["coastal_total_area_pct"], 25.0)

        # 4. Eligible Land Denominator:
        # Only Row 0 (Land: 4 pixels) is eligible land!
        self.assertEqual(res["eligible_land_pixels"], 4)
        self.assertEqual(res["eligible_land_area_sqkm"], 4.0)

        # 5. Observed Radiance Contamination Prevention:
        # Crucial test: mean_observed_radiance MUST ONLY include Row 0 Col 0 (Land QA=0)!
        # Must NOT include Row 1 Col 0 (Inland Water QA=0, rad=100) or Row 2 Col 0 (Sea Water QA=0, rad=200)!
        self.assertEqual(res["mean_observed_radiance_nW_cm2_sr"], 10.0)

        # 6. Orthogonal Cross-Tabulation Verification
        xtab = res["cross_tabulation"]
        self.assertEqual(xtab["land"]["good_count"], 1)
        self.assertEqual(xtab["land"]["poor_count"], 1)
        self.assertEqual(xtab["land"]["gap_filled_count"], 1)
        self.assertEqual(xtab["land"]["fill_count"], 1)

        self.assertEqual(xtab["permanent_water"]["good_count"], 2)  # 1 inland + 1 sea
        self.assertEqual(xtab["permanent_water"]["poor_count"], 2)
        self.assertEqual(xtab["permanent_water"]["gap_filled_count"], 2)
        self.assertEqual(xtab["permanent_water"]["fill_count"], 2)

        self.assertEqual(xtab["coastal_mixed"]["good_count"], 1)
        self.assertEqual(xtab["coastal_mixed"]["poor_count"], 1)
        self.assertEqual(xtab["coastal_mixed"]["gap_filled_count"], 1)
        self.assertEqual(xtab["coastal_mixed"]["fill_count"], 1)

    def test_boundary_discretization_vs_footprint_gap(self):
        """
        Tests explicit separation between:
        - Vector polygon area (e.g. 100.5 km²)
        - Selected raster area (e.g. 100.0 km²)
        - Boundary discretization difference (delta A = -0.5 km², -0.5%)
        - Genuine footprint gap (dynamically computed as 0.00 km² when inside footprint)
        """
        area_arr = np.full((10, 10), 1_000_000.0)
        radiance_arr = np.full((10, 10), 3.0, dtype=np.float32)
        quality_arr = np.zeros((10, 10), dtype=np.uint8)
        poly_mask = np.ones((10, 10), dtype=bool)

        # Polygon fully inside raster bounds [30.0, 30.0, 50.0, 40.0]
        gov_poly = box(35.0, 33.0, 36.0, 34.0)
        raster_bounds = (30.0, 30.0, 50.0, 40.0)

        res = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=None,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY02",
            name_en="Aleppo",
            name_ar="حلب",
            month="2023-01",
            land_water_arr=None,
            vector_geom=gov_poly,
            raster_bounds=raster_bounds,
        )

        self.assertEqual(res["raster_selected_area_sqkm"], 100.0)
        self.assertIsNotNone(res["vector_polygon_area_sqkm"])
        self.assertIsNotNone(res["boundary_discretization_diff_sqkm"])
        # Dynamic calculation confirms 0.00 gap because gov_poly is entirely enclosed within raster_bounds
        self.assertEqual(res["genuine_footprint_gap_sqkm"], 0.0)
        self.assertEqual(res["genuine_footprint_gap_pct"], 0.0)
        self.assertEqual(res["footprint_status"], "SUCCESS")

    def test_unknown_surface_with_valid_qa_values(self):
        """
        Tests that Unknown Surface (Class 255) pixels with valid QA (QA=0):
        - Are excluded from primary known land area and primary observed radiance
        - Are accurately captured in orthogonal cross-tabulation under unknown_surface
        - Are reported in broad_terrestrial_area_sqkm but NOT known_land_area_sqkm
        """
        area_arr = np.full((2, 2), 1_000_000.0)
        # Pixel (0,0): Land (Class 0), QA=0, Rad=5.0
        # Pixel (0,1): Land (Class 1), QA=0, Rad=10.0
        # Pixel (1,0): Unknown Surface (Class 255), QA=0, Rad=500.0 (e.g. unverified retrieval)
        # Pixel (1,1): Inland Water (Class 2), QA=0, Rad=100.0
        land_water_arr = np.array([[0, 1], [255, 2]], dtype=np.uint8)
        quality_arr = np.zeros((2, 2), dtype=np.uint8)
        radiance_arr = np.array([[5.0, 10.0], [500.0, 100.0]], dtype=np.float32)
        poly_mask = np.ones((2, 2), dtype=bool)

        res = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=None,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY04",
            name_en="Homs",
            name_ar="حمص",
            month="2023-01",
            land_water_arr=land_water_arr,
        )

        # Known land must ONLY be pixels (0,0) and (0,1) -> 2 pixels, 2 km^2
        self.assertEqual(res["known_land_pixels"], 2)
        self.assertEqual(res["known_land_area_sqkm"], 2.0)

        # Primary observed radiance MUST strictly average Land pixels (5.0 and 10.0 -> 7.5)!
        # Must NOT include unknown surface (500.0) or water (100.0)!
        self.assertEqual(res["mean_observed_radiance_nW_cm2_sr"], 7.5)

        # Unknown surface reported separately
        self.assertEqual(res["unknown_surface_count"], 1)
        self.assertEqual(res["unknown_surface_area_sqkm"], 1.0)
        self.assertEqual(res["cross_tabulation"]["unknown_surface"]["good_count"], 1)

        # Permanent water reported separately
        self.assertEqual(res["permanent_water_pixels_count"], 1)
        self.assertEqual(res["cross_tabulation"]["permanent_water"]["good_count"], 1)

        # Broad terrestrial: 2 (known land) + 1 (unknown surface) = 3 km^2
        self.assertEqual(res["broad_terrestrial_pixels"], 3)
        self.assertEqual(res["broad_terrestrial_area_sqkm"], 3.0)

    def test_polygon_partially_outside_raster_footprint(self):
        """
        Tests dynamic intersection when a governorate polygon extends beyond raster mosaic footprint:
        - Vector polygon: [28.0, 32.0, 35.0, 35.0]
        - Raster bounds: [30.0, 30.0, 50.0, 40.0]
        - The portion between lon 28.0 and 30.0 is genuinely outside the footprint!
        - Verifies that genuine_footprint_gap_sqkm is non-zero, genuine_footprint_gap_pct > 0,
          and boundary discretization difference is separated from footprint gap.
        """
        # Create vector polygon extending outside lon 30.0
        gov_poly = box(28.0, 32.0, 35.0, 35.0)
        raster_bounds = (30.0, 30.0, 50.0, 40.0)

        area_arr = np.full((10, 10), 1_000_000.0)
        radiance_arr = np.full((10, 10), 4.0, dtype=np.float32)
        quality_arr = np.zeros((10, 10), dtype=np.uint8)
        poly_mask = np.ones((10, 10), dtype=bool)

        res = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=None,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY09",
            name_en="Hasakeh",
            name_ar="الحسكة",
            month="2023-01",
            land_water_arr=None,
            vector_geom=gov_poly,
            raster_bounds=raster_bounds,
        )

        # Genuine footprint gap must be calculated dynamically and non-zero
        self.assertGreater(res["genuine_footprint_gap_sqkm"], 50_000.0)
        self.assertGreater(res["genuine_footprint_gap_pct"], 20.0)

        # Raster selected area is discrete raster sum (100 km^2 in test)
        self.assertEqual(res["raster_selected_area_sqkm"], 100.0)

        # Boundary discretization difference is distinct from genuine footprint gap
        self.assertIsNotNone(res["boundary_discretization_diff_sqkm"])
        self.assertNotEqual(
            res["boundary_discretization_diff_sqkm"], res["genuine_footprint_gap_sqkm"]
        )

    def test_qa_fill_vs_radiance_fill_separation(self):
        """
        Requirement 2: Strict separation between QA Fill (QA=255) and Radiance Fill/Invalid (rad <= -900).
        Verifies:
        - Pixel 0: QA=255, Radiance=5.0 (valid radiance, QA fill)
        - Pixel 1: QA=0, Radiance=-999.9 (good QA, radiance fill / invalid)
        - Pixel 2: QA=0, Radiance=12.0 (good QA, valid radiance)
        - Pixel 3: QA=255, Radiance=-999.9 (QA fill and radiance fill)
        """
        area_arr = np.full((1, 4), 1_000_000.0)
        quality_arr = np.array([[255, 0, 0, 255]], dtype=np.uint8)
        radiance_arr = np.array([[5.0, -999.9, 12.0, -999.9]], dtype=np.float32)
        poly_mask = np.ones((1, 4), dtype=bool)

        res = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=None,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY01",
            name_en="Damascus",
            name_ar="دمشق",
            month="2023-01",
            land_water_arr=None,
        )

        # QA counts: Pixels 1 and 2 have QA=0 (2 pixels). Pixels 0 and 3 have QA=255 (2 pixels).
        self.assertEqual(res["good_pixels_count"], 2)
        self.assertEqual(res["qa_fill_pixels_count"], 2)

        # Radiance counts: Pixels 0 and 2 are valid (2 pixels). Pixels 1 and 3 are fill/invalid (2 pixels).
        self.assertEqual(res["radiance_valid_pixels_count"], 2)
        self.assertEqual(res["radiance_fill_pixels_count"], 2)

        # Crucial: Mean observed radiance over all good valid pixels must ONLY include Pixel 2 (12.0 nW/cm^2/sr)!
        self.assertEqual(res["mean_observed_radiance_all_surfaces_nW_cm2_sr"], 12.0)

    def test_unexpected_qa_values_tracking(self):
        """
        Requirement 2: Unexpected QA values (e.g. QA outside 0, 1, 2, 255) must be captured
        in qa_unexpected_pixels_count and cross-tabulation without disappearing.
        """
        area_arr = np.full((1, 3), 1_000_000.0)
        # Pixel 0: QA=0 (Good)
        # Pixel 1: QA=99 (Unexpected QA)
        # Pixel 2: QA=4 (Unexpected QA)
        quality_arr = np.array([[0, 99, 4]], dtype=np.uint8)
        radiance_arr = np.array([[5.0, 6.0, 7.0]], dtype=np.float32)
        poly_mask = np.ones((1, 3), dtype=bool)
        land_water_arr = np.zeros((1, 3), dtype=np.uint8)  # All Land (Class 0)

        res = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=None,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY03",
            name_en="Rural Damascus",
            name_ar="ريف دمشق",
            month="2023-01",
            land_water_arr=land_water_arr,
        )

        self.assertEqual(res["good_pixels_count"], 1)
        self.assertEqual(res["qa_unexpected_pixels_count"], 2)
        self.assertEqual(res["qa_unexpected_area_sqkm"], 2.0)
        self.assertEqual(res["cross_tabulation"]["land"]["unexpected_count"], 2)

    def test_footprint_calculation_failure_returns_none(self):
        """
        Requirement 3: When footprint geometry calculation fails or geometries are missing:
        - Return None for genuine_footprint_gap_sqkm and genuine_footprint_gap_pct
        - Never record a default 0.0!
        - Record an informative footprint_status string
        """
        area_arr = np.full((2, 2), 1_000_000.0)
        quality_arr = np.zeros((2, 2), dtype=np.uint8)
        radiance_arr = np.full((2, 2), 5.0, dtype=np.float32)
        poly_mask = np.ones((2, 2), dtype=bool)

        # Case A: Geometries not provided
        res_no_geom = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=None,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY04",
            name_en="Homs",
            name_ar="حمص",
            month="2023-01",
            vector_geom=None,
            raster_bounds=None,
        )
        self.assertIsNone(res_no_geom["genuine_footprint_gap_sqkm"])
        self.assertIsNone(res_no_geom["genuine_footprint_gap_pct"])
        self.assertEqual(res_no_geom["footprint_status"], "GEOMETRIES_NOT_PROVIDED")

        # Case B: Calculation error (e.g. invalid object passed as geometry)
        res_err = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=None,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY04",
            name_en="Homs",
            name_ar="حمص",
            month="2023-01",
            vector_geom="INVALID_GEOMETRY_STRING",
            raster_bounds=(30.0, 30.0, 40.0, 40.0),
        )
        self.assertIsNone(res_err["genuine_footprint_gap_sqkm"])
        self.assertIsNone(res_err["genuine_footprint_gap_pct"])
        self.assertTrue(res_err["footprint_status"].startswith("CALCULATION_ERROR"))

    def test_mosaic_internal_tile_gap_detection(self):
        """
        Requirement 4: Tests that mosaic representation with disjoint tiles (gap between tiles)
        is properly detected via unary_union of tile_bounds_list, and not masked by an outer bounding box.
        - Tile 1: [30.0, 30.0, 40.0, 40.0]
        - Tile 2: [50.0, 30.0, 60.0, 40.0] (Tile [40.0, 30.0, 50.0, 40.0] is MISSING!)
        - Governorate polygon covers [35.0, 32.0, 45.0, 38.0]
        - The portion between 40.0 and 45.0 falls directly into the internal gap!
        """
        tile_bounds_list = [
            (30.0, 30.0, 40.0, 40.0),  # Tile h21v05
            (50.0, 30.0, 60.0, 40.0),  # Tile h23v05 (h22v05 is missing!)
        ]
        gov_poly = box(35.0, 32.0, 45.0, 38.0)  # Half in Tile 1, half in gap

        area_arr = np.full((10, 10), 1_000_000.0)
        quality_arr = np.zeros((10, 10), dtype=np.uint8)
        radiance_arr = np.full((10, 10), 3.0, dtype=np.float32)
        poly_mask = np.ones((10, 10), dtype=bool)

        res = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=None,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY05",
            name_en="Lattakia",
            name_ar="اللاذقية",
            month="2023-01",
            vector_geom=gov_poly,
            tile_bounds_list=tile_bounds_list,
        )

        self.assertEqual(res["footprint_status"], "SUCCESS")
        self.assertIsNotNone(res["genuine_footprint_gap_sqkm"])
        # Exactly ~50% of the polygon lies in the gap between lon 40 and 45!
        self.assertAlmostEqual(res["genuine_footprint_gap_pct"], 50.0, delta=1.0)

    def test_radiance_fill_nan_and_other_invalid_separation(self):
        """
        Requirement 1: Strict separation between:
        - Official FillValue (extracted from metadata, default -999.9)
        - NaN values
        - Other negative/invalid anomalies (e.g. uncalibrated negative radiance != FillValue)
        - Valid radiance (>= 0.0)
        """
        area_arr = np.full((10, 10), 1_000_000.0)
        radiance_arr = np.full((10, 10), 5.0, dtype=np.float32)
        # Assign distinct radiance categories:
        radiance_arr[0, :5] = -999.9  # 5 Official Fill pixels (exact float32)
        radiance_arr[0, 5:] = np.nan  # 5 NaN pixels
        radiance_arr[1, 0] = -np.inf  # 1 -inf pixel
        radiance_arr[1, 1] = np.inf  # 1 +inf pixel
        radiance_arr[1, 2] = -999.89  # 1 Near fill (must NOT match official fill!)
        radiance_arr[1, 3] = -999.91  # 1 Near fill (must NOT match official fill!)
        radiance_arr[1, 4:7] = -15.5  # 3 Other negative invalid pixels
        # Remaining 83 pixels have valid radiance 5.0

        quality_arr = np.zeros((10, 10), dtype=np.uint8)  # QA = 0
        land_water_arr = np.zeros((10, 10), dtype=np.uint8)  # Class 0 (Land)
        poly_mask = np.ones((10, 10), dtype=bool)

        res = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=None,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY01",
            name_en="Damascus",
            name_ar="دمشق",
            month="2023-01",
            land_water_arr=land_water_arr,
            radiance_fill_val=-999.9,
        )

        # 1. Official Fill separation: strictly 5 pixels (exact match only!)
        self.assertEqual(res["radiance_official_fill_count"], 5)
        self.assertEqual(res["radiance_official_fill_area_sqkm"], 5.0)

        # 2. NaN separation: strictly 5 pixels
        self.assertEqual(res["radiance_nan_count"], 5)
        self.assertEqual(res["radiance_nan_area_sqkm"], 5.0)

        # 3. Negative & Positive Infinity
        self.assertEqual(res["radiance_neginf_count"], 1)
        self.assertEqual(res["radiance_posinf_count"], 1)

        # 4. Other negative values: 2 near-fill (-999.89, -999.91) + 3 other (-15.5) = 5 pixels
        self.assertEqual(res["radiance_other_negative_count"], 5)
        self.assertEqual(res["radiance_other_negative_area_sqkm"], 5.0)

        # 5. Combined other invalid (neginf + posinf + other negative = 1 + 1 + 5 = 7)
        self.assertEqual(res["radiance_other_invalid_count"], 7)

        # 6. Total invalid / fill pixels count (5 + 5 + 7 = 17)
        self.assertEqual(res["radiance_fill_pixels_count"], 17)
        self.assertEqual(res["radiance_fill_area_sqkm"], 17.0)

        # 7. Valid radiance pixels: remaining 83 pixels
        self.assertEqual(res["radiance_valid_pixels_count"], 83)
        self.assertEqual(res["radiance_valid_area_sqkm"], 83.0)

        # 8. Complete Exhaustiveness & Zero unclassified
        total_partition = (
            res["radiance_official_fill_count"]
            + res["radiance_nan_count"]
            + res["radiance_neginf_count"]
            + res["radiance_posinf_count"]
            + res["radiance_other_negative_count"]
            + res["radiance_valid_pixels_count"]
        )
        self.assertEqual(total_partition, 100)

    def test_pip_unweighted_pixel_count_semantics(self):
        """
        Requirement 2: Percentage of Illuminated Pixels (PIP) is strictly
        an unweighted pixel count proportion (N_illuminated / N_valid_good * 100%),
        NOT an area-weighted metric.
        We verify this with varying pixel areas where an area-weighted metric
        would diverge from the unweighted pixel count ratio.
        """
        area_arr = np.ones((2, 5), dtype=np.float64) * 1_000_000.0
        area_arr[0, :] = 2_000_000.0  # Row 0 pixels are twice as large in area

        # 10 pixels total:
        # 3 pixels in row 0 have radiance 2.5 (> 1.0)
        # 2 pixels in row 0 have radiance 0.2 (<= 1.0)
        # 1 pixel in row 1 has radiance 2.5 (> 1.0)
        # 4 pixels in row 1 have radiance 0.2 (<= 1.0)
        # Total illuminated pixels (> 1.0) = 3 + 1 = 4 out of 10 pixels -> exactly 40.0%
        # Area-weighted illuminated = (3 * 2 + 1 * 1) / (5 * 2 + 5 * 1) = 7 / 15 = 46.67%
        radiance_arr = np.full((2, 5), 0.2, dtype=np.float32)
        radiance_arr[0, :3] = 2.5
        radiance_arr[1, :1] = 2.5

        quality_arr = np.zeros((2, 5), dtype=np.uint8)  # QA = 0 (Good)
        land_water_arr = np.zeros((2, 5), dtype=np.uint8)  # Class 0 (Land)
        poly_mask = np.ones((2, 5), dtype=bool)

        res = compute_zonal_indicators(
            radiance_arr=radiance_arr,
            quality_arr=quality_arr,
            snow_covered_arr=None,
            obs_num_arr=None,
            area_arr=area_arr,
            poly_mask=poly_mask,
            pcode="SY02",
            name_en="Aleppo",
            name_ar="حلب",
            month="2023-01",
            land_water_arr=land_water_arr,
        )

        # Unweighted pixel count: 4 / 10 = 40.0%
        self.assertEqual(res["pip_1_0_pixel_count_pct"], 40.0)
        self.assertEqual(res["pip_1_0_pct"], 40.0)
        # Verify it did NOT compute area-weighted (46.67%)
        self.assertNotEqual(
            res["pip_1_0_pixel_count_pct"], round(7.0 / 15.0 * 100.0, 2)
        )

    def test_authoritative_metadata_tile_bounds_and_crs(self):
        """
        Requirement 4: Authoritative tile bounds must be derived from metadata/CMR catalog in EPSG:4326.
        Verify:
        - Tile h21v05: (30.0, 30.0, 40.0, 40.0) in EPSG:4326
        - Tile h22v05: (40.0, 30.0, 50.0, 40.0) in EPSG:4326
        - Unary union forms a seamless contiguous bounding box [30, 30, 50, 40] in EPSG:4326
        """
        from shapely.ops import unary_union
        from shapely.geometry import box

        b21 = get_authoritative_tile_bounds("h21v05")
        b22 = get_authoritative_tile_bounds("h22v05")

        self.assertEqual(b21, (30.0, 30.0, 40.0, 40.0))
        self.assertEqual(b22, (40.0, 30.0, 50.0, 40.0))

        # Check CMR metadata extraction
        sample_cmr_meta = {
            "spatial_extent": {
                "horizontal_spatial_domain": {
                    "geometry": {
                        "bounding_rectangles": [
                            {
                                "west_bounding_coordinate": 30.0,
                                "south_bounding_coordinate": 30.0,
                                "east_bounding_coordinate": 40.0,
                                "north_bounding_coordinate": 40.0,
                            }
                        ]
                    }
                }
            }
        }
        b_cmr = get_authoritative_tile_bounds("h21v05", metadata_dict=sample_cmr_meta)
        self.assertEqual(b_cmr, (30.0, 30.0, 40.0, 40.0))

        # Check unary union continuity
        u_geom = unary_union([box(*b21), box(*b22)])
        self.assertTrue(u_geom.is_valid)
        self.assertEqual(u_geom.bounds, (30.0, 30.0, 50.0, 40.0))
        # Total area of union in degrees: 20 * 10 = 200.0 deg^2
        self.assertEqual(u_geom.area, 200.0)

        # 4. Rigorous geometric verification of Syria 14 governorates and ADM0 boundary
        import geopandas as gpd

        gpkg_path = "data/processed/boundaries/syria_adm.gpkg"
        if os.path.exists(gpkg_path):
            gdf_adm1 = gpd.read_file(gpkg_path, layer="adm1_governorates")
            gdf_adm0 = gpd.read_file(gpkg_path, layer="adm0_national")

            # Verify all 14 governorates are strictly and completely contained
            self.assertEqual(len(gdf_adm1), 14)
            for idx, row in gdf_adm1.iterrows():
                self.assertTrue(
                    u_geom.contains(row.geometry),
                    f"Governorate {row['adm1_pcode']} ({row['adm1_name']}) extends outside tile footprint!",
                )
                self.assertEqual(
                    row.geometry.difference(u_geom).area,
                    0.0,
                    f"Governorate {row['adm1_pcode']} has non-zero gap outside tile footprint!",
                )

            # Verify national ADM0 boundary is strictly contained
            self.assertTrue(u_geom.contains(gdf_adm0.geometry.iloc[0]))
            self.assertEqual(gdf_adm0.geometry.iloc[0].difference(u_geom).area, 0.0)

            # Verify Syria spatial extent lies strictly inside [30, 50] lon and [30, 40] lat
            minx, miny, maxx, maxy = gdf_adm0.total_bounds
            self.assertGreaterEqual(minx, 30.0)
            self.assertLessEqual(maxx, 50.0)
            self.assertGreaterEqual(miny, 30.0)
            self.assertLessEqual(maxy, 40.0)


if __name__ == "__main__":
    unittest.main()


class TestOptionalObservationCountSemantics(unittest.TestCase):
    def _base_args(self):
        shape = (2, 2)
        return dict(
            radiance_arr=np.full(shape, 2.0, dtype=np.float32),
            quality_arr=np.zeros(shape, dtype=np.uint8),
            snow_covered_arr=None,
            obs_num_arr=None,
            area_arr=np.full(shape, 1_000_000.0),
            poly_mask=np.ones(shape, dtype=bool),
            pcode="SY01",
            name_en="Test",
            name_ar="??????",
            month="2024-01",
            land_water_arr=np.zeros(shape, dtype=np.uint8),
        )

    def test_missing_optional_num_layer_is_unavailable_not_zero(self):
        result = compute_zonal_indicators(**self._base_args())
        self.assertIsNone(result["mean_num_observations_good_pixels"])
        self.assertIsNone(result["median_num_observations_good_pixels"])
        self.assertIsNone(result["min_num_observations_good_pixels"])
        self.assertIsNone(result["max_num_observations_good_pixels"])

    def test_area_shape_mismatch_fails_closed(self):
        args = self._base_args()
        args["area_arr"] = np.ones((1, 2))
        with self.assertRaisesRegex(ValueError, "area_arr shape"):
            compute_zonal_indicators(**args)

    def test_nonfinite_or_nonpositive_cell_area_fails_closed(self):
        for bad_area in (np.nan, 0.0, -1.0, np.inf):
            args = self._base_args()
            args["area_arr"] = np.full((2, 2), bad_area)
            with self.subTest(bad_area=bad_area):
                with self.assertRaisesRegex(ValueError, "finite, strictly positive"):
                    compute_zonal_indicators(**args)
