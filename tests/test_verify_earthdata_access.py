"""
test_verify_earthdata_access.py

Unit tests for scripts/verify_earthdata_access.py (Phase 4U.1-R.1)
All network requests are strictly mocked. Zero network packets sent.
"""

import os
import sys
import shutil
import tempfile
import unittest
from unittest.mock import patch, MagicMock

import requests

# Import script module under test
sys.path.insert(0, os.path.abspath("scripts"))
import verify_earthdata_access as target_mod


class TestVerifyEarthdataAccess(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="test_p4u1_")

    def tearDown(self):
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_default_output_path(self):
        """Verify default output path matches data/readiness/2024_01/phase_4u1"""
        with patch.object(sys, "argv", ["verify_earthdata_access.py"]):
            args = target_mod.parse_args()
            self.assertEqual(
                os.path.normpath(args.output_dir),
                os.path.normpath(target_mod.DEFAULT_TARGET_DIR),
            )

    def test_custom_output_dir_selection(self):
        """Verify caller can supply custom output directory"""
        custom_p = os.path.join(self.test_dir, "custom_out")
        with patch.object(
            sys, "argv", ["verify_earthdata_access.py", "--output-dir", custom_p]
        ):
            args = target_mod.parse_args()
            self.assertEqual(
                os.path.abspath(args.output_dir), os.path.abspath(custom_p)
            )

    def test_existing_directory_rejection(self):
        """Verify script rejects existing directory immediately before prompt"""
        existing_dir = os.path.join(self.test_dir, "already_exists")
        os.makedirs(existing_dir)
        with patch.object(
            sys, "argv", ["verify_earthdata_access.py", "--output-dir", existing_dir]
        ):
            with self.assertRaises(SystemExit) as cm:
                target_mod.main()
            self.assertEqual(cm.exception.code, 1)

    def test_abort_on_ctrl_c_leaves_no_directory(self):
        """Verify Ctrl+C / KeyboardInterrupt creates zero directories or files"""
        target_out = os.path.join(self.test_dir, "should_not_exist_ctrl_c")
        with patch.object(
            sys, "argv", ["verify_earthdata_access.py", "--output-dir", target_out]
        ):
            with patch.dict(os.environ, {}, clear=True):
                with patch("getpass.getpass", side_effect=KeyboardInterrupt):
                    with self.assertRaises(SystemExit) as cm:
                        target_mod.main()
                    self.assertEqual(cm.exception.code, 0)
        self.assertFalse(os.path.exists(target_out), "Directory was created on Ctrl+C!")

    def test_abort_on_invalid_token_format_leaves_no_directory(self):
        """Verify invalid token format halts before creating directory"""
        target_out = os.path.join(self.test_dir, "should_not_exist_invalid_tok")
        with patch.object(
            sys, "argv", ["verify_earthdata_access.py", "--output-dir", target_out]
        ):
            with patch.dict(os.environ, {}, clear=True):
                with patch("getpass.getpass", return_value="short"):
                    with self.assertRaises(SystemExit) as cm:
                        target_mod.main()
                    self.assertEqual(cm.exception.code, 1)
        self.assertFalse(
            os.path.exists(target_out), "Directory was created on invalid token!"
        )

    @patch("requests.get")
    def test_mocked_successful_verification(self, mock_get):
        """Verify successful authenticated 1-byte Range responses without saving data"""
        target_out = os.path.join(self.test_dir, "mock_success")

        # Mock responses for h21v05 and h22v05
        resp_h21 = MagicMock()
        resp_h21.status_code = 206
        resp_h21.url = "https://d13j1jds5ybppo.cloudfront.net/VNP46A3.A2024001.h21v05.002.h5?Expires=123&Signature=SECRET_SIG&Key-Pair-Id=K123"
        resp_h21.headers = {
            "Content-Type": "application/x-hdf5",
            "Content-Range": "bytes 0-0/103876482",
        }

        resp_h22 = MagicMock()
        resp_h22.status_code = 206
        resp_h22.url = "https://d13j1jds5ybppo.cloudfront.net/VNP46A3.A2024001.h22v05.002.h5?Expires=456&Signature=SECRET_SIG2&Key-Pair-Id=K456"
        resp_h22.headers = {
            "Content-Type": "application/x-hdf5",
            "Content-Range": "bytes 0-0/122291031",
        }

        mock_get.side_effect = [resp_h21, resp_h22]

        test_token = "VALID_MOCK_TOKEN_1234567890_XYZ"
        with patch.object(
            sys, "argv", ["verify_earthdata_access.py", "--output-dir", target_out]
        ):
            with patch.dict(os.environ, {"EARTHDATA_TOKEN": test_token}):
                # Isolate the raw-data preflight from the user's acquired project archive.
                with patch.object(target_mod, "RAW_DIR", self.test_dir):
                    with patch.object(
                        target_mod.shutil,
                        "disk_usage",
                        return_value=shutil._ntuple_diskusage(
                            20 * 1024**3, 10 * 1024**3, 10 * 1024**3
                        ),
                    ):
                        target_mod.main()

        # Check deliverables exist
        self.assertTrue(os.path.exists(target_out))
        log_file = os.path.join(target_out, "phase_4u1_execution_log.txt")
        csv_file = os.path.join(target_out, "phase_4u1_endpoint_checks.csv")
        self.assertTrue(os.path.exists(log_file))
        self.assertTrue(os.path.exists(csv_file))

        with open(log_file, "r", encoding="utf-8") as f:
            log_content = f.read()
        with open(csv_file, "r", encoding="utf-8") as f:
            csv_content = f.read()

        # SEC-01 verification: Ensure signed URL parameters never appear in logs or CSV
        self.assertNotIn("SECRET_SIG", log_content, "Signature leaked into log!")
        self.assertNotIn("SECRET_SIG", csv_content, "Signature leaked into CSV!")
        self.assertNotIn("Expires=", log_content, "Expires parameter leaked into log!")
        self.assertNotIn(
            "Key-Pair-Id=", log_content, "Key-Pair-Id parameter leaked into log!"
        )

        # Token confidentiality: Ensure token never appears in logs or CSV
        self.assertNotIn(test_token, log_content, "Token leaked into log!")
        self.assertNotIn(test_token, csv_content, "Token leaked into CSV!")

    @patch("requests.get")
    def test_mocked_exception_sanitization(self, mock_get):
        """Verify network exceptions do not leak signed URLs or str(e) into logs"""
        target_out = os.path.join(self.test_dir, "mock_exception")

        # Simulate exception with pre-signed URL in exception message
        mock_get.side_effect = requests.exceptions.SSLError(
            "HTTPSConnectionPool(host='d13j1jds5ybppo.cloudfront.net', port=443): "
            "Max retries exceeded with url: /VNP46A3.h5?Expires=179999&Signature=LEAKED_SECRET_SIGNATURE&Key-Pair-Id=K999 "
            "(Caused by SSLError('certificate verify failed'))"
        )

        test_token = "ANOTHER_TEST_TOKEN_ABCDEFGHIJKLM"
        with patch.object(
            sys, "argv", ["verify_earthdata_access.py", "--output-dir", target_out]
        ):
            with patch.dict(os.environ, {"EARTHDATA_TOKEN": test_token}):
                # Isolate the raw-data preflight from the user's acquired project archive.
                with patch.object(target_mod, "RAW_DIR", self.test_dir):
                    with patch.object(
                        target_mod.shutil,
                        "disk_usage",
                        return_value=shutil._ntuple_diskusage(
                            20 * 1024**3, 10 * 1024**3, 10 * 1024**3
                        ),
                    ):
                        target_mod.main()

        log_file = os.path.join(target_out, "phase_4u1_execution_log.txt")
        csv_file = os.path.join(target_out, "phase_4u1_endpoint_checks.csv")

        with open(log_file, "r", encoding="utf-8") as f:
            log_content = f.read()
        with open(csv_file, "r", encoding="utf-8") as f:
            csv_content = f.read()

        # Verify no URL or signature leak occurred
        self.assertNotIn(
            "LEAKED_SECRET_SIGNATURE",
            log_content,
            "Signed URL leaked during exception in log!",
        )
        self.assertNotIn(
            "LEAKED_SECRET_SIGNATURE",
            csv_content,
            "Signed URL leaked during exception in CSV!",
        )
        self.assertIn(
            "Exception SSLError",
            log_content,
            "Sanitized exception class not recorded in log!",
        )
        self.assertIn(
            "RequestException_SSLError",
            csv_content,
            "Sanitized exception class not recorded in CSV!",
        )


if __name__ == "__main__":
    unittest.main()
