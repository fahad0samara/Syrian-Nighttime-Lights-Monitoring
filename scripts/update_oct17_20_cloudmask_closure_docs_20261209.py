"""Safely update closure narrative and study register after MOD geolocation acquisition."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
REPORT = CLOSURE / "FINAL_CLOSURE_REPORT_2026_12_09.md"
REGISTER = ROOT / "docs/PROJECT_STUDY_REGISTER_2026_12_09.md"


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one occurrence, found {count}")
    return text.replace(old, new, 1)


def main() -> None:
    report_backup = Path(str(REPORT) + ".pre_mod_geolocation_20261209.bak")
    register_backup = Path(str(REGISTER) + ".pre_mod_geolocation_20261209.bak")
    for path in (REPORT, REGISTER):
        if not path.is_file():
            raise FileNotFoundError(path)
    for path in (report_backup, register_backup):
        if path.exists():
            raise FileExistsError(path)

    report = REPORT.read_text(encoding="utf-8")
    report = replace_once(
        report,
        "12,686 files scanned, approximately 24.12 GB.",
        "12,776 files scanned, approximately 25.08 GB (inventory v10 snapshot before this documentation update).",
        "report project inventory count",
    )
    report = replace_once(
        report,
        "October 2026 study: 206 local files / 7.30 GB.",
        "October 2026 study: 224 local files / 8.24 GB.",
        "report October study count",
    )
    report = replace_once(
        report,
        "October 2026 HDF5/NetCDF integrity: 140/140 files opened successfully and SHA-256 recorded; zero open failures.",
        "October 2026 HDF5/NetCDF integrity: 157/157 files opened successfully and SHA-256 recorded; zero open failures.",
        "report HDF5 integrity count",
    )
    report = replace_once(
        report,
        "- All 140 HDF5/NetCDF files in the study passed open checks and have recorded SHA-256 values.",
        "- All 157 HDF5/NetCDF files in the study passed open checks and have recorded SHA-256 values.",
        "report integrity bullet",
    )
    report = replace_once(
        report,
        "- Full-resolution VNP03DNB/VJ103DNB geolocation swaths: 17/17 acquired, SHA-256 verified and opened.",
        "- Full-resolution VNP03DNB/VJ103DNB geolocation swaths: 17/17 acquired, SHA-256 verified and opened.\n- Moderate-resolution VNP03MOD/VJ103MOD geolocation swaths: an additional 17/17 acquired and independently reverified by SHA-256, HDF5 open, required geolocation-array presence and DNB-to-MOD filename crosswalk.",
        "report geolocation acquisition bullet",
    )
    report = replace_once(
        report,
        "2. Rebuilt the current project-wide inventory and the 140-file October HDF5/NetCDF integrity register.",
        "2. Rebuilt the project-wide inventory and expanded the October HDF5/NetCDF integrity register to 157 files, including the additional 17 VNP03MOD/VJ103MOD geolocation inputs.",
        "report repair bullet",
    )
    report = replace_once(
        report,
        "- The L1B-to-A1 comparison is a four-day source-lineage diagnostic with a documented long error tail, not a complete L2G pixel-selection proof.",
        "- The L1B-to-A1 comparison is a four-day source-lineage diagnostic with a documented long error tail, not a complete L2G pixel-selection proof.\n- Seventeen upstream VCM files (8 VJ135_L2 and 9 VNP35_L2) remain inaccessible until the user accepts the applicable LAADS product-license terms; GET requests returned HTTP 401 and redirected to the license route. No license was accepted by the assistant.",
        "report release gate",
    )
    report_addendum = """

## 8. Follow-up acquisition: MOD geolocation and cloud-mask gate (9 December 2026)

- Acquired the 17 MOD-resolution geolocation granules referenced by the 17-20 October A1 source-swath mapping: 8 VJ103MOD (JPSS-1 / NOAA-20 family) and 9 VNP03MOD (Suomi-NPP). Total verified bytes: 937,584,313.
- Independent verification passed 17/17: SHA-256 matches the acquisition manifest, expected file size, HDF5 open, latitude/longitude/quality/land-water datasets present with matching shapes, and DNB-to-MOD granule filename crosswalk. No partial files remain.
- All 17 files report PGEVersion 3.0.34 and processing_version v3.0.0. Their source metadata records distinct platform-specific calibration/geolocation LUT names; equal PGE version does not imply identical LUT or calibration.
- The remaining 17 VCM inputs are 8 VJ135_L2 and 9 VNP35_L2 files (73,208,693 expected bytes). HEAD preflight succeeds, but GET returns HTTP 401 and redirects to the LAADS product-license route. The downloader records them as LICENSE_REQUIRED, not as corrupted or missing. No license acceptance was performed.
- A separate descriptive screen extracted the A1 output field QF_Cloud_Mask for the 452-cell residual-tail sample: 435 confident-clear, 3 probably-clear and 14 confident-cloudy; quality classes were 346 medium and 106 high. Snow/ice bit was set in 1 row, cirrus in 8 and shadow in 0.
- This mask screen is the A1 gridded output mask, not the original upstream VCM mask consumed during L2G processing. The 452-row sample contains no matched control population. It is not evidence that clouds caused or did not cause the residual tail, and it does not prove the L2G pixel-selection algorithm.
- Evidence: outputs/new_study_2026/A1_UPSTREAM_GEOLOCATION_VERIFICATION_OCT17_20_V1.json; outputs/new_study_2026/A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.json; data/raw/new_study_2026/upstream_cloudmask_inputs/A1_CLOUDMASK_MOD_GEO_ACQUISITION_MANIFEST_OCT17_20.json.
- Release remains PARTIALLY_COMPLETE. No radiance correction or raw VIIRS modification was made.
"""
    if "## 8. Follow-up acquisition: MOD geolocation and cloud-mask gate" in report:
        raise RuntimeError("Report addendum already exists")
    report = report.rstrip() + "\n" + report_addendum

    register = REGISTER.read_text(encoding="utf-8")
    register = replace_once(
        register,
        "**Local scope:** inventory v9 snapshot 12,686 files / 24.12 GB; current read-only recount 12,712 files / 24.14 GB across data, outputs, scratch, docs, scripts and tests; .git and transient Python/test caches excluded.",
        "**Local scope:** inventory v10 snapshot 12,776 files / 25.08 GB across data, outputs, scratch, docs, scripts and tests; .git and transient Python/test caches excluded. The October 2026 study now contains 224 files / 8.24 GB.",
        "register local scope",
    )
    register = replace_once(
        register,
        "- New-study local directory: **206 files / 7.30 GB**.",
        "- New-study local directory: **224 files / 8.24 GB**.",
        "register study count",
    )
    register = replace_once(
        register,
        "- HDF5/NetCDF integrity register: **140/140 opened successfully**, SHA-256 computed for all; failures: 0.",
        "- HDF5/NetCDF integrity register: **157/157 opened successfully**, SHA-256 computed for all; failures: 0.",
        "register integrity count",
    )
    register = replace_once(
        register,
        "- File-family breakdown: 4 monthly A3 + 32 daily A2 + 32 daily A1 (1-8 Oct) + 16 daily A1 (17-20 Oct) + 39 L1B DNB swaths + 17 geolocation swaths = 140 HDF5/NetCDF files.",
        "- File-family breakdown: 4 monthly A3 + 32 daily A2 + 32 daily A1 (1-8 Oct) + 16 daily A1 (17-20 Oct) + 39 L1B DNB swaths + 17 full-resolution DNB geolocation swaths + 17 MOD-resolution geolocation swaths = 157 HDF5/NetCDF files.",
        "register family breakdown",
    )
    register_addendum = """

## 7. MOD-resolution geolocation and cloud-mask follow-up (17-20 October 2026)

- Acquired 17 additional moderate-resolution geolocation files: 8 VJ103MOD and 9 VNP03MOD, 937,584,313 bytes total. These are distinct from the 17 full-resolution VJ103DNB/VNP03DNB geolocation swaths already used in the V7 source-grid diagnostic.
- Independent verification: 17/17 file sizes and SHA-256 values match the acquisition manifest; all 17 open as HDF5; latitude, longitude, quality_flag and land_water_mask datasets are present and dimensionally consistent; all 17 DNB-to-MOD granule filename pairs reconcile.
- Metadata: PGEVersion 3.0.34 and processing_version v3.0.0 for both products. VJ103MOD identifies platform JPSS-1; VNP03MOD identifies Suomi-NPP. Source metadata lists platform-specific CMN and GEO LUT filenames.
- The 17 VCM inputs required for direct source-pixel cloud-mask attribution remain license-gated: 8 VJ135_L2 and 9 VNP35_L2. LAADS GET requests return HTTP 401 and redirect to the product-license route. The manifest marks these rows LICENSE_REQUIRED; they are not treated as missing/corrupt data. User acceptance is still required.
- A1's own QF_Cloud_Mask output field was screened for the 452 residual-tail rows: 435 confident-clear, 3 probably-clear, 14 confident-cloudy; quality was medium for 346 and high for 106. Snow/ice was set once, cirrus eight times, shadow never. This is descriptive output-mask context only, not the upstream VCM input mask, and there is no matched control sample.
- Evidence files: outputs/new_study_2026/A1_UPSTREAM_GEOLOCATION_VERIFICATION_OCT17_20_V1.json; outputs/new_study_2026/A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.json; outputs/new_study_2026/A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.csv.
- Scientific disposition unchanged: no L2G selection rule is proven, no platform correction is justified, and project status remains PARTIALLY_COMPLETE.
"""
    if "## 7. MOD-resolution geolocation and cloud-mask follow-up" in register:
        raise RuntimeError("Study register addendum already exists")
    register = register.rstrip() + "\n" + register_addendum

    shutil.copy2(REPORT, report_backup)
    shutil.copy2(REGISTER, register_backup)
    REPORT.write_text(report, encoding="utf-8")
    REGISTER.write_text(register, encoding="utf-8")
    print(
        "UPDATED",
        REPORT.relative_to(ROOT).as_posix(),
        "BACKUP",
        report_backup.relative_to(ROOT).as_posix(),
    )
    print(
        "UPDATED",
        REGISTER.relative_to(ROOT).as_posix(),
        "BACKUP",
        register_backup.relative_to(ROOT).as_posix(),
    )


if __name__ == "__main__":
    main()
