"""
Unit Test Suite: Downloader Integrity, HDF5 Collection 2.0 Specifications & Edge Cases
Project: Syrian Nighttime Lights Monitoring
Tests:
  1. HDF5 structural inspection for all official Collection 2.0 SDS datasets:
     - AllAngle_Composite_Snow_Free (float32, FillValue -999.9)
     - AllAngle_Composite_Snow_Free_Quality (uint8, FillValue 255)
     - AllAngle_Composite_Snow_Free_Num (uint16, FillValue 65535, valid range 0-65534)
     - AllAngle_Composite_Snow_Covered (float32, FillValue -999.9)
     - AllAngle_Composite_Snow_Covered_Quality (uint8, FillValue 255)
     - AllAngle_Composite_Snow_Covered_Num (uint16, FillValue 65535, valid range 0-65534)
     - Land_Water_Mask (uint8, FillValue 255)
  2. Preserving existing valid destination files (never replaces)
  3. HTTP 206 Partial Content with strict Content-Range parsing (start byte, length match)
  4. Rejection of mismatched / malformed Content-Range without appending
  5. HTTP 200 when Range header is ignored (overwrites .part from byte 0, NEVER appends)
  6. Rejection of corrupted / missing SDS layers with .part file preservation
  7. HTTP 416 Range Not Satisfiable requiring full HDF5 structural integrity verification
"""

import os
import sys
import hashlib
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch, MagicMock
import h5py
import numpy as np

# Import the downloader module
sys.path.insert(0, os.path.abspath("scripts"))
from download_pilot_granules import (
    download_granule_resumable,
    verify_hdf5_granule,
    validate_radiance_unit_strictly,
    validate_radiance_valid_range,
    preflight_manifest_destination,
    write_manifest_safely,
)
from safe_acquisition_io import promote_file_no_overwrite


def generate_valid_hdf5_bytes():
    """Generates a valid, minimal in-memory HDF5 file containing all required Collection 2.0 SDS datasets."""
    with tempfile.NamedTemporaryFile(suffix=".h5", delete=False) as tmp:
        tmp_name = tmp.name
    try:
        with h5py.File(tmp_name, "w") as f:
            grp = f.create_group("HDFEOS/GRIDS/VNP_Grid_DNB/Data_Fields")
            # Snow-Free Layers (float32 radiance, uint8 quality, uint16 num)
            d1 = grp.create_dataset(
                "AllAngle_Composite_Snow_Free",
                data=np.full((2400, 2400), -999.9, dtype=np.float32),
                fillvalue=-999.9,
            )
            d1.attrs["scale_factor"] = 1.0
            d1.attrs["add_offset"] = 0.0
            d1.attrs["_FillValue"] = -999.9
            d1.attrs["units"] = "nW*cm^-2*sr^-1"
            d1.attrs["valid_range"] = np.array([0.0, 65535.0], dtype=np.float32)

            d2 = grp.create_dataset(
                "AllAngle_Composite_Snow_Free_Quality",
                data=np.full((2400, 2400), 255, dtype=np.uint8),
                fillvalue=255,
            )
            d2.attrs["_FillValue"] = 255

            d3 = grp.create_dataset(
                "AllAngle_Composite_Snow_Free_Num",
                data=np.full((2400, 2400), 65535, dtype=np.uint16),
                fillvalue=65535,
            )
            d3.attrs["_FillValue"] = 65535
            d3.attrs["valid_range"] = np.array([0, 65534], dtype=np.uint16)

            # Snow-Covered Layers (float32 radiance, uint8 quality, uint16 num)
            d4 = grp.create_dataset(
                "AllAngle_Composite_Snow_Covered",
                data=np.full((2400, 2400), -999.9, dtype=np.float32),
                fillvalue=-999.9,
            )
            d4.attrs["scale_factor"] = 1.0
            d4.attrs["add_offset"] = 0.0
            d4.attrs["_FillValue"] = -999.9
            d4.attrs["units"] = "nW*cm^-2*sr^-1"
            d4.attrs["valid_range"] = np.array([0.0, 65535.0], dtype=np.float32)

            d5 = grp.create_dataset(
                "AllAngle_Composite_Snow_Covered_Quality",
                data=np.full((2400, 2400), 255, dtype=np.uint8),
                fillvalue=255,
            )
            d5.attrs["_FillValue"] = 255

            d6 = grp.create_dataset(
                "AllAngle_Composite_Snow_Covered_Num",
                data=np.full((2400, 2400), 65535, dtype=np.uint16),
                fillvalue=65535,
            )
            d6.attrs["_FillValue"] = 65535
            d6.attrs["valid_range"] = np.array([0, 65534], dtype=np.uint16)

            # Surface Mask (uint8)
            d7 = grp.create_dataset(
                "Land_Water_Mask",
                data=np.full((2400, 2400), 255, dtype=np.uint8),
                fillvalue=255,
            )
            d7.attrs["_FillValue"] = 255

        with open(tmp_name, "rb") as f:
            content = f.read()
        return content
    finally:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)


class TestDownloaderIntegrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.valid_hdf5_content = generate_valid_hdf5_bytes()
        cls.valid_hdf5_size = len(cls.valid_hdf5_content)
        cls.valid_hdf5_hash = hashlib.sha256(cls.valid_hdf5_content).hexdigest()

    def setUp(self):
        self.test_dir = tempfile.TemporaryDirectory()
        self.dest_path = os.path.join(self.test_dir.name, "test_granule.h5")
        self.part_path = self.dest_path + ".part"

    def tearDown(self):
        self.test_dir.cleanup()

    def test_manifest_writer_refuses_to_overwrite_existing_evidence(self):
        manifest_path = os.path.join(self.test_dir.name, "manifest.json")
        original = b'{"previous": "evidence"}\n'
        with open(manifest_path, "wb") as stream:
            stream.write(original)

        with self.assertRaises(FileExistsError):
            write_manifest_safely([{"new": "record"}], manifest_path)

        with open(manifest_path, "rb") as stream:
            self.assertEqual(stream.read(), original)
        self.assertFalse(os.path.exists(manifest_path + ".tmp"))

    def test_manifest_preflight_refuses_existing_staging_file(self):
        manifest_path = os.path.join(self.test_dir.name, "manifest.json")
        staged_path = manifest_path + ".tmp"
        with open(staged_path, "wb") as stream:
            stream.write(b"staged evidence")

        with self.assertRaises(FileExistsError):
            preflight_manifest_destination(manifest_path)

        with open(staged_path, "rb") as stream:
            self.assertEqual(stream.read(), b"staged evidence")

    def test_manifest_writer_creates_new_manifest_without_replacing(self):
        manifest_path = os.path.join(self.test_dir.name, "fresh_manifest.json")
        write_manifest_safely([{"granule": "sample.h5"}], manifest_path)

        with open(manifest_path, encoding="utf-8") as stream:
            content = stream.read()
        self.assertIn('"sample.h5"', content)
        self.assertTrue(content.endswith("\n"))
        self.assertFalse(os.path.exists(manifest_path + ".tmp"))

    def test_existing_valid_file_never_overwritten(self):
        """Case: Valid Collection 2.0 file exists on disk. Downloader must skip without network calls."""
        with open(self.dest_path, "wb") as f:
            f.write(self.valid_hdf5_content)

        status, file_hash, size = download_granule_resumable(
            url="https://mock.nasa.gov/file.h5",
            dest_path=self.dest_path,
            headers={"Authorization": "Bearer mock"},
            expected_size_bytes=self.valid_hdf5_size,
        )
        self.assertEqual(status, "SKIPPED_EXISTING")
        self.assertEqual(file_hash, self.valid_hdf5_hash)
        self.assertEqual(size, self.valid_hdf5_size)

    @patch("requests.get")
    def test_http_206_valid_content_range(self, mock_get):
        """Case: .part exists with partial bytes. Server returns HTTP 206 with matching Content-Range."""
        split_point = 1024
        with open(self.part_path, "wb") as f:
            f.write(self.valid_hdf5_content[:split_point])

        mock_resp = MagicMock()
        mock_resp.status_code = 206
        mock_resp.url = "https://mock.nasa.gov/file.h5"
        mock_resp.headers = {
            "Content-Range": f"bytes {split_point}-{self.valid_hdf5_size - 1}/{self.valid_hdf5_size}"
        }
        remaining_chunk = self.valid_hdf5_content[split_point:]
        mock_resp.iter_content.return_value = [remaining_chunk]
        mock_get.return_value = mock_resp

        status, file_hash, size = download_granule_resumable(
            url="https://mock.nasa.gov/file.h5",
            dest_path=self.dest_path,
            headers={"Authorization": "Bearer mock"},
            expected_size_bytes=self.valid_hdf5_size,
        )

        self.assertEqual(status, "DOWNLOADED")
        self.assertEqual(file_hash, self.valid_hdf5_hash)
        self.assertEqual(size, self.valid_hdf5_size)
        self.assertTrue(os.path.exists(self.dest_path))
        self.assertFalse(os.path.exists(self.part_path))
        self.assertEqual(
            mock_get.call_args[1]["headers"].get("Range"), f"bytes={split_point}-"
        )

    @patch("requests.get")
    def test_http_206_mismatched_content_range_rejected(self, mock_get):
        """Case: Server returns Content-Range starting at wrong byte offset. Must reject without appending."""
        split_point = 1024
        with open(self.part_path, "wb") as f:
            f.write(self.valid_hdf5_content[:split_point])

        mock_resp = MagicMock()
        mock_resp.status_code = 206
        mock_resp.url = "https://mock.nasa.gov/file.h5"
        mock_resp.headers = {
            "Content-Range": f"bytes 0-{self.valid_hdf5_size - 1}/{self.valid_hdf5_size}"
        }
        mock_resp.iter_content.return_value = [self.valid_hdf5_content]
        mock_get.return_value = mock_resp

        with self.assertRaises(ValueError) as ctx:
            download_granule_resumable(
                url="https://mock.nasa.gov/file.h5",
                dest_path=self.dest_path,
                headers={"Authorization": "Bearer mock"},
                expected_size_bytes=self.valid_hdf5_size,
            )
        self.assertIn("Content-Range start mismatch", str(ctx.exception))
        self.assertFalse(os.path.exists(self.dest_path))
        self.assertEqual(os.path.getsize(self.part_path), split_point)

    @patch("requests.get")
    def test_http_200_range_ignored_overwrites_part(self, mock_get):
        """
        CRITICAL CASE: .part exists, but server ignores Range and sends HTTP 200 with full content.
        Downloader MUST restart from byte 0, NEVER append full content to partial file.
        """
        stale_partial = b"STALE_OLD_BYTES" * 100
        with open(self.part_path, "wb") as f:
            f.write(stale_partial)

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.url = "https://mock.nasa.gov/file.h5"
        mock_resp.iter_content.return_value = [self.valid_hdf5_content]
        mock_get.return_value = mock_resp

        status, file_hash, size = download_granule_resumable(
            url="https://mock.nasa.gov/file.h5",
            dest_path=self.dest_path,
            headers={"Authorization": "Bearer mock"},
            expected_size_bytes=self.valid_hdf5_size,
        )

        self.assertEqual(status, "DOWNLOADED")
        self.assertEqual(file_hash, self.valid_hdf5_hash)
        self.assertEqual(size, self.valid_hdf5_size)
        with open(self.dest_path, "rb") as f:
            saved_content = f.read()
        self.assertEqual(saved_content, self.valid_hdf5_content)

    @patch("requests.get")
    def test_missing_snow_covered_datasets_fails_and_preserves_part(self, mock_get):
        """Case: File missing Snow-Covered layers must fail validation and preserve .part for diagnosis."""
        with tempfile.NamedTemporaryFile(suffix=".h5", delete=False) as tmp:
            tmp_name = tmp.name
        try:
            with h5py.File(tmp_name, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VNP_Grid_DNB/Data_Fields")
                # Missing AllAngle_Composite_Snow_Covered
                grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                )
                grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                )
                grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                )
                grp.create_dataset(
                    "Land_Water_Mask", data=np.full((2400, 2400), 255, dtype=np.uint8)
                )
            with open(tmp_name, "rb") as f:
                incomplete_content = f.read()
        finally:
            if os.path.exists(tmp_name):
                os.remove(tmp_name)

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.url = "https://mock.nasa.gov/file.h5"
        mock_resp.iter_content.return_value = [incomplete_content]
        mock_get.return_value = mock_resp

        with self.assertRaises(ValueError) as ctx:
            download_granule_resumable(
                url="https://mock.nasa.gov/file.h5",
                dest_path=self.dest_path,
                headers={"Authorization": "Bearer mock"},
                expected_size_bytes=len(incomplete_content),
            )
        self.assertIn("AllAngle_Composite_Snow_Covered", str(ctx.exception))
        self.assertFalse(os.path.exists(self.dest_path))
        self.assertTrue(os.path.exists(self.part_path))

    @patch("requests.get")
    def test_http_416_valid_part_promoted_after_full_hdf5_check(self, mock_get):
        """Case: .part file has complete byte length. Server returns 416. Promotes only after full HDF5 validation."""
        with open(self.part_path, "wb") as f:
            f.write(self.valid_hdf5_content)

        mock_resp = MagicMock()
        mock_resp.status_code = 416
        mock_resp.url = "https://mock.nasa.gov/file.h5"
        mock_get.return_value = mock_resp

        status, file_hash, size = download_granule_resumable(
            url="https://mock.nasa.gov/file.h5",
            dest_path=self.dest_path,
            headers={"Authorization": "Bearer mock"},
            expected_size_bytes=self.valid_hdf5_size,
        )
        self.assertEqual(status, "DOWNLOADED")
        self.assertEqual(file_hash, self.valid_hdf5_hash)
        self.assertEqual(size, self.valid_hdf5_size)
        self.assertTrue(os.path.exists(self.dest_path))
        self.assertFalse(os.path.exists(self.part_path))

    @patch("requests.get")
    def test_http_416_invalid_part_raises_and_preserves_part(self, mock_get):
        """Case: .part file matches length but contains non-HDF5 garbage. Server returns 416. Must reject promotion."""
        corrupt_content = b"\x89HDF\r\n\x1a\n" + b"CORRUPTED_INTERNAL_DATA" * 100
        with open(self.part_path, "wb") as f:
            f.write(corrupt_content)

        mock_resp = MagicMock()
        mock_resp.status_code = 416
        mock_resp.url = "https://mock.nasa.gov/file.h5"
        mock_get.return_value = mock_resp

        with self.assertRaises(RuntimeError) as ctx:
            download_granule_resumable(
                url="https://mock.nasa.gov/file.h5",
                dest_path=self.dest_path,
                headers={"Authorization": "Bearer mock"},
                expected_size_bytes=len(corrupt_content),
            )
        self.assertIn("failed full HDF5 verification", str(ctx.exception))
        self.assertFalse(os.path.exists(self.dest_path))
        self.assertTrue(os.path.exists(self.part_path))

    def test_hdf5_attribute_validation_success(self):
        """Tests that valid HDF5 granule with official Collection 2.0 attributes passes verification."""
        with open(self.dest_path, "wb") as f:
            f.write(self.valid_hdf5_content)
        sha, size = verify_hdf5_granule(
            self.dest_path, expected_size_bytes=self.valid_hdf5_size
        )
        self.assertEqual(sha, self.valid_hdf5_hash)
        self.assertEqual(size, self.valid_hdf5_size)

    def test_hdf5_attribute_validation_malformed_rejection(self):
        """Tests that an HDF5 granule with malformed attribute (e.g. incorrect scale_factor) is rejected."""
        bad_h5 = self.dest_path + ".bad.h5"
        try:
            with h5py.File(bad_h5, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VNP_Grid_DNB/Data_Fields")
                d1 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d1.attrs["scale_factor"] = 2.0  # MALFORMED! Expected 1.0
                d1.attrs["add_offset"] = 0.0
                d1.attrs["_FillValue"] = -999.9
                d1.attrs["units"] = "nW*cm^-2*sr^-1"
                d1.attrs["valid_range"] = np.array([0.0, 65535.0], dtype=np.float32)

                d2 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d2.attrs["_FillValue"] = 255
                d2.attrs["valid_range"] = np.array([0, 2], dtype=np.uint8)

                d3 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d3.attrs["_FillValue"] = 65535
                d3.attrs["valid_range"] = np.array([0, 65534], dtype=np.uint16)

                d4 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d4.attrs["scale_factor"] = 1.0
                d4.attrs["add_offset"] = 0.0
                d4.attrs["_FillValue"] = -999.9
                d4.attrs["units"] = "nW*cm^-2*sr^-1"
                d4.attrs["valid_range"] = np.array([0.0, 65535.0], dtype=np.float32)

                d5 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d5.attrs["_FillValue"] = 255

                d6 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d6.attrs["_FillValue"] = 65535
                d6.attrs["valid_range"] = np.array([0, 65534], dtype=np.uint16)

                d7 = grp.create_dataset(
                    "Land_Water_Mask",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d7.attrs["_FillValue"] = 255

            with self.assertRaises(ValueError) as ctx:
                verify_hdf5_granule(bad_h5)
            self.assertIn("attribute 'scale_factor' mismatch", str(ctx.exception))
        finally:
            if os.path.exists(bad_h5):
                os.remove(bad_h5)

    def test_hdf5_mandatory_vs_optional_attributes(self):
        """Tests strict enforcement of mandatory attributes vs permissive acceptance of absent optional attributes."""
        # Case A: Minimal file with ONLY mandatory attributes (no optional attributes) must pass!
        minimal_h5 = self.dest_path + ".minimal.h5"
        try:
            with h5py.File(minimal_h5, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VNP_Grid_DNB/Data_Fields")
                # Radiance layers: mandatory are _FillValue, scale_factor, add_offset, units
                d1 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d1.attrs["_FillValue"] = -999.9
                d1.attrs["scale_factor"] = 1.0
                d1.attrs["add_offset"] = 0.0
                d1.attrs["units"] = "nW/(cm^2*sr)"
                # (valid_range omitted on purpose - Table 11 lists None)

                d2 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d2.attrs["_FillValue"] = 255  # mandatory

                d3 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d3.attrs["_FillValue"] = 65535  # mandatory

                d4 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d4.attrs["_FillValue"] = -999.9
                d4.attrs["scale_factor"] = 1.0
                d4.attrs["add_offset"] = 0.0
                d4.attrs["units"] = "nW*cm^-2*sr^-1"

                d5 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d5.attrs["_FillValue"] = 255

                d6 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d6.attrs["_FillValue"] = 65535

                d7 = grp.create_dataset(
                    "Land_Water_Mask",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d7.attrs["_FillValue"] = 255

            sha, size = verify_hdf5_granule(minimal_h5)
            self.assertTrue(len(sha) == 64)
            self.assertGreater(size, 0)
        finally:
            if os.path.exists(minimal_h5):
                os.remove(minimal_h5)

        # Case B: Missing mandatory attribute (e.g. units on AllAngle_Composite_Snow_Free) must FAIL!
        missing_h5 = self.dest_path + ".missing_mand.h5"
        try:
            with h5py.File(missing_h5, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VNP_Grid_DNB/Data_Fields")
                d1 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d1.attrs["_FillValue"] = -999.9
                d1.attrs["scale_factor"] = 1.0
                d1.attrs["add_offset"] = 0.0
                # Omit units! (mandatory)
                d2 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d2.attrs["_FillValue"] = 255
                d3 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d3.attrs["_FillValue"] = 65535
                d4 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d4.attrs["_FillValue"] = -999.9
                d4.attrs["scale_factor"] = 1.0
                d4.attrs["add_offset"] = 0.0
                d4.attrs["units"] = "nW*cm^-2*sr^-1"
                d5 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d5.attrs["_FillValue"] = 255
                d6 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d6.attrs["_FillValue"] = 65535
                d7 = grp.create_dataset(
                    "Land_Water_Mask",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d7.attrs["_FillValue"] = 255

            with self.assertRaises(ValueError) as ctx:
                verify_hdf5_granule(missing_h5)
            self.assertIn("missing mandatory attribute", str(ctx.exception))
        finally:
            if os.path.exists(missing_h5):
                os.remove(missing_h5)

    def test_hdf5_malformed_units_and_metadata_rejection(self):
        """Tests rejection of semantically invalid units and malformed optional metadata."""
        # Case A: Invalid radiance units missing steradian (e.g. "nW/cm^2" or "arbitrary")
        bad_units_h5 = self.dest_path + ".bad_units.h5"
        try:
            with h5py.File(bad_units_h5, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VNP_Grid_DNB/Data_Fields")
                d1 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d1.attrs["_FillValue"] = -999.9
                d1.attrs["scale_factor"] = 1.0
                d1.attrs["add_offset"] = 0.0
                d1.attrs["units"] = "nW/cm^2"  # Missing solid angle steradian!

                d2 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d2.attrs["_FillValue"] = 255
                d3 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d3.attrs["_FillValue"] = 65535
                d4 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d4.attrs["_FillValue"] = -999.9
                d4.attrs["scale_factor"] = 1.0
                d4.attrs["add_offset"] = 0.0
                d4.attrs["units"] = "nW*cm^-2*sr^-1"
                d5 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d5.attrs["_FillValue"] = 255
                d6 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d6.attrs["_FillValue"] = 65535
                d7 = grp.create_dataset(
                    "Land_Water_Mask",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d7.attrs["_FillValue"] = 255

            with self.assertRaises(ValueError) as ctx:
                verify_hdf5_granule(bad_units_h5)
            self.assertIn("semantically invalid radiance unit", str(ctx.exception))
        finally:
            if os.path.exists(bad_units_h5):
                os.remove(bad_units_h5)

        # Case B: Malformed optional metadata (e.g. invalid valid_range on Quality)
        bad_range_h5 = self.dest_path + ".bad_range.h5"
        try:
            with h5py.File(bad_range_h5, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VNP_Grid_DNB/Data_Fields")
                d1 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d1.attrs["_FillValue"] = -999.9
                d1.attrs["scale_factor"] = 1.0
                d1.attrs["add_offset"] = 0.0
                d1.attrs["units"] = "nW*cm^-2*sr^-1"

                d2 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d2.attrs["_FillValue"] = 255
                d2.attrs["valid_range"] = np.array(
                    [0, 100], dtype=np.uint8
                )  # Malformed: expected [0, 2]

                d3 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d3.attrs["_FillValue"] = 65535
                d4 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d4.attrs["_FillValue"] = -999.9
                d4.attrs["scale_factor"] = 1.0
                d4.attrs["add_offset"] = 0.0
                d4.attrs["units"] = "nW*cm^-2*sr^-1"
                d5 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d5.attrs["_FillValue"] = 255
                d6 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d6.attrs["_FillValue"] = 65535
                d7 = grp.create_dataset(
                    "Land_Water_Mask",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d7.attrs["_FillValue"] = 255

            with self.assertRaises(ValueError) as ctx:
                verify_hdf5_granule(bad_range_h5)
            self.assertIn("valid_range mismatch", str(ctx.exception))
        finally:
            if os.path.exists(bad_range_h5):
                os.remove(bad_range_h5)

    def test_hdf5_inverted_or_degenerate_valid_range_rejection(self):
        """Tests rejection of inverted (min >= max) or degenerate valid ranges in optional metadata."""
        bad_range_h5 = self.dest_path + ".bad_inverted_range.h5"
        try:
            with h5py.File(bad_range_h5, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VNP_Grid_DNB/Data_Fields")
                d1 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d1.attrs["_FillValue"] = -999.9
                d1.attrs["scale_factor"] = 1.0
                d1.attrs["add_offset"] = 0.0
                d1.attrs["units"] = "nW*cm^-2*sr^-1"
                d1.attrs["valid_range"] = np.array(
                    [500.0, 10.0], dtype=np.float32
                )  # INVERTED! min > max

                d2 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d2.attrs["_FillValue"] = 255
                d3 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d3.attrs["_FillValue"] = 65535
                d4 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d4.attrs["_FillValue"] = -999.9
                d4.attrs["scale_factor"] = 1.0
                d4.attrs["add_offset"] = 0.0
                d4.attrs["units"] = "nW*cm^-2*sr^-1"
                d5 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d5.attrs["_FillValue"] = 255
                d6 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d6.attrs["_FillValue"] = 65535
                d7 = grp.create_dataset(
                    "Land_Water_Mask",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d7.attrs["_FillValue"] = 255

            with self.assertRaises(ValueError) as ctx:
                verify_hdf5_granule(bad_range_h5)
            self.assertIn("inverted or degenerate valid_range", str(ctx.exception))
        finally:
            if os.path.exists(bad_range_h5):
                os.remove(bad_range_h5)

    def test_empirical_nwatts_unit_and_string_valid_range_success(self):
        """Tests that a granule with empirical unit 'nWatts/(cm^2 sr)' and string valid_range '>= 0.0 \n' passes."""
        valid_h5 = self.dest_path + ".empirical_valid.h5"
        try:
            with h5py.File(valid_h5, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data_Fields")
                d1 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d1.attrs["_FillValue"] = -999.9
                d1.attrs["scale_factor"] = 1.0
                d1.attrs["offset"] = 0.0
                d1.attrs["units"] = "nWatts/(cm^2 sr)"
                d1.attrs["valid_range"] = ">= 0.0 \n"

                d2 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d2.attrs["_FillValue"] = 255
                d2.attrs["valid_range"] = np.array([0, 254], dtype=np.uint8)

                d3 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d3.attrs["_FillValue"] = 65535
                d3.attrs["valid_range"] = np.array([0, 65534], dtype=np.uint16)

                d4 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d4.attrs["_FillValue"] = -999.9
                d4.attrs["scale_factor"] = 1.0
                d4.attrs["offset"] = 0.0
                d4.attrs["units"] = "nWatts/(cm^2 sr)"
                d4.attrs["valid_range"] = ">= 0.0 \n"

                d5 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d5.attrs["_FillValue"] = 255
                d5.attrs["valid_range"] = np.array([0, 254], dtype=np.uint8)

                d6 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d6.attrs["_FillValue"] = 65535
                d6.attrs["valid_range"] = np.array([0, 65534], dtype=np.uint16)

                d7 = grp.create_dataset(
                    "Land_Water_Mask",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d7.attrs["_FillValue"] = 255
                d7.attrs["valid_range"] = np.array([0, 254], dtype=np.uint8)

            sha256_hex, size = verify_hdf5_granule(valid_h5)
            self.assertTrue(len(sha256_hex) == 64)
            self.assertGreater(size, 0)
        finally:
            if os.path.exists(valid_h5):
                os.remove(valid_h5)

    def test_offset_and_add_offset_identical_success(self):
        """Case 1: Both 'offset' and 'add_offset' attributes are present and numerically identical -> Passes."""
        identical_h5 = self.dest_path + ".identical_offset.h5"
        try:
            with h5py.File(identical_h5, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data_Fields")
                d1 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d1.attrs["_FillValue"] = -999.9
                d1.attrs["scale_factor"] = 1.0
                d1.attrs["offset"] = 0.0
                d1.attrs["add_offset"] = 0.0
                d1.attrs["units"] = "nWatts/(cm^2 sr)"

                d2 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d2.attrs["_FillValue"] = 255
                d3 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d3.attrs["_FillValue"] = 65535
                d4 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d4.attrs["_FillValue"] = -999.9
                d4.attrs["scale_factor"] = 1.0
                d4.attrs["offset"] = 0.0
                d4.attrs["units"] = "nWatts/(cm^2 sr)"
                d5 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d5.attrs["_FillValue"] = 255
                d6 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d6.attrs["_FillValue"] = 65535
                d7 = grp.create_dataset(
                    "Land_Water_Mask",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d7.attrs["_FillValue"] = 255

            sha256_hex, size = verify_hdf5_granule(identical_h5)
            self.assertTrue(len(sha256_hex) == 64)
            self.assertGreater(size, 0)
        finally:
            if os.path.exists(identical_h5):
                os.remove(identical_h5)

    def test_conflicting_offset_and_add_offset_rejection(self):
        """Case 2: Conflicting 'offset' and 'add_offset' attributes -> Rejects with ValueError."""
        conflict_h5 = self.dest_path + ".conflict_offset.h5"
        try:
            with h5py.File(conflict_h5, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data_Fields")
                d1 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d1.attrs["_FillValue"] = -999.9
                d1.attrs["scale_factor"] = 1.0
                d1.attrs["offset"] = 0.0
                d1.attrs["add_offset"] = 10.0
                d1.attrs["units"] = "nWatts/(cm^2 sr)"

                d2 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d2.attrs["_FillValue"] = 255
                d3 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d3.attrs["_FillValue"] = 65535
                d4 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d4.attrs["_FillValue"] = -999.9
                d4.attrs["scale_factor"] = 1.0
                d4.attrs["offset"] = 0.0
                d4.attrs["units"] = "nWatts/(cm^2 sr)"
                d5 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d5.attrs["_FillValue"] = 255
                d6 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d6.attrs["_FillValue"] = 65535
                d7 = grp.create_dataset(
                    "Land_Water_Mask",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d7.attrs["_FillValue"] = 255

            with self.assertRaises(ValueError) as ctx:
                verify_hdf5_granule(conflict_h5)
            self.assertIn("conflicting values for attributes", str(ctx.exception))
        finally:
            if os.path.exists(conflict_h5):
                os.remove(conflict_h5)

    def test_offset_and_add_offset_non_numeric_rejection(self):
        """Case 3: One numeric value and one non-numeric/unconvertible string -> Rejects with ValueError."""
        non_num_h5 = self.dest_path + ".non_num_offset.h5"
        try:
            with h5py.File(non_num_h5, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data_Fields")
                d1 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d1.attrs["_FillValue"] = -999.9
                d1.attrs["scale_factor"] = 1.0
                d1.attrs["offset"] = 0.0
                d1.attrs["add_offset"] = "invalid_string"
                d1.attrs["units"] = "nWatts/(cm^2 sr)"

                d2 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d2.attrs["_FillValue"] = 255
                d3 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d3.attrs["_FillValue"] = 65535
                d4 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d4.attrs["_FillValue"] = -999.9
                d4.attrs["scale_factor"] = 1.0
                d4.attrs["offset"] = 0.0
                d4.attrs["units"] = "nWatts/(cm^2 sr)"
                d5 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d5.attrs["_FillValue"] = 255
                d6 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d6.attrs["_FillValue"] = 65535
                d7 = grp.create_dataset(
                    "Land_Water_Mask",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d7.attrs["_FillValue"] = 255

            with self.assertRaises(ValueError) as ctx:
                verify_hdf5_granule(non_num_h5)
            self.assertIn("non-numeric/unconvertible value", str(ctx.exception))
        finally:
            if os.path.exists(non_num_h5):
                os.remove(non_num_h5)

    def test_offset_and_add_offset_nan_and_inf_rejection(self):
        """Case 4: NaN or Infinity value in either offset attribute -> Rejects with ValueError."""
        # 4a: NaN
        nan_h5 = self.dest_path + ".nan_offset.h5"
        try:
            with h5py.File(nan_h5, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data_Fields")
                d1 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d1.attrs["_FillValue"] = -999.9
                d1.attrs["scale_factor"] = 1.0
                d1.attrs["offset"] = 0.0
                d1.attrs["add_offset"] = np.nan
                d1.attrs["units"] = "nWatts/(cm^2 sr)"

                d2 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d2.attrs["_FillValue"] = 255
                d3 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d3.attrs["_FillValue"] = 65535
                d4 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d4.attrs["_FillValue"] = -999.9
                d4.attrs["scale_factor"] = 1.0
                d4.attrs["offset"] = 0.0
                d4.attrs["units"] = "nWatts/(cm^2 sr)"
                d5 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d5.attrs["_FillValue"] = 255
                d6 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d6.attrs["_FillValue"] = 65535
                d7 = grp.create_dataset(
                    "Land_Water_Mask",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d7.attrs["_FillValue"] = 255

            with self.assertRaises(ValueError) as ctx:
                verify_hdf5_granule(nan_h5)
            self.assertIn("invalid numeric value", str(ctx.exception))
            self.assertIn("NaN or Inf", str(ctx.exception))
        finally:
            if os.path.exists(nan_h5):
                os.remove(nan_h5)

        # 4b: Inf
        inf_h5 = self.dest_path + ".inf_offset.h5"
        try:
            with h5py.File(inf_h5, "w") as f:
                grp = f.create_group("HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data_Fields")
                d1 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d1.attrs["_FillValue"] = -999.9
                d1.attrs["scale_factor"] = 1.0
                d1.attrs["offset"] = 0.0
                d1.attrs["add_offset"] = np.inf
                d1.attrs["units"] = "nWatts/(cm^2 sr)"

                d2 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d2.attrs["_FillValue"] = 255
                d3 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Free_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d3.attrs["_FillValue"] = 65535
                d4 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered",
                    data=np.full((2400, 2400), -999.9, dtype=np.float32),
                    fillvalue=-999.9,
                )
                d4.attrs["_FillValue"] = -999.9
                d4.attrs["scale_factor"] = 1.0
                d4.attrs["offset"] = 0.0
                d4.attrs["units"] = "nWatts/(cm^2 sr)"
                d5 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Quality",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d5.attrs["_FillValue"] = 255
                d6 = grp.create_dataset(
                    "AllAngle_Composite_Snow_Covered_Num",
                    data=np.full((2400, 2400), 65535, dtype=np.uint16),
                    fillvalue=65535,
                )
                d6.attrs["_FillValue"] = 65535
                d7 = grp.create_dataset(
                    "Land_Water_Mask",
                    data=np.full((2400, 2400), 255, dtype=np.uint8),
                    fillvalue=255,
                )
                d7.attrs["_FillValue"] = 255

            with self.assertRaises(ValueError) as ctx:
                verify_hdf5_granule(inf_h5)
            self.assertIn("invalid numeric value", str(ctx.exception))
            self.assertIn("NaN or Inf", str(ctx.exception))
        finally:
            if os.path.exists(inf_h5):
                os.remove(inf_h5)

    def test_rejection_of_unrecognized_units_and_ranges(self):
        """Tests strict rejection of arbitrary / non-radiance units and malformed string ranges."""
        self.assertFalse(validate_radiance_unit_strictly("W/m^2"))
        self.assertFalse(validate_radiance_unit_strictly("arbitrary"))
        self.assertFalse(validate_radiance_unit_strictly("counts"))
        self.assertFalse(validate_radiance_unit_strictly("photons/(cm^2*sr)"))
        self.assertFalse(validate_radiance_unit_strictly("watts"))

        ok_unit = validate_radiance_unit_strictly("nWatts/(cm^2 sr)")
        self.assertTrue(ok_unit)

        # String range tests
        ok_range, _ = validate_radiance_valid_range(">= 0.0 \n")
        self.assertTrue(ok_range)
        bad_range1, _ = validate_radiance_valid_range("< 100.0")
        self.assertFalse(bad_range1)
        bad_range2, _ = validate_radiance_valid_range("invalid range text")
        self.assertFalse(bad_range2)


class TestExclusiveAcquisitionPromotion(unittest.TestCase):
    def test_all_acquisition_callers_use_exclusive_promotion(self):
        caller_names = [
            "acquire_2024_01.py",
            "acquire_2024_02.py",
            "acquire_2024_03.py",
            "acquire_2024_04_4cd.py",
            "acquire_2024_05_4cg.py",
            "acquire_2024_06_4cj.py",
            "acquire_2024_07_4cm.py",
            "acquire_2024_08_4cp.py",
            "acquire_2024_09_4cs.py",
            "acquire_2024_10_4cv.py",
            "acquire_2024_11_4cy.py",
            "acquire_2024_12_4db.py",
            "acquire_2025_01_4de.py",
            "acquire_2025_02_4dh.py",
            "acquire_2025_03_4dk.py",
            "acquire_2025_04_4dn.py",
            "acquire_2025_05_4dq.py",
            "download_pilot_granules.py",
            "acquire_mcd19a2_pilot.py",
            "acquire_mcd19a2_pilot_h20.py",
            "acquire_merra2_monthly_aerosol_pilot.py",
            "acquire_mod10a1_snow_pilot.py",
            "acquire_mod10cm_snow_pilot.py",
            "acquire_mod10cm_monthly_series.py",
        ]
        scripts_dir = Path(__file__).resolve().parent
        for name in caller_names:
            source = (scripts_dir / name).read_text(encoding="utf-8")
            target_call = (
                "promote_file_no_overwrite(part_path, target)"
                if name
                in {
                    "acquire_mcd19a2_pilot.py",
                    "acquire_mcd19a2_pilot_h20.py",
                    "acquire_merra2_monthly_aerosol_pilot.py",
                    "acquire_mod10a1_snow_pilot.py",
                    "acquire_mod10cm_snow_pilot.py",
                    "acquire_mod10cm_monthly_series.py",
                }
                else "promote_file_no_overwrite(part_path, dest_path)"
            )
            self.assertIn(target_call, source, name)
            self.assertNotRegex(
                source, r"os\.replace\(\s*part_path\s*,\s*(?:dest_path|target)\s*\)"
            )

    def test_promotes_staging_file_without_changing_content(self):
        with tempfile.TemporaryDirectory() as directory:
            part = os.path.join(directory, "granule.h5.part")
            target = os.path.join(directory, "granule.h5")
            with open(part, "wb") as stream:
                stream.write(b"verified-payload")
            promote_file_no_overwrite(Path(part), Path(target))
            with open(target, "rb") as stream:
                self.assertEqual(stream.read(), b"verified-payload")
            self.assertFalse(os.path.exists(part))

    def test_refuses_destination_created_after_preflight_and_preserves_both(self):
        with tempfile.TemporaryDirectory() as directory:
            part = os.path.join(directory, "granule.h5.part")
            target = os.path.join(directory, "granule.h5")
            with open(part, "wb") as stream:
                stream.write(b"new-download")
            # Simulate another process creating the final file after the earlier guard.
            with open(target, "wb") as stream:
                stream.write(b"pre-existing-evidence")
            with self.assertRaises(FileExistsError):
                promote_file_no_overwrite(Path(part), Path(target))
            with open(part, "rb") as stream:
                self.assertEqual(stream.read(), b"new-download")
            with open(target, "rb") as stream:
                self.assertEqual(stream.read(), b"pre-existing-evidence")

    def test_requires_same_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            other = os.path.join(directory, "other")
            os.mkdir(other)
            part = os.path.join(directory, "granule.h5.part")
            with open(part, "wb") as stream:
                stream.write(b"payload")
            with self.assertRaises(ValueError):
                promote_file_no_overwrite(Path(part), Path(other) / "granule.h5")
            self.assertTrue(os.path.exists(part))


if __name__ == "__main__":
    unittest.main()
