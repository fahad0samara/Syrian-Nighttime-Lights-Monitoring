"""
NASA Black Marble Granule Download Script (Pre-Acquisition Reviewed)
Project: Syrian Nighttime Lights Monitoring
Scope: 2023 Pilot Granules (24 HDF5 files)
Features: Resumable HTTP Range downloads, .part staging, SHA-256 verification, Non-destructive
"""

import os
import re
import math
import json
import hashlib
import datetime
import argparse
import requests
import h5py
import numpy as np

try:
    from .safe_acquisition_io import promote_file_no_overwrite
except ImportError:
    from safe_acquisition_io import promote_file_no_overwrite

INVENTORY_PATH = "data/processed/acquisition_inventory_2023.json"
OUTPUT_DIR = "data/raw/rasters"
MANIFEST_PATH = "data/processed/download_manifest_2023.json"

ACCEPTED_RADIANCE_UNITS_CANONICAL = {
    "nwatts/(cm^2 sr)",
    "nwatts/(cm2 sr)",
    "nwatts/(cm^2*sr)",
    "nwatts/(cm2*sr)",
    "nwatts*cm^-2*sr^-1",
    "nwatt/(cm^2 sr)",
    "nw/(cm^2*sr)",
    "nw/(cm2*sr)",
    "nw*cm^-2*sr^-1",
    "nw*cm-2*sr-1",
    "nw cm-2 sr-1",
    "nw cm^-2 sr-1",
    "nw/cm^2/sr",
    "nw/cm2/sr",
    "nanowatts/(cm^2*sr)",
    "nanowatt/(cm^2*sr)",
    "nanowatts/(cm^2 sr)",
    "nanowatt/(cm^2 sr)",
}


def validate_radiance_unit_strictly(unit_str):
    """
    Strictly verifies that the unit string denotes spectral radiance:
    Power / (Area * Solid Angle) -> nW / (cm^2 * sr)
    Uses canonical format matching and strict regular expressions.
    Rejects incomplete units (e.g. nW/cm^2, W/m^2, arbitrary, counts).

    Documentation & Empirical Provenance Note:
    This list of accepted unit representations is derived strictly from published NASA
    documentation (User Guide Collection 2.0, Table 11, p. 15, and Land SIPS specifications).
    Empirical byte-level compatibility with actual production HDF5 files on local disk
    has NOT yet been verified because 0 real granules have been downloaded. Empirical
    attribute verification will take place immediately upon the authorized acquisition
    of the first pilot granule.
    """
    if not isinstance(unit_str, str):
        return False
    norm = re.sub(r"\s+", " ", unit_str.strip().lower())
    # Exact canonical check
    if norm in ACCEPTED_RADIANCE_UNITS_CANONICAL or norm.replace(" ", "") in {
        u.replace(" ", "") for u in ACCEPTED_RADIANCE_UNITS_CANONICAL
    }:
        return True

    # Strict regex pattern:
    # 1. Multiplicative form: (nw|nwatt|nwatts|nanowatt|nanowatts) [* .]? cm^?-2 [* .]? sr^?-1
    pat_mult = (
        r"^(nw|nwatt|nwatts|nanowatt|nanowatts)[\s\*\.·]+cm[\^]?-2[\s\*\.·]+sr[\^]?-1$"
    )
    # 2. Division form 1: (nw|nwatt|nwatts|nanowatt|nanowatts) / (cm^?2 [* .]? sr)
    pat_div1 = (
        r"^(nw|nwatt|nwatts|nanowatt|nanowatts)\s*/\s*\(\s*cm[\^]?2[\s\*\.·]*sr\s*\)$"
    )
    # 3. Division form 2: (nw|nwatt|nwatts|nanowatt|nanowatts) / cm^?2 / sr
    pat_div2 = r"^(nw|nwatt|nwatts|nanowatt|nanowatts)\s*/\s*cm[\^]?2\s*/\s*sr$"

    return bool(
        re.match(pat_mult, norm) or re.match(pat_div1, norm) or re.match(pat_div2, norm)
    )


def validate_numeric_range_logically(range_val, documented_expected=None):
    """
    Validates range logically:
    - Must be a 2-element sequence [min_val, max_val] of real numbers
    - min_val < max_val (rejects inverted ranges min >= max)
    - Rejects NaNs or infinities
    - If documented_expected is provided, verifies match against documented NASA spec
    """
    import math

    if not hasattr(range_val, "__iter__") or isinstance(range_val, (str, bytes)):
        return False, "valid_range must be an iterable of length 2"
    r_list = list(range_val)
    if len(r_list) != 2:
        return False, f"valid_range must have length 2, got length {len(r_list)}"
    v_min, v_max = r_list[0], r_list[1]
    if hasattr(v_min, "item"):
        v_min = v_min.item()
    if hasattr(v_max, "item"):
        v_max = v_max.item()
    if not isinstance(v_min, (int, float, np.number)) or not isinstance(
        v_max, (int, float, np.number)
    ):
        return False, "valid_range elements must be numeric"
    if math.isnan(v_min) or math.isnan(v_max) or math.isinf(v_min) or math.isinf(v_max):
        return False, "valid_range contains NaN or Inf"
    if v_min >= v_max:
        return (
            False,
            f"inverted or degenerate valid_range: min ({v_min}) >= max ({v_max})",
        )

    if documented_expected is not None:
        if (
            isinstance(documented_expected, (list, tuple))
            and len(documented_expected) > 0
            and isinstance(documented_expected[0], (list, tuple))
        ):
            matched = False
            for exp_pair in documented_expected:
                exp_min, exp_max = exp_pair
                if np.isclose(float(v_min), float(exp_min), atol=1e-4) and np.isclose(
                    float(v_max), float(exp_max), atol=1e-4
                ):
                    matched = True
                    break
            if not matched:
                return (
                    False,
                    f"valid_range mismatch: expected one of {documented_expected}, got [{v_min}, {v_max}]",
                )
        else:
            exp_min, exp_max = documented_expected
            if not (
                np.isclose(float(v_min), float(exp_min), atol=1e-4)
                and np.isclose(float(v_max), float(exp_max), atol=1e-4)
            ):
                return (
                    False,
                    f"valid_range mismatch: expected {documented_expected}, got [{v_min}, {v_max}]",
                )

    return True, "OK"


def validate_radiance_valid_range(range_val):
    """
    Validates radiance valid_range:
    In VNP46A3 Collection 2.0, NASA documents radiance valid_range as '>= 0.0'.
    In the physical HDF5 file, this is stored as the string '>= 0.0 \n'.
    Must accept this exact documented open-ended format without inventing an upper bound.
    Preserves original value and type without forcing it into a numeric pair.
    Rejects unrecognized string or malformed formats.
    If a 2-element numeric range [min, max] is provided (e.g. from synthetic test data),
    it is validated via validate_numeric_range_logically.
    """
    if isinstance(range_val, (str, bytes)):
        norm = (
            range_val.decode("utf-8", errors="ignore")
            if isinstance(range_val, bytes)
            else str(range_val)
        )
        norm = norm.strip()
        if re.match(r"^>=\s*0(\.0+)?$", norm):
            return True, "OK"
        return False, f"Unrecognized string valid_range for radiance: '{norm}'"
    elif hasattr(range_val, "__iter__") and not isinstance(range_val, (str, bytes)):
        return validate_numeric_range_logically(range_val)
    return False, f"Invalid type for valid_range: {type(range_val)}"


# Official VNP46A3 Collection 2.0 dataset specifications (User Guide Col 2.0, Table 11, p. 15)
# Differentiates mandatory vs optional attributes per official NASA specification.
EXPECTED_SDS_SPECS = {
    # Snow-Free Composite Layers
    "AllAngle_Composite_Snow_Free": {
        "shape": (2400, 2400),
        "dtype": "float32",
        "mandatory_attributes": {
            ("FillValue", "_FillValue"): -999.9,
            ("scale_factor", "scale"): 1.0,
            ("add_offset", "offset"): 0.0,
            ("units", "unit"): "STRICT_RADIANCE_UNIT",
        },
        "optional_attributes": {
            (
                "valid_range",
            ): "RADIANCE_VALID_RANGE",  # Table 11 lists '>= 0.0'; physical HDF5 stores string '>= 0.0 \n'
        },
    },
    "AllAngle_Composite_Snow_Free_Quality": {
        "shape": (2400, 2400),
        "dtype": "uint8",
        "mandatory_attributes": {
            ("FillValue", "_FillValue"): 255,
        },
        "optional_attributes": {
            ("valid_range",): [
                (0, 2),
                (0, 254),
            ],  # Table 11 lists [0, 2]; physical HDF5 stores [0, 254]
            ("units", "unit"): "STRING",
        },
    },
    "AllAngle_Composite_Snow_Free_Num": {
        "shape": (2400, 2400),
        "dtype": "uint16",
        "mandatory_attributes": {
            ("FillValue", "_FillValue"): 65535,
        },
        "optional_attributes": {
            ("valid_range",): (0, 65534),  # Table 11 lists Valid Range: 0-65534
            ("units", "unit"): "STRING",
        },
    },
    # Snow-Covered Composite Layers
    "AllAngle_Composite_Snow_Covered": {
        "shape": (2400, 2400),
        "dtype": "float32",
        "mandatory_attributes": {
            ("FillValue", "_FillValue"): -999.9,
            ("scale_factor", "scale"): 1.0,
            ("add_offset", "offset"): 0.0,
            ("units", "unit"): "STRICT_RADIANCE_UNIT",
        },
        "optional_attributes": {
            ("valid_range",): "RADIANCE_VALID_RANGE",
        },
    },
    "AllAngle_Composite_Snow_Covered_Quality": {
        "shape": (2400, 2400),
        "dtype": "uint8",
        "mandatory_attributes": {
            ("FillValue", "_FillValue"): 255,
        },
        "optional_attributes": {
            ("valid_range",): "NUMERIC_RANGE_LOGICAL",
            ("units", "unit"): "STRING",
        },
    },
    "AllAngle_Composite_Snow_Covered_Num": {
        "shape": (2400, 2400),
        "dtype": "uint16",
        "mandatory_attributes": {
            ("FillValue", "_FillValue"): 65535,
        },
        "optional_attributes": {
            ("valid_range",): (0, 65534),
            ("units", "unit"): "STRING",
        },
    },
    # Authoritative Surface Mask
    "Land_Water_Mask": {
        "shape": (2400, 2400),
        "dtype": "uint8",
        "mandatory_attributes": {
            ("FillValue", "_FillValue"): 255,
        },
        "optional_attributes": {
            ("valid_range",): "NUMERIC_RANGE_LOGICAL",
            ("units", "unit"): "STRING",
        },
    },
}


def verify_hdf5_granule(file_path, expected_size_bytes=None, expected_size_mb=None):
    """
    Validates complete HDF5 granule integrity before promoting from staging:
    1. Checks file size against catalog metadata.
    2. Validates binary HDF5 signature (b'\\x89HDF\\r\\n\\x1a\\n').
    3. Opens file with h5py and verifies that expected SDS datasets exist,
       dimensions are strictly (2400, 2400), and dtypes match official specification.
    4. Validates mandatory attributes strictly and validates optional attributes logically.
    5. Computes full SHA-256 hash.
    6. Raises ValueError on failure, leaving partial file untouched for diagnosis.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    size = os.path.getsize(file_path)
    if expected_size_bytes is not None and size != expected_size_bytes:
        raise ValueError(
            f"Catalog size mismatch for {os.path.basename(file_path)}: "
            f"expected {expected_size_bytes} bytes, received {size} bytes."
        )
    if (
        expected_size_mb is not None
        and abs(size / (1024 * 1024) - expected_size_mb) > 2.0
    ):
        raise ValueError(
            f"Catalog size mismatch for {os.path.basename(file_path)}: "
            f"expected ~{expected_size_mb} MB, received {size / (1024 * 1024):.2f} MB."
        )

    # Magic signature verification
    with open(file_path, "rb") as f:
        head = f.read(16)
        if not head.startswith(b"\x89HDF\r\n\x1a\n"):
            raise ValueError(
                f"Corrupt binary header: file does not match HDF5 signature ({file_path})"
            )

    # Structural inspection of HDF5 groups and datasets
    try:
        with h5py.File(file_path, "r") as h5f:
            datasets_found = {}

            def visitor(name, obj):
                if isinstance(obj, h5py.Dataset):
                    basename = name.split("/")[-1]
                    datasets_found[basename] = (
                        obj.shape,
                        str(obj.dtype),
                        dict(obj.attrs),
                    )

            h5f.visititems(visitor)

            # Phase 1: Verify all required SDS datasets exist in file
            for sds_name in EXPECTED_SDS_SPECS.keys():
                if sds_name not in datasets_found:
                    raise ValueError(
                        f"Required SDS dataset '{sds_name}' not found in HDF5 file."
                    )

            # Phase 2: Verify dimensions, datatypes, mandatory and optional attributes
            for sds_name, spec in EXPECTED_SDS_SPECS.items():
                actual_shape, actual_dtype, actual_attrs = datasets_found[sds_name]
                if actual_shape != spec["shape"]:
                    raise ValueError(
                        f"SDS '{sds_name}' dimension mismatch: expected {spec['shape']}, got {actual_shape}"
                    )
                if not actual_dtype.startswith(spec["dtype"]):
                    raise ValueError(
                        f"SDS '{sds_name}' dtype mismatch: expected {spec['dtype']}, got {actual_dtype}"
                    )

                def find_attr(aliases):
                    matches = []
                    for alias in aliases:
                        for k in actual_attrs.keys():
                            if k.lower() == alias.lower() and k not in matches:
                                matches.append(k)

                    if len(matches) > 1:
                        # Multiple alias candidates present (e.g. both 'offset' and 'add_offset')
                        # Strict validation: ALL candidate values must be strictly valid numbers, non-NaN, non-Inf, and identical
                        numeric_vals = []
                        for m in matches:
                            v = actual_attrs[m]
                            if hasattr(v, "shape") and getattr(v, "size", 0) == 1:
                                v = v.item()
                            try:
                                v_num = float(v)
                            except (ValueError, TypeError):
                                raise ValueError(
                                    f"SDS '{sds_name}' attribute '{m}' has non-numeric/unconvertible value: {repr(v)}"
                                )
                            if math.isnan(v_num) or math.isinf(v_num):
                                raise ValueError(
                                    f"SDS '{sds_name}' attribute '{m}' has invalid numeric value: {v_num} (NaN or Inf)"
                                )
                            numeric_vals.append((m, v_num))

                        base_name, base_val = numeric_vals[0]
                        for other_name, other_val in numeric_vals[1:]:
                            if not np.isclose(base_val, other_val, atol=1e-4):
                                raise ValueError(
                                    f"SDS '{sds_name}' conflicting values for attributes '{base_name}' ({base_val}) and '{other_name}' ({other_val})"
                                )
                    return matches[0] if matches else None

                def validate_single_attr(found_key, exp_val):
                    act_val = actual_attrs[found_key]
                    if hasattr(act_val, "shape") and getattr(act_val, "size", 0) == 1:
                        act_val = act_val.item()

                    if exp_val == "STRICT_RADIANCE_UNIT":
                        act_str = (
                            act_val.decode("utf-8")
                            if isinstance(act_val, bytes)
                            else str(act_val)
                        )
                        if not validate_radiance_unit_strictly(act_str):
                            raise ValueError(
                                f"SDS '{sds_name}' attribute '{found_key}' has semantically invalid radiance unit: '{act_str}'"
                            )
                    elif exp_val == "RADIANCE_VALID_RANGE":
                        ok, err_msg = validate_radiance_valid_range(act_val)
                        if not ok:
                            raise ValueError(
                                f"SDS '{sds_name}' attribute '{found_key}' invalid range: {err_msg}"
                            )
                    elif exp_val == "NUMERIC_RANGE_LOGICAL":
                        ok, err_msg = validate_numeric_range_logically(
                            act_val, documented_expected=None
                        )
                        if not ok:
                            raise ValueError(
                                f"SDS '{sds_name}' attribute '{found_key}' invalid range: {err_msg}"
                            )
                    elif isinstance(exp_val, (tuple, list)) and len(exp_val) == 2:
                        ok, err_msg = validate_numeric_range_logically(
                            act_val, documented_expected=exp_val
                        )
                        if not ok:
                            raise ValueError(
                                f"SDS '{sds_name}' attribute '{found_key}' invalid range: {err_msg}"
                            )
                    elif exp_val == "STRING":
                        if not isinstance(act_val, (str, bytes)):
                            raise ValueError(
                                f"SDS '{sds_name}' attribute '{found_key}' expected string type, got {type(act_val)}"
                            )
                    elif isinstance(exp_val, (int, float)):
                        try:
                            act_num = float(act_val)
                        except (ValueError, TypeError):
                            raise ValueError(
                                f"SDS '{sds_name}' attribute '{found_key}' expected numeric value, got: {repr(act_val)}"
                            )
                        if math.isnan(act_num) or math.isinf(act_num):
                            raise ValueError(
                                f"SDS '{sds_name}' attribute '{found_key}' invalid numeric value: {act_num} (NaN or Inf)"
                            )
                        if not np.isclose(act_num, float(exp_val), atol=1e-4):
                            raise ValueError(
                                f"SDS '{sds_name}' attribute '{found_key}' mismatch: expected {exp_val}, got {act_val}"
                            )

                # Validate Mandatory Attributes strictly
                mandatory_attrs = spec.get("mandatory_attributes", {})
                for attr_aliases, exp_val in mandatory_attrs.items():
                    k = find_attr(attr_aliases)
                    if k is None:
                        raise ValueError(
                            f"SDS '{sds_name}' missing mandatory attribute: {attr_aliases[0]}"
                        )
                    validate_single_attr(k, exp_val)

                # Validate Optional Attributes if present (do not accept malformed)
                optional_attrs = spec.get("optional_attributes", {})
                for attr_aliases, exp_val in optional_attrs.items():
                    k = find_attr(attr_aliases)
                    if k is not None:
                        validate_single_attr(k, exp_val)
    except Exception as e:
        raise ValueError(f"HDF5 structural validation failed on {file_path}: {e}")

    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            sha256.update(chunk)

    return sha256.hexdigest(), size


class DownloadResult(tuple):
    """
    Subclass of tuple (status, sha256_hex, size) ensuring 100% backward compatibility
    for 3-element unpacking while attaching HTTP and verification metadata.
    """

    def __new__(
        cls, status, sha256_hex, size, http_status=None, content_length=None, etag=None
    ):
        return super(DownloadResult, cls).__new__(cls, (status, sha256_hex, size))

    def __init__(
        self, status, sha256_hex, size, http_status=None, content_length=None, etag=None
    ):
        self.status = status
        self.sha256 = sha256_hex
        self.size = size
        self.http_status = http_status
        self.content_length = content_length
        self.etag = etag


def get_auth_header(token=None):
    tok = token or os.environ.get("EARTHDATA_TOKEN") or os.environ.get("NASA_TOKEN")
    if tok:
        return {"Authorization": f"Bearer {tok.strip()}"}
    return None


def download_granule_resumable(
    url, dest_path, headers, expected_size_bytes=None, expected_size_mb=None
):
    """
    Downloads an HDF5 granule with:
    - Non-destructive existing file preservation (never replaces verified files)
    - Temporary .part file staging to prevent partial-write corruption
    - HTTP Range request resume support (HTTP 206) with Content-Range validation
    - Safe handling when Range is ignored (HTTP 200: overwrites .part from byte 0, never appends)
    - HTTP 416 Range Not Satisfiable handling with full HDF5 integrity audit
    - Binary HDF5 signature validation and structural SDS dimension verification
    - SHA-256 calculation
    """
    # 1. Non-destructive check on completed destination file
    if os.path.exists(dest_path):
        try:
            sha256_hex, size = verify_hdf5_granule(
                dest_path, expected_size_bytes, expected_size_mb
            )
            print(
                f"File already verified and preserved: {dest_path} ({size / 1024 / 1024:.2f} MB)"
            )
            return DownloadResult("SKIPPED_EXISTING", sha256_hex, size)
        except Exception:
            pass  # If invalid, re-acquire via staging

    part_path = dest_path + ".part"
    resume_byte_pos = os.path.getsize(part_path) if os.path.exists(part_path) else 0

    req_headers = dict(headers) if headers else {}
    if resume_byte_pos > 0:
        req_headers["Range"] = f"bytes={resume_byte_pos}-"

    response = requests.get(url, headers=req_headers, stream=True, timeout=60)
    resp_status = response.status_code
    resp_cl = response.headers.get("Content-Length")
    resp_etag = response.headers.get("ETag", "").strip('"')

    # Authentication failure check
    if response.status_code in (401, 403) or (
        response.status_code == 200 and "login" in response.url
    ):
        raise PermissionError(
            "NASA Earthdata authentication required.\n"
            "Bearer token is missing, expired, or unauthorized."
        )

    expected_range_len = None

    # Handle HTTP 206 Partial Content
    if response.status_code == 206:
        content_range = response.headers.get("Content-Range")
        if not content_range:
            raise ValueError("HTTP 206 received without Content-Range header.")
        m = re.match(r"^bytes\s+(\d+)-(\d+)/(\d+|\*)$", content_range.strip())
        if not m:
            raise ValueError(
                f"Malformed Content-Range header received: {content_range}"
            )
        start_byte = int(m.group(1))
        end_byte = int(m.group(2))
        expected_range_len = end_byte - start_byte + 1

        # Confirm starting byte equals requested resume offset
        if start_byte != resume_byte_pos:
            raise ValueError(
                f"Content-Range start mismatch: requested offset {resume_byte_pos}, "
                f"server returned range starting at {start_byte}."
            )
        write_mode = "ab"

    elif response.status_code == 200:
        # Server ignored Range header or fresh request: restart strictly from byte zero
        write_mode = "wb"
        expected_range_len = None

    elif response.status_code == 416:
        # HTTP 416: File may already be complete in .part
        if resume_byte_pos > 0:
            print(
                "HTTP 416 received. Performing full HDF5 structural integrity verification on .part file..."
            )
            try:
                sha256_hex, file_size = verify_hdf5_granule(
                    part_path, expected_size_bytes, expected_size_mb
                )
                if os.path.exists(dest_path):
                    raise FileExistsError(
                        f"Refusing to replace an existing final granule: {dest_path}"
                    )
                promote_file_no_overwrite(part_path, dest_path)
                return DownloadResult(
                    "DOWNLOADED", sha256_hex, file_size, http_status=416
                )
            except Exception as e:
                # If HDF5 validation fails, preserve .part for diagnosis and do NOT promote
                raise RuntimeError(
                    f"HTTP 416 received but .part failed full HDF5 verification: {e}"
                )
        raise RuntimeError(
            f"HTTP 416 Range Not Satisfiable at offset {resume_byte_pos}."
        )
    else:
        raise RuntimeError(
            f"Download failed with HTTP {response.status_code}: {response.text[:200]}"
        )

    # Inspect first chunk for HTML redirect
    content_iter = iter(response.iter_content(chunk_size=1024 * 1024))
    first_chunk = next(content_iter, b"")
    if b"<!DOCTYPE html>" in first_chunk or b"<html" in first_chunk:
        raise PermissionError(
            "Received HTML login page instead of binary stream. Invalid authentication."
        )

    os.makedirs(os.path.dirname(dest_path), exist_ok=True)

    bytes_received = 0
    with open(part_path, write_mode) as f:
        if first_chunk:
            f.write(first_chunk)
            bytes_received += len(first_chunk)
        for chunk in content_iter:
            if chunk:
                f.write(chunk)
                bytes_received += len(chunk)

    # Validate returned range length against received bytes
    if expected_range_len is not None and bytes_received != expected_range_len:
        raise ValueError(
            f"Range byte length mismatch: Content-Range indicated {expected_range_len} bytes, "
            f"but received {bytes_received} bytes."
        )

    # Perform full HDF5 structural integrity audit before promotion
    sha256_hex, final_size = verify_hdf5_granule(
        part_path, expected_size_bytes, expected_size_mb
    )

    # Atomic promotion from staging .part to final .h5 destination
    if os.path.exists(dest_path):
        raise FileExistsError(
            f"Refusing to replace an existing final granule: {dest_path}"
        )
    promote_file_no_overwrite(part_path, dest_path)
    return DownloadResult(
        "DOWNLOADED",
        sha256_hex,
        final_size,
        http_status=resp_status,
        content_length=resp_cl,
        etag=resp_etag,
    )


def preflight_manifest_destination(manifest_path):
    """Fail before acquisition if either manifest destination already exists."""
    staged_path = manifest_path + ".tmp"
    if os.path.exists(manifest_path):
        raise FileExistsError(
            f"Refusing to overwrite existing download manifest: {manifest_path}"
        )
    if os.path.exists(staged_path):
        raise FileExistsError(
            f"Refusing to overwrite existing staged manifest: {staged_path}"
        )
    return staged_path


def write_manifest_safely(manifest, manifest_path):
    """Write a download manifest without replacing existing evidence."""
    staged_path = preflight_manifest_destination(manifest_path)
    with open(staged_path, "x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    # On Windows, os.rename refuses to replace an existing destination.
    # Keep the staged file if promotion fails so evidence is not discarded.
    os.rename(staged_path, manifest_path)


def main():
    parser = argparse.ArgumentParser(description="Download 2023 VNP46A3 pilot granules")
    parser.add_argument(
        "--token", type=str, help="NASA Earthdata Bearer Token", default=None
    )
    parser.add_argument(
        "--max-granules", type=int, help="Limit number of granules", default=None
    )
    args = parser.parse_args()

    # Refuse before authentication or network activity when the fixed manifest
    # path is already occupied; this script does not append to historical runs.
    preflight_manifest_destination(MANIFEST_PATH)
    headers = get_auth_header(args.token)

    if not os.path.exists(INVENTORY_PATH):
        raise FileNotFoundError(
            f"Inventory file not found: {INVENTORY_PATH}. Run scripts/query_nasa_catalog.py first."
        )

    with open(INVENTORY_PATH, "r", encoding="utf-8") as f:
        inventory = json.load(f)

    if headers is None:
        print("[NOTICE] No authentication token provided.")
        print(
            "To download granules, an authorized NASA Earthdata Bearer Token is required."
        )
        print("This script will NOT attempt unauthorized downloads.")
        return

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    manifest = []
    items = inventory[: args.max_granules] if args.max_granules else inventory

    for idx, item in enumerate(items, 1):
        filename = item["granule_name"]
        url = item["download_url"]
        dest_path = os.path.join(OUTPUT_DIR, filename)

        print(f"[{idx}/{len(items)}] {filename} (expected {item['size_mb']} MB)...")
        start_time = datetime.datetime.now(datetime.timezone.utc).isoformat()

        try:
            res = download_granule_resumable(
                url, dest_path, headers, expected_size_mb=item["size_mb"]
            )
            status, file_hash, file_size = res
            rec_status = (
                "DOWNLOADED_AND_VERIFIED"
                if status == "DOWNLOADED"
                else "SKIPPED_EXISTING"
            )
            manifest.append(
                {
                    "granule_name": filename,
                    "month": item["month"],
                    "tile": item["tile"],
                    "status": rec_status,
                    "sha256": file_hash,
                    "size_bytes": file_size,
                    "http_status": getattr(res, "http_status", None),
                    "content_length_header": getattr(res, "content_length", None),
                    "etag_header": getattr(res, "etag", None),
                    "acquisition_timestamp": start_time,
                    "path": dest_path,
                }
            )
            print(
                f"  Verified SHA-256: {file_hash[:16]}... ({file_size / 1024 / 1024:.2f} MB)"
            )
        except Exception as e:
            print(f"  [ERROR] {e}")
            manifest.append(
                {
                    "granule_name": filename,
                    "month": item["month"],
                    "tile": item["tile"],
                    "status": f"FAILED: {str(e)}",
                    "acquisition_timestamp": start_time,
                }
            )
            break

    write_manifest_safely(manifest, MANIFEST_PATH)
    print(f"Created download manifest: {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
