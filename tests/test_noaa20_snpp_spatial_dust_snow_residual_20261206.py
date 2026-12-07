import importlib.util
from pathlib import Path

import numpy as np
from pyproj import CRS, Transformer

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "audit_noaa20_snpp_spatial_dust_snow_residual_20261206.py"
)
SPEC = importlib.util.spec_from_file_location("spatial_residual_audit", SCRIPT)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def test_parse_ymd_from_doy():
    assert AUDIT.parse_ymd_from_doy("2024001").isoformat() == "2024-01-01"
    assert AUDIT.parse_ymd_from_doy("2024366").isoformat() == "2024-12-31"


def test_metric_ignores_nonfinite_and_reports_expected_values():
    result = AUDIT.metric(np.array([1.0, -2.0, np.nan]))
    assert result["n"] == 2
    assert result["bias"] == -0.5
    assert result["mae"] == 1.5
    assert np.isclose(result["rmse"], np.sqrt(2.5))


def test_metric_empty_input():
    assert AUDIT.metric(np.array([np.nan]))["n"] == 0


def test_decode_aod_strict_clear_land_dust():
    qa = np.array([1 | (2 << 13)], dtype=np.uint16)
    aod = np.array([125], dtype=np.int16)
    strict, dust, scale = AUDIT.decode_aod(
        qa,
        aod,
        {"_FillValue": 0, "valid_range": [1, 65535]},
        {"_FillValue": -28672, "valid_range": [-100, 6000], "scale_factor": 0.001},
    )
    assert strict.tolist() == [True]
    assert dust.tolist() == [True]
    assert scale == 0.001


def test_decode_aod_rejects_cloudy_or_nonbest_records():
    qa = np.array([3 | (2 << 13), 1 | (1 << 8)], dtype=np.uint16)
    aod = np.array([125, 125], dtype=np.int16)
    strict, dust, _ = AUDIT.decode_aod(
        qa,
        aod,
        {"_FillValue": 0, "valid_range": [1, 65535]},
        {"_FillValue": -28672, "valid_range": [-100, 6000], "scale_factor": 0.001},
    )
    assert strict.tolist() == [False, False]
    assert dust.tolist() == [True, False]


def test_snow_masks_separate_direct_and_strict_quality():
    current = np.array([0, 20, 40], dtype=np.uint8)
    persistence = np.array([0, 0, 0], dtype=np.uint8)
    qa = np.array([0, 1, 0], dtype=np.uint8)
    flags = np.array([0, 0, 2], dtype=np.uint8)
    direct, strict, snow = AUDIT.snow_masks(current, persistence, qa, flags)
    assert direct.tolist() == [True, True, True]
    assert strict.tolist() == [True, True, False]
    assert snow.tolist() == [False, True, True]


def test_crop_bounds_returns_exclusive_endpoints():
    mapping = {"rows": np.array([10, 12, 11]), "cols": np.array([20, 25, 22])}
    assert AUDIT.crop_bounds(mapping) == (10, 13, 20, 26)


def test_parse_grid_metadata_reads_sinusoidal_origin_and_resolution():
    class FakeHDF:
        def attributes(self):
            return {
                "StructMetadata.0": "Projection=GCTP_SNSOID\nXDim=1200\nYDim=1200\nUpperLeftPointMtrs=(2223901.0,4447802.0)\nLowerRightMtrs=(3335851.0,3335851.0)"
            }

    grid = AUDIT.parse_grid_metadata(FakeHDF())
    assert grid["ulx"] == 2223901.0
    assert grid["x_dim"] == 1200
    assert np.isclose(grid["x_res"], (3335851.0 - 2223901.0) / 1200)


def test_build_maps_assigns_all_pixels_to_one_source_tile():
    sinu = CRS.from_proj4(
        "+proj=sinu +R=6371007.181 +nadgrids=@null +wktext +units=m +no_defs"
    )
    AUDIT.TRANSFORMER = Transformer.from_crs("EPSG:4326", sinu, always_xy=True)
    grid = {
        "h20v05": {
            "ulx": 2223901.039333,
            "uly": 4447802.078667,
            "x_res": 463.3127165,
            "y_res": 463.3127165,
            "x_dim": 2400,
            "y_dim": 2400,
        },
        "h21v05": {
            "ulx": 3335851.559,
            "uly": 4447802.078667,
            "x_res": 463.3127165,
            "y_res": 463.3127165,
            "x_dim": 2400,
            "y_dim": 2400,
        },
    }
    maps = AUDIT.build_maps(
        np.array([35.0, 35.1]), np.array([35.0, 35.1]), "h21v05", grid
    )
    assert sum(int(v["mask"].sum()) for v in maps.values()) == 4


def test_snow_exposure_bins_require_two_valid_sample_dates_and_use_four_date_edges():
    fraction = np.array([[0.0, 0.25, 0.5, 0.75, 1.0, 0.5]], dtype=float)
    valid = np.array([[4, 4, 4, 4, 4, 1]], dtype=np.uint8)
    bins = AUDIT.snow_exposure_bins(fraction, valid, min_valid=2)
    assert bins["zero"].tolist() == [[True, False, False, False, False, False]]
    assert bins["occasional"].tolist() == [[False, True, False, False, False, False]]
    assert bins["recurrent"].tolist() == [[False, False, True, False, False, False]]
    assert bins["frequent"].tolist() == [[False, False, False, True, True, False]]


def test_mapping_coverage_combines_partial_modis_tile_pieces():
    rows = [
        {
            "viirs_tile": "h21v05",
            "source_product": "MOD10A1F",
            "target_pixels": 100,
            "mapped_pixels": 40,
        },
        {
            "viirs_tile": "h21v05",
            "source_product": "MOD10A1F",
            "target_pixels": 100,
            "mapped_pixels": 60,
        },
        {
            "viirs_tile": "h22v05",
            "source_product": "MOD10A1F",
            "target_pixels": 80,
            "mapped_pixels": 0,
        },
        {
            "viirs_tile": "h22v05",
            "source_product": "MOD10A1F",
            "target_pixels": 80,
            "mapped_pixels": 80,
        },
    ]
    passed, totals = AUDIT.mapping_coverage(rows)
    assert passed is True
    assert totals["h21v05:MOD10A1F"] == {"target": 100, "mapped": 100}
    assert totals["h22v05:MOD10A1F"] == {"target": 80, "mapped": 80}


def test_adm1_rasterization_uses_pixel_center_rule_on_tile_window():
    from shapely.geometry import box

    window = {"row_start": 720, "col_start": 1200}
    mask = AUDIT.rasterize_adm1_mask(
        [box(34.9, 36.9, 35.1, 37.1)], "h21v05", window, (2, 2)
    )
    assert mask.shape == (2, 2)
    assert mask.all()


def test_sha256_matches_known_file_digest(tmp_path):
    source = tmp_path / "sample.bin"
    source.write_bytes(b"abc")
    assert (
        AUDIT.sha256(source)
        == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )
